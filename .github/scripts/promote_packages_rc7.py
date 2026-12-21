#!/usr/bin/env python3
"""Promote the exact six CI packages already qualified in a real VM.

No package is rebuilt or signed here. The optional committed RC7 manifest is
the approval record; absent manifests and future versions retain normal CI.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import zipfile

SPEC = importlib.util.spec_from_file_location("aether_image_guards", Path(__file__).with_name("publish_image_rc6.py"))
guards = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guards)
guards.VERSION = "1.0.0-rc.7"
guards.QA_REPORT = "docs/releases/RC7-QUALIFICATION.it.md"
Rejected, require = guards.Rejected, guards.require
REPOSITORY, VERSION = guards.REPOSITORY, guards.VERSION
DEB_VERSION = VERSION.replace("-rc.", "~rc")
MANIFEST = "docs/releases/rc7-packages.json"
WORKFLOW = ".github/workflows/update-ci.yml"
ARTIFACT = "aether-upgrade-packages"
PACKAGES = {f"{name}_{DEB_VERSION}_{'amd64' if name == 'aether-control' else 'all'}.deb": name
            for name in guards.COMPONENTS}
SIDECARS = {"SHA256SUMS", "PACKAGE-VALIDATION.json"}
FILES = set(PACKAGES) | SIDECARS
MAX_PACKAGE = 256 * 1024**2
MAX_SMALL = 1024**2
MAX_ZIP = 512 * 1024**2


def load_manifest(path):
    raw = guards.regular_bytes(path, 64 * 1024)
    value = guards.unique_json(raw)
    fields = {"schema_version", "repository", "version", "architecture", "source_commit", "run_id", "run_attempt",
              "artifact_id", "artifact_name", "artifact_digest", "artifact_size", "packages", "sidecars", "qualification"}
    require(isinstance(value, dict) and set(value) == fields, "Invalid package promotion manifest fields")
    require(type(value["schema_version"]) is int and value["schema_version"] == 1 and
            value["repository"] == REPOSITORY and value["version"] == VERSION and value["architecture"] == "amd64" and
            value["artifact_name"] == ARTIFACT, "Manifest is not the fixed Aether RC7 package release")
    require(isinstance(value["source_commit"], str) and guards.COMMIT.fullmatch(value["source_commit"]), "Exact source commit is required")
    require(all(guards.positive_integer(value[key]) for key in ("run_id", "run_attempt", "artifact_id", "artifact_size")) and
            value["artifact_size"] <= MAX_ZIP, "Invalid package artifact identifiers or ZIP size")
    digest = value["artifact_digest"]
    require(isinstance(digest, str) and digest.startswith("sha256:") and guards.SHA.fullmatch(digest[7:]), "A pinned artifact ZIP SHA256 is required")
    require(isinstance(value["packages"], dict) and set(value["packages"]) == set(PACKAGES), "Exactly six canonical RC7 DEB identities are required")
    require(isinstance(value["sidecars"], dict) and set(value["sidecars"]) == SIDECARS, "Exactly two package sidecars are required")
    for item in value["packages"].values():
        guards.identity(item, MAX_PACKAGE)
    for item in value["sidecars"].values():
        guards.identity(item, MAX_SMALL)
    require(sum(item["size"] for item in expected_files(value).values()) <= MAX_ZIP, "Uncompressed package bundle exceeds its limit")
    qa = value["qualification"]
    require(isinstance(qa, dict) and set(qa) == {"vm_verified", "report", "report_sha256"} and qa["vm_verified"] is True and
            qa["report"] == guards.QA_REPORT and isinstance(qa["report_sha256"], str) and guards.SHA.fullmatch(qa["report_sha256"]),
            "The exact CI package bundle must have prior VM qualification")
    return value


def expected_files(manifest):
    return {**manifest["packages"], **manifest["sidecars"]}


def validate_git(checkout, release_commit, manifest, raw_path):
    require(isinstance(release_commit, str) and guards.COMMIT.fullmatch(release_commit), "Exact release commit is required")
    git = lambda *args: guards.git(checkout, *args)
    require(git("rev-parse", "HEAD").stdout.decode().strip() == release_commit, "Checkout is not the exact release commit")
    require(not git("status", "--porcelain", "--untracked-files=no").stdout, "Tracked release files were modified after checkout")
    require(git("rev-parse", "--verify", manifest["source_commit"] + "^{commit}").stdout.decode().strip() == manifest["source_commit"],
            "Qualified source commit is unavailable")
    git("merge-base", "--is-ancestor", manifest["source_commit"], release_commit)
    changed = git("diff", "--name-only", "--no-renames", "-z", manifest["source_commit"], release_commit, "--").stdout.split(b"\0")
    require(all(not name or name.startswith((b"docs/", b".github/")) for name in changed),
            "Only docs/ and .github/ may differ from the qualified package source")
    require(git("show", release_commit + ":VERSION").stdout.decode().strip() == VERSION, "Release version changed")
    require(git("show", release_commit + ":" + MANIFEST).stdout == guards.regular_bytes(raw_path, 64 * 1024),
            "Package qualification manifest is not the committed file")
    report = git("show", release_commit + ":" + guards.QA_REPORT).stdout
    require(hashlib.sha256(report).hexdigest() == manifest["qualification"]["report_sha256"], "Committed VM qualification report hash differs")


def validate_run(manifest, run, artifact):
    require(isinstance(run, dict) and run.get("id") == manifest["run_id"] and run.get("run_attempt") == manifest["run_attempt"] and
            run.get("status") == "completed" and run.get("conclusion") == "success" and run.get("head_sha") == manifest["source_commit"],
            "The exact package run attempt must have succeeded at the qualified source commit")
    require(run.get("path", "").split("@", 1)[0] == WORKFLOW and run.get("event") in ("push", "workflow_dispatch") and
            run.get("head_branch") == "development/rc7-visual-redesign", "Unexpected package workflow, event or source branch")
    repo, head = run.get("repository", {}), run.get("head_repository", {})
    require(repo.get("full_name") == REPOSITORY and head.get("full_name") == REPOSITORY and
            guards.positive_integer(repo.get("id")) and head.get("id") == repo["id"], "Package run did not originate in the owner's exact repository")
    require(isinstance(artifact, dict) and artifact.get("id") == manifest["artifact_id"] and artifact.get("name") == ARTIFACT and
            artifact.get("expired") is False and artifact.get("size_in_bytes") == manifest["artifact_size"] and
            artifact.get("digest") == manifest["artifact_digest"], "Package artifact is expired or differs from its pinned identity")
    source = artifact.get("workflow_run", {})
    require(source.get("id") == run["id"] and source.get("head_sha") == manifest["source_commit"] and
            source.get("repository_id") == repo["id"] and source.get("head_repository_id") == repo["id"], "Package artifact belongs to another repository run")


def extract_bundle(path, manifest, destination):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == manifest["artifact_size"] and info.st_size <= MAX_ZIP,
            "Downloaded package ZIP size differs")
    with path.open("rb") as stream:
        digest = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
    require(digest == manifest["artifact_digest"], "Downloaded package ZIP failed SHA256 verification")
    require(destination.is_dir() and not destination.is_symlink() and not any(destination.iterdir()), "Package staging directory must be empty")
    expected = expected_files(manifest)
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            require(len(entries) == 8 and {item.filename for item in entries} == FILES, "Package ZIP must contain exactly eight unique flat files")
            for entry in entries:
                require(not entry.is_dir() and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG) and not entry.flag_bits & 1 and
                        entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "Unsafe or unsupported package ZIP entry")
                require(entry.file_size == expected[entry.filename]["size"], "Package ZIP member size differs from qualification")
                checksum, size = hashlib.sha256(), 0
                with archive.open(entry) as source, (destination / entry.filename).open("xb") as output:
                    while block := source.read(1024 * 1024):
                        size += len(block)
                        require(size <= entry.file_size, "Package ZIP exceeded its declared member size")
                        checksum.update(block)
                        output.write(block)
                require(size == entry.file_size and checksum.hexdigest() == expected[entry.filename]["sha256"], "Qualified package file failed SHA256 verification")
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        if isinstance(error, Rejected):
            raise
        raise Rejected("Unsafe or damaged package ZIP") from error
    sums = "".join(manifest["packages"][name]["sha256"] + "  ./" + name + "\n" for name in sorted(PACKAGES)).encode()
    require(guards.regular_bytes(destination / "SHA256SUMS", MAX_SMALL) == sums, "Package checksum sidecar is not exact")


def validate_packages(checkout, staged, manifest, *, regenerate_report=False):
    """Use the existing validator on the exact bytes that will be signed."""
    before = None if regenerate_report else guards.regular_bytes(staged / "PACKAGE-VALIDATION.json", MAX_SMALL)
    process = subprocess.run([sys.executable, "-I", str(checkout / "build-tools/validate-upgrade.py"), str(staged), DEB_VERSION],
                             capture_output=True, stdin=subprocess.DEVNULL, timeout=180, check=False,
                             env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C"})
    require(process.returncode == 0, "Qualified DEBs failed package identity, ownership or dependency closure validation")
    require(before is None or guards.regular_bytes(staged / "PACKAGE-VALIDATION.json", MAX_SMALL) == before,
            "Regenerated package validation report differs from the qualified report")
    for name, item in expected_files(manifest).items():
        path = staged / name
        require(path.stat().st_size == item["size"], "Package payload changed during validation")
        with path.open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == item["sha256"], "Package payload changed during validation")


def stage_published_packages(checkout, staged, manifest):
    """Renew from immutable qualified bytes already in the fetched Pages ref.

Full-history checkout fetches origin/gh-pages. A partial or different RC7 set
is an error, never a reason to silently replace published bytes from CI.
"""
    reference = guards.git(checkout, "rev-parse", "--verify", "refs/remotes/origin/gh-pages^{commit}", allowed=(0, 128))
    if reference.returncode == 128:
        return None
    commit = reference.stdout.decode().strip()
    require(guards.COMMIT.fullmatch(commit), "Invalid fetched Pages commit")
    rows = guards.git(checkout, "ls-tree", "-r", "-z", commit, "--", "pool/preview").stdout.split(b"\0")
    found = {}
    for row in rows:
        if not row:
            continue
        header, path = row.split(b"\t", 1)
        name = path.decode("utf-8").removeprefix("pool/preview/")
        if not (name.startswith("aether-") and f"_{DEB_VERSION}_" in name and name.endswith(".deb")):
            continue
        require(name in PACKAGES and name not in found, "Published RC7 contains unexpected or nested component filenames")
        mode, kind, blob = header.decode("ascii").split()
        require(mode == "100644" and kind == "blob" and guards.COMMIT.fullmatch(blob), "Published RC7 package is not a regular Git blob")
        found[name] = blob
    if not found:
        return None
    require(set(found) == set(PACKAGES), "Published RC7 package set is partial; refusing fallback or replacement")
    for name, blob in found.items():
        expected = manifest["packages"][name]
        size = guards.git(checkout, "cat-file", "-s", blob).stdout.decode().strip()
        require(size.isdecimal() and int(size) == expected["size"], "Published RC7 package size differs from qualification")
        data = guards.git(checkout, "cat-file", "blob", blob).stdout
        require(len(data) == expected["size"] and hashlib.sha256(data).hexdigest() == expected["sha256"],
                "Published RC7 package SHA256 differs from qualification")
        (staged / name).write_bytes(data)
    (staged / "SHA256SUMS").write_text("".join(manifest["packages"][name]["sha256"] + "  ./" + name + "\n" for name in sorted(PACKAGES)))
    # The source validator is unchanged by the ancestry gate. Its generated
    # report and checksum sidecar must match the pinned original CI bytes too.
    validate_packages(checkout, staged, manifest, regenerate_report=True)
    return commit


def checked_output(directory):
    require(directory.is_dir() and not directory.is_symlink() and {p.name for p in directory.iterdir()} == FILES,
            "Only the known eight-file dist/upgrade output may be replaced")
    for path in directory.iterdir():
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Existing package output contains an unsafe entry")


def replace_output(checkout, staged, backup):
    target = checkout / "dist/upgrade"
    require(target.parent.is_dir() and not target.parent.is_symlink() and staged.parent == backup.parent and
            staged.parent.parent == target.parent and not backup.exists(), "Package replacement paths are outside the fixed output directory")
    checked_output(target)
    checked_output(staged)
    target.rename(backup)
    try:
        staged.rename(target)
    except BaseException:
        backup.rename(target)
        raise
    # Never recursively delete an arbitrary checkout or caller-provided path.
    checked_output(backup)
    for path in backup.iterdir():
        path.unlink()
    backup.rmdir()


def promote(checkout, release_commit, api_factory=guards.GitHub):
    require(checkout.is_dir() and not checkout.is_symlink(), "The source checkout must be a real directory")
    version = guards.regular_bytes(checkout / "VERSION", 128).decode("utf-8").strip()
    manifest_path = checkout / MANIFEST
    require(version == VERSION, "RC7 promotion called for a non-RC7 version")
    require(manifest_path.is_file() and not manifest_path.is_symlink(), "RC7 promotion requires a committed exact VM qualification manifest")
    manifest = load_manifest(manifest_path)
    validate_git(checkout, release_commit, manifest, manifest_path)
    require(os.environ.get("GITHUB_REPOSITORY") == REPOSITORY, "Package promotion requires the owner's repository workflow")
    output = checkout / "dist/upgrade"
    require(output.parent.is_dir() and not output.parent.is_symlink(), "Missing fixed package output directory")
    checked_output(output)
    with tempfile.TemporaryDirectory(prefix=".aether-promote-", dir=output.parent) as work:
        work = Path(work)
        archive, staged, backup = work / "qualified.zip", work / "qualified", work / "previous"
        staged.mkdir()
        published_commit = stage_published_packages(checkout, staged, manifest)
        if published_commit is None:
            api = api_factory(os.environ.get("GH_TOKEN", ""))
            run = api.get(f"/actions/runs/{manifest['run_id']}/attempts/{manifest['run_attempt']}")
            artifact = api.get(f"/actions/artifacts/{manifest['artifact_id']}")
            validate_run(manifest, run, artifact)
            api.download_artifact(manifest["artifact_id"], archive, manifest["artifact_size"])
            extract_bundle(archive, manifest, staged)
            validate_packages(checkout, staged, manifest)
        replace_output(checkout, staged, backup)
    return {"promoted": True, "source_commit": manifest["source_commit"], "run_id": manifest["run_id"],
            "artifact_id": manifest["artifact_id"], "artifact_digest": manifest["artifact_digest"], "packages": 6,
            "source": "published-qualified-git" if published_commit else "qualified-ci-artifact", "pages_commit": published_commit,
            "verification": "Exact VM-qualified CI bytes; no package rebuilt by promotion"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", required=True, type=Path)
    parser.add_argument("--release-sha", required=True)
    arguments = parser.parse_args()
    try:
        print(json.dumps(promote(arguments.checkout.absolute(), arguments.release_sha), sort_keys=True))
    except (Rejected, OSError, UnicodeError, subprocess.SubprocessError) as error:
        print("Package promotion rejected: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
