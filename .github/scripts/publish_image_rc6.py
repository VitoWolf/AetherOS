#!/usr/bin/env python3
"""Publish only a separately qualified, immutable RC6 image artifact.

`verify` is an offline, read-only dry run. `publish` is restricted to the owner's
release/preview workflow. Neither mode builds an ISO or supplies QA approval.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import zipfile

REPOSITORY = "VitoWolf/AetherOS"
VERSION = "1.0.0-rc.6"
TAG = "v" + VERSION
STEM = "Aether-OS-" + VERSION + "-amd64"
ISO = STEM + ".iso"
MANIFEST = "docs/releases/rc6-image.json"
QA_REPORT = "docs/releases/RC6-QUALIFICATION.it.md"
WORKFLOW = ".github/workflows/image-build.yml"
PRODUCT_PATHS = ("apps", "desktop", "system", "updates", "build-tools", "design", "VERSION", "LICENSE")
API_VERSION = "2026-03-10"
MAX_ASSET = 2 * 1024**3 - 1  # GitHub requires every release asset to be UNDER 2 GiB.
MIN_ISO = 128 * 1024**2
MAX_SMALL = 16 * 1024**2
MAX_ZIP = MAX_ASSET + MAX_SMALL + 1024**2
SHA = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
SIDE_NAMES = (ISO + ".sha256", STEM + "-packages.tsv", STEM + "-provenance.json")
COMPONENTS = ("aether-release", "aether-runtime", "aether-desktop", "aether-control", "aether-power", "aether-update")


class Rejected(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Rejected(message)


def unique_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "Duplicated JSON field")
            result[key] = value
        return result
    try:
        return json.loads(data, object_pairs_hook=pairs,
                          parse_constant=lambda value: (_ for _ in ()).throw(Rejected("Non-finite JSON value")))
    except (ValueError, UnicodeError) as error:
        raise Rejected("Invalid JSON document") from error


def regular_bytes(path, limit):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= limit,
            "Expected a bounded regular file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "Input file exceeded its limit")
    return data


def positive_integer(value):
    return type(value) is int and value > 0


def identity(value, limit):
    require(isinstance(value, dict) and set(value) == {"size", "sha256"}, "Invalid asset identity fields")
    require(positive_integer(value["size"]) and value["size"] <= limit and
            isinstance(value["sha256"], str) and SHA.fullmatch(value["sha256"]), "Invalid asset size or SHA256")


def load_manifest(path):
    raw = regular_bytes(path, 64 * 1024)
    value = unique_json(raw)
    required = {"schema_version", "repository", "version", "architecture", "tag", "source_commit",
                "run_id", "run_attempt", "artifact_id", "artifact_name", "iso", "assets", "qualification"}
    require(isinstance(value, dict) and required <= set(value) <= required | {"artifact_digest"}, "Invalid image manifest fields")
    require(type(value["schema_version"]) is int and value["schema_version"] == 1 and
            value["repository"] == REPOSITORY and value["version"] == VERSION and
            value["architecture"] == "amd64" and value["tag"] == TAG and value["artifact_name"] == STEM,
            "Manifest is not the fixed Aether RC6 Preview release")
    require(isinstance(value["source_commit"], str) and COMMIT.fullmatch(value["source_commit"]), "A complete source commit is required")
    require(all(positive_integer(value[key]) for key in ("run_id", "run_attempt", "artifact_id")), "Exact numeric run, attempt and artifact identities are required")
    require(isinstance(value["iso"], dict) and set(value["iso"]) == {"name", "size", "sha256"} and value["iso"]["name"] == ISO,
            "The release must contain one canonically named amd64 ISO")
    identity({key: value["iso"][key] for key in ("size", "sha256")}, MAX_ASSET)
    require(value["iso"]["size"] >= MIN_ISO, "The qualified ISO is unexpectedly small")
    require(isinstance(value["assets"], dict) and set(value["assets"]) == set(SIDE_NAMES), "Exactly three ISO sidecars are required")
    for asset in value["assets"].values():
        identity(asset, MAX_SMALL)
    qa = value["qualification"]
    require(isinstance(qa, dict) and set(qa) == {"boot_verified", "installation_verified", "report", "report_sha256"}, "Invalid qualification fields")
    require(qa["boot_verified"] is True and qa["installation_verified"] is True and qa["report"] == QA_REPORT and
            isinstance(qa["report_sha256"], str) and SHA.fullmatch(qa["report_sha256"]), "Fresh ISO boot and installation qualification must precede publication")
    digest = value.get("artifact_digest")
    require(digest is None or isinstance(digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest), "Invalid optional artifact digest")
    return value, hashlib.sha256(raw).hexdigest()


def git(checkout, *arguments, allowed=(0,)):
    command = ["git"]
    workspace = os.environ.get("GITHUB_WORKSPACE", "")
    # checkout's safe.directory lives in a temporary HOME that it removes.
    # A container checkout can retain the host UID. Trust only this run's
    # exact workspace, for this command; never change persistent Git trust.
    if (os.environ.get("GITHUB_ACTIONS") == "true" and
            os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and workspace and
            Path(workspace).is_absolute() and Path(workspace).resolve() == Path(checkout).resolve()):
        command.extend(("-c", "safe.directory=" + str(Path(checkout).resolve())))
    process = subprocess.run([*command, "-C", str(checkout), *arguments], capture_output=True,
                             stdin=subprocess.DEVNULL, timeout=60, check=False,
                             env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0"})
    require(process.returncode in allowed, "Git source ancestry or clean-tree verification failed")
    return process


def validate_git(checkout, release_commit, manifest, raw_path):
    require(COMMIT.fullmatch(release_commit), "A complete release commit is required")
    require(git(checkout, "rev-parse", "HEAD").stdout.decode().strip() == release_commit, "Checkout is not the exact release commit")
    require(not git(checkout, "status", "--porcelain", "--untracked-files=no").stdout, "Tracked release files were modified after checkout")
    require(git(checkout, "rev-parse", "--verify", manifest["source_commit"] + "^{commit}").stdout.decode().strip() == manifest["source_commit"], "Source commit is unavailable")
    git(checkout, "merge-base", "--is-ancestor", manifest["source_commit"], release_commit)
    changed = git(checkout, "diff", "--name-only", "--no-renames", "-z", manifest["source_commit"], release_commit, "--").stdout.split(b"\0")
    require(all(not name or name.startswith((b"docs/", b".github/")) for name in changed),
            "Only docs/ and .github/ may differ from the qualified ISO source")
    require(not git(checkout, "diff", "--name-only", "-z", manifest["source_commit"], release_commit, "--", *PRODUCT_PATHS).stdout,
            "Product files changed after the qualified ISO build")
    require(git(checkout, "show", release_commit + ":VERSION").stdout.decode().strip() == VERSION, "Release version changed")
    require(git(checkout, "show", release_commit + ":" + MANIFEST).stdout == regular_bytes(raw_path, 64 * 1024),
            "Qualification manifest is not the committed release file")
    report = git(checkout, "show", release_commit + ":" + QA_REPORT).stdout
    require(hashlib.sha256(report).hexdigest() == manifest["qualification"]["report_sha256"], "Committed qualification report hash differs")


def validate_run(manifest, run, artifact):
    require(isinstance(run, dict) and run.get("id") == manifest["run_id"] and run.get("run_attempt") == manifest["run_attempt"] and
            run.get("status") == "completed" and run.get("conclusion") == "success" and run.get("head_sha") == manifest["source_commit"],
            "The exact ISO run attempt must have succeeded at the manifest source commit")
    require(run.get("path", "").split("@", 1)[0] == WORKFLOW and run.get("event") in ("push", "workflow_dispatch") and
            run.get("head_branch") == "development/rc6-visual-redesign", "Unexpected ISO workflow, event or branch")
    repo, head = run.get("repository", {}), run.get("head_repository", {})
    require(repo.get("full_name") == REPOSITORY and head.get("full_name") == REPOSITORY and
            positive_integer(repo.get("id")) and head.get("id") == repo["id"], "The ISO must originate in the owner's exact repository")
    require(isinstance(artifact, dict) and artifact.get("id") == manifest["artifact_id"] and artifact.get("name") == STEM and
            artifact.get("expired") is False and positive_integer(artifact.get("size_in_bytes")) and artifact["size_in_bytes"] <= MAX_ZIP,
            "The selected ISO artifact is missing, expired, oversized or mismatched")
    source = artifact.get("workflow_run", {})
    require(source.get("id") == run["id"] and source.get("head_sha") == manifest["source_commit"] and
            source.get("repository_id") == repo["id"] and source.get("head_repository_id") == repo["id"], "Artifact is not from the specified repository run")
    digest = artifact.get("digest")
    require(digest is None or isinstance(digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest), "Unsupported artifact digest")
    if manifest.get("artifact_digest") and digest:
        require(manifest["artifact_digest"] == digest, "Artifact metadata digest changed since qualification")


def expected_assets(manifest):
    return {ISO: {key: manifest["iso"][key] for key in ("size", "sha256")}, **manifest["assets"]}


def inspect_bundle(path, manifest, artifact):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == artifact["size_in_bytes"] and path.stat().st_size <= MAX_ZIP,
            "Downloaded ZIP size differs from the selected artifact")
    with path.open("rb") as stream:
        digest = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
    for expected in (manifest.get("artifact_digest"), artifact.get("digest")):
        require(not expected or expected == digest, "Downloaded artifact ZIP failed SHA256 verification")
    expected, small = expected_assets(manifest), {}
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            require(len(entries) == 4 and {item.filename for item in entries} == set(expected), "ISO artifact must contain exactly four unique flat files")
            for entry in entries:
                mode = entry.external_attr >> 16
                require(not entry.is_dir() and stat.S_IFMT(mode) in (0, stat.S_IFREG) and not entry.flag_bits & 1 and
                        entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "Links, directories, encrypted files or unsupported ZIP entries are forbidden")
                require(entry.file_size == expected[entry.filename]["size"], "ZIP member size differs from qualification")
                checksum, total, retained = hashlib.sha256(), 0, bytearray()
                with archive.open(entry) as stream:
                    while block := stream.read(1024 * 1024):
                        total += len(block)
                        require(total <= entry.file_size, "ZIP extraction exceeded its expected size")
                        checksum.update(block)
                        if entry.filename != ISO:
                            retained.extend(block)
                require(total == entry.file_size and checksum.hexdigest() == expected[entry.filename]["sha256"], "Qualified release asset failed SHA256 verification")
                if entry.filename != ISO:
                    small[entry.filename] = bytes(retained)
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        if isinstance(error, Rejected):
            raise
        raise Rejected("Unsafe or damaged ZIP payload") from error
    require(small[ISO + ".sha256"] == (manifest["iso"]["sha256"] + "  " + ISO + "\n").encode(), "ISO checksum sidecar is not exact")
    provenance = unique_json(small[STEM + "-provenance.json"])
    require(isinstance(provenance, dict) and provenance.get("schema_version") == 1 and provenance.get("version") == VERSION and
            provenance.get("architecture") == "amd64" and provenance.get("repository") == REPOSITORY and
            provenance.get("iso") == ISO and provenance.get("iso_size") == manifest["iso"]["size"] and
            provenance.get("iso_sha256") == manifest["iso"]["sha256"], "ISO provenance identity differs from qualification")
    source = provenance.get("source", {})
    require(source.get("git_commit") == manifest["source_commit"] and source.get("git_worktree_dirty") is False and
            source.get("version") == VERSION and provenance.get("private_aether_signing_key_used") is False,
            "ISO provenance does not identify the exact clean source build")
    require(provenance.get("workflow_run") == f"https://github.com/{REPOSITORY}/actions/runs/{manifest['run_id']}" and
            str(provenance.get("run_attempt")) == str(manifest["run_attempt"]), "ISO provenance belongs to another run attempt")
    found = {}
    try:
        for line in small[STEM + "-packages.tsv"].decode("utf-8").splitlines():
            fields = line.split("\t")
            require(len(fields) == 4, "Invalid image package manifest columns")
            name = fields[0].split(":", 1)[0]
            if name in COMPONENTS:
                require(name not in found, "Duplicate Aether component in image package manifest")
                found[name] = fields[1]
    except UnicodeError as error:
        raise Rejected("Invalid image package manifest encoding") from error
    require(found == dict.fromkeys(COMPONENTS, VERSION.replace("-rc.", "~rc")), "Image package manifest does not contain all six exact RC6 components")
    return {"artifact_sha256": digest, "assets": expected, "source_commit": manifest["source_commit"]}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class GitHub:
    """Fixed GitHub API; credentials never follow redirects to a blob host."""
    def __init__(self, token):
        require(bool(token), "The release workflow token is required")
        self.token = token
        self.opener = build_opener(NoRedirect())
        self.prefix = "/repos/" + REPOSITORY

    def request(self, method, path, body=None, absent=False):
        require(path.startswith(self.prefix + "/"), "Unexpected GitHub API route")
        data = None if body is None else json.dumps(body).encode()
        headers = {"Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json",
                   "User-Agent": "Aether-qualified-image-publisher", "X-GitHub-Api-Version": API_VERSION}
        if data is not None:
            headers["Content-Type"] = "application/json"
        try:
            with self.opener.open(Request("https://api.github.com" + path, data=data, method=method, headers=headers), timeout=60) as response:
                data = response.read(MAX_SMALL + 1)
                require(len(data) <= MAX_SMALL, "GitHub metadata exceeded its limit")
                return unique_json(data)
        except HTTPError as error:
            if absent and error.code == 404:
                return None
            raise Rejected(f"GitHub {method} request failed with HTTP {error.code}; no asset was overwritten") from None
        except (URLError, OSError) as error:
            raise Rejected("GitHub metadata request failed securely") from error

    def get(self, suffix, absent=False):
        return self.request("GET", self.prefix + suffix, absent=absent)

    def all_pages(self, suffix):
        result = []
        for page in range(1, 21):
            rows = self.get(suffix + ("&" if "?" in suffix else "?") + f"per_page=100&page={page}")
            require(isinstance(rows, list), "Unexpected paginated GitHub response")
            result.extend(rows)
            if len(rows) < 100:
                return result
        raise Rejected("GitHub listing exceeded its safety limit")

    @contextlib.contextmanager
    def binary(self, suffix):
        # Actions artifacts return a redirect using the JSON REST media type;
        # release assets use octet-stream to select their bytes over metadata.
        if re.fullmatch(r"/actions/artifacts/[1-9][0-9]*/zip", suffix):
            accept = "application/vnd.github+json"
        elif re.fullmatch(r"/releases/assets/[1-9][0-9]*", suffix):
            accept = "application/octet-stream"
        else:
            raise Rejected("Unexpected GitHub binary route")
        headers = {"Authorization": "Bearer " + self.token, "Accept": accept,
                   "User-Agent": "Aether-qualified-image-publisher", "X-GitHub-Api-Version": API_VERSION}
        response = None
        try:
            try:
                response = self.opener.open(Request("https://api.github.com" + self.prefix + suffix, headers=headers), timeout=120)
            except HTTPError as redirect:
                require(redirect.code == 302, "GitHub artifact/asset download was unavailable")
                location = redirect.headers.get("Location", "")
                url = urlsplit(location)
                host = url.hostname or ""
                require(url.scheme == "https" and not url.username and not url.password and url.port in (None, 443) and
                        (host.endswith(".blob.core.windows.net") or host.endswith(".githubusercontent.com") or host == "github.com"),
                        "GitHub binary redirect was outside the expected HTTPS storage hosts")
                # Intentionally no Authorization header on the signed blob URL.
                response = self.opener.open(Request(location, headers={"User-Agent": "Aether-qualified-image-publisher"}), timeout=120)
            yield response
        except (HTTPError, URLError, OSError) as error:
            raise Rejected("GitHub binary transfer failed; temporary URLs are not logged") from error
        finally:
            if response is not None:
                response.close()

    def download_artifact(self, identifier, path, limit):
        with self.binary(f"/actions/artifacts/{identifier}/zip") as response, path.open("xb") as output:
            total = 0
            while block := response.read(1024 * 1024):
                total += len(block)
                require(total <= limit, "Artifact download exceeded its expected size")
                output.write(block)
        require(total == limit, "Artifact download was incomplete")

    def remote_asset_digest(self, item):
        digest = item.get("digest")
        if digest:
            require(isinstance(digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest), "Unrecognized release asset digest")
            return digest.removeprefix("sha256:")
        checksum, total = hashlib.sha256(), 0
        with self.binary(f"/releases/assets/{item['id']}") as stream:
            while block := stream.read(1024 * 1024):
                total += len(block)
                require(total <= item["size"], "Existing release asset exceeded its declared size")
                checksum.update(block)
        require(total == item["size"], "Existing release asset download was incomplete")
        return checksum.hexdigest()

    def upload(self, release, name, size, stream):
        expected = f"https://uploads.github.com{self.prefix}/releases/{release['id']}/assets"
        require(release.get("upload_url", "").split("{", 1)[0] == expected, "Unexpected GitHub upload endpoint")
        connection = http.client.HTTPSConnection("uploads.github.com", timeout=600)
        try:
            connection.request("POST", self.prefix + f"/releases/{release['id']}/assets?name=" + quote(name, safe=""), body=stream,
                               headers={"Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json",
                                        "X-GitHub-Api-Version": API_VERSION, "Content-Type": "application/octet-stream",
                                        "Content-Length": str(size), "User-Agent": "Aether-qualified-image-publisher"})
            response = connection.getresponse()
            data = response.read(MAX_SMALL + 1)
            require(response.status == 201 and len(data) <= MAX_SMALL, f"Release asset upload failed (HTTP {response.status}); no overwrite or deletion was attempted")
            return unique_json(data)
        except (OSError, http.client.HTTPException) as error:
            raise Rejected("Release asset upload was interrupted; rerun will verify the existing draft without overwriting") from error
        finally:
            connection.close()


def release_marker(manifest_hash):
    return "<!-- aether-image-manifest-sha256: " + manifest_hash + " -->"


def tag_commit(api):
    reference = api.get("/git/ref/tags/" + TAG, absent=True)
    if reference is None:
        return None
    item = reference.get("object", {})
    for _ in range(5):
        require(isinstance(item.get("sha"), str) and COMMIT.fullmatch(item["sha"]), "Invalid existing release tag")
        if item.get("type") == "commit":
            return item["sha"]
        require(item.get("type") == "tag", "Release tag does not resolve to a commit")
        item = api.get("/git/tags/" + item["sha"]).get("object", {})
    raise Rejected("Release tag indirection exceeded its limit")


def validate_existing_assets(api, rows, expected):
    found = set()
    for item in rows:
        name = item.get("name")
        require(name in expected and name not in found and item.get("state") == "uploaded" and
                positive_integer(item.get("id")) and item.get("size") == expected[name]["size"],
                "Existing release assets have conflicting names, sizes or upload states; refusing to overwrite")
        require(api.remote_asset_digest(item) == expected[name]["sha256"], "Existing release asset SHA256 differs; refusing to overwrite")
        found.add(name)
    return found


def validate_tag_source(checkout, manifest, commit):
    """Keep the original release tag across later documentation-only commits."""
    require(isinstance(commit, str) and COMMIT.fullmatch(commit), "Existing release tag is invalid")
    require(git(checkout, "rev-parse", "--verify", commit + "^{commit}").stdout.decode().strip() == commit,
            "Existing release tag commit is unavailable in this repository")
    git(checkout, "merge-base", "--is-ancestor", manifest["source_commit"], commit)
    require(not git(checkout, "diff", "--name-only", "-z", manifest["source_commit"], commit, "--", *PRODUCT_PATHS).stdout,
            "Existing tag contains product changes after the qualified ISO source")
    changed = git(checkout, "diff", "--name-only", "--no-renames", "-z", manifest["source_commit"], commit, "--").stdout.split(b"\0")
    require(all(not name or name.startswith((b"docs/", b".github/")) for name in changed),
            "Existing release tag differs outside docs/ or .github/")


def already_published(api, manifest, manifest_hash, checkout):
    """A durable release must not depend on an expiring Actions artifact."""
    matches = [item for item in api.all_pages("/releases") if item.get("tag_name") == TAG]
    require(len(matches) <= 1, "Ambiguous existing release")
    if not matches or matches[0].get("draft") is True:
        return None
    release = matches[0]
    require(release.get("draft") is False and release.get("prerelease") is True and
            release_marker(manifest_hash) in release.get("body", "") and positive_integer(release.get("id")),
            "Existing published release is not this qualified Preview manifest")
    validate_tag_source(checkout, manifest, tag_commit(api))
    expected = expected_assets(manifest)
    require(validate_existing_assets(api, api.all_pages(f"/releases/{release['id']}/assets"), expected) == set(expected),
            "Published release assets are incomplete; nothing was overwritten")
    return {"published": True, "changed": False, "tag": TAG, "assets_verified": 4,
            "verification": "Published asset hashes; no expiring build artifact required"}


def publish_qualified(api, archive_path, manifest, manifest_hash, release_commit, checkout):
    """All qualification/archive checks precede this function's first mutation."""
    expected = expected_assets(manifest)
    existing_tag = tag_commit(api)
    if existing_tag is not None:
        validate_tag_source(checkout, manifest, existing_tag)
    matches = [item for item in api.all_pages("/releases") if item.get("tag_name") == TAG]
    require(len(matches) <= 1, "Ambiguous existing release")
    release = matches[0] if matches else None
    found = set()
    if release:
        require(release.get("prerelease") is True and type(release.get("draft")) is bool and
                release_marker(manifest_hash) in release.get("body", "") and positive_integer(release.get("id")),
                "Existing release is not this qualified Preview manifest; no changes made")
        require(existing_tag is not None or release.get("target_commitish") == release_commit, "Draft release target differs")
        found = validate_existing_assets(api, api.all_pages(f"/releases/{release['id']}/assets"), expected)
        if not release["draft"]:
            require(found == set(expected) and existing_tag is not None, "Published release is incomplete or its tag is missing")
            return {"published": True, "changed": False, "tag": TAG, "assets_verified": 4}
    if existing_tag is None:
        api.request("POST", api.prefix + "/git/refs", {"ref": "refs/tags/" + TAG, "sha": release_commit})
        existing_tag = release_commit
    require(tag_commit(api) == existing_tag, "The exact immutable release tag was not verified")
    if release is None:
        body = (release_marker(manifest_hash) + "\n\n## Aether OS Prism · " + VERSION + " Preview\n\n"
                "Una nuova scrivania basata su Debian 13, con il VITO DESIGN SYSTEM.\n\n"
                "- Dock animato, barra Mac o Windows e organizzazione Stage delle finestre.\n"
                "- Aether File con rete, volumi, operazioni ricorsive e schede; terminale coordinato.\n"
                "- Modalità Personale opzionale; Live intuitiva e password facoltativa nell’installer.\n"
                "- Aggiornamenti automatici opzionali e recupero dei sei componenti Aether.\n\n"
                f"![Aether OS Prism, schermata reale](https://raw.githubusercontent.com/{REPOSITORY}/{release_commit}/docs/releases/rc6-desktop.png)\n\n"
                "Schermata della sessione di collaudo: il rendering software usa superfici opache.\n\n"
                f"**Da RC3/RC4:** aprire Aether Control → Aggiornamenti → Controlla online. "
                f"[Guida all'aggiornamento](https://github.com/{REPOSITORY}/blob/{release_commit}/docs/RC6-UPGRADE.it.md).\n\n"
                "### ISO e collaudo\n\n"
                "ISO amd64 qualificata con avvio e installazione in macchina virtuale. "
                "La compatibilità e l'autonomia su hardware fisico richiedono prove sul dispositivo.\n\n"
                f"- Sorgente: `{manifest['source_commit']}`\n"
                f"- Build: https://github.com/{REPOSITORY}/actions/runs/{manifest['run_id']}\n"
                f"- Collaudo: https://github.com/{REPOSITORY}/blob/{release_commit}/{QA_REPORT}\n"
                f"- SHA256 ISO: `{manifest['iso']['sha256']}`\n\n"
                "Verifica il file .iso.sha256 prima di scrivere l'immagine su una chiavetta.\n")
        release = api.request("POST", api.prefix + "/releases", {"tag_name": TAG, "target_commitish": existing_tag,
                              "name": "Aether OS Prism · " + VERSION + " Preview", "body": body,
                              "draft": True, "prerelease": True, "make_latest": "false"})
        require(release.get("draft") is True and release.get("prerelease") is True and positive_integer(release.get("id")), "GitHub did not create an unpublished Preview draft")
    with zipfile.ZipFile(archive_path) as archive:
        for name in expected:
            if name in found:
                continue
            with archive.open(name) as stream:
                uploaded = api.upload(release, name, expected[name]["size"], stream)
            validate_existing_assets(api, [uploaded], {name: expected[name]})
    require(validate_existing_assets(api, api.all_pages(f"/releases/{release['id']}/assets"), expected) == set(expected), "Draft assets were not all verified")
    require(tag_commit(api) == existing_tag, "Release tag changed while uploading; draft was not published")
    published = api.request("PATCH", api.prefix + f"/releases/{release['id']}", {"draft": False, "prerelease": True, "make_latest": "false"})
    require(published.get("draft") is False and published.get("prerelease") is True and published.get("tag_name") == TAG, "GitHub did not confirm the requested Preview release")
    return {"published": True, "changed": True, "tag": TAG, "assets_verified": 4,
            "url": f"https://github.com/{REPOSITORY}/releases/tag/{TAG}"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("gate", "verify", "publish"))
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--manifest", type=Path, default=Path(MANIFEST))
    parser.add_argument("--release-sha")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--run-metadata", type=Path)
    parser.add_argument("--artifact-metadata", type=Path)
    args = parser.parse_args(argv)
    manifest_path = args.manifest if args.manifest.is_absolute() else args.checkout / args.manifest
    if args.mode == "gate" and regular_bytes(args.checkout / "VERSION", 128).decode().strip() != VERSION:
        print("present=false")
        return 0
    if args.mode == "gate" and not manifest_path.exists() and not manifest_path.is_symlink():
        print("present=false")
        return 0
    manifest, manifest_hash = load_manifest(manifest_path)
    if args.mode == "gate":
        print("present=true")
        return 0
    require(args.release_sha is not None, "--release-sha is required")
    validate_git(args.checkout, args.release_sha, manifest, manifest_path)
    if args.mode == "verify":
        require(args.archive is not None and args.run_metadata is not None and args.artifact_metadata is not None,
                "Offline verification needs --archive, --run-metadata and --artifact-metadata")
        run = unique_json(regular_bytes(args.run_metadata, MAX_SMALL))
        artifact = unique_json(regular_bytes(args.artifact_metadata, MAX_SMALL))
        validate_run(manifest, run, artifact)
        result = inspect_bundle(args.archive, manifest, artifact)
        print(json.dumps({"mode": "offline-read-only", "qualified": True, "manifest_sha256": manifest_hash, **result}, indent=2))
        return 0
    require(os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and os.environ.get("GITHUB_REF") == "refs/heads/release/preview" and
            os.environ.get("GITHUB_EVENT_NAME") in ("push", "workflow_dispatch") and os.environ.get("GITHUB_SHA") == args.release_sha,
            "Publication is restricted to the owner's exact release/preview workflow")
    api = GitHub(os.environ.get("GH_TOKEN"))
    existing = already_published(api, manifest, manifest_hash, args.checkout)
    if existing is not None:
        print(json.dumps(existing, indent=2))
        return 0
    run = api.get(f"/actions/runs/{manifest['run_id']}/attempts/{manifest['run_attempt']}")
    artifact = api.get(f"/actions/artifacts/{manifest['artifact_id']}")
    validate_run(manifest, run, artifact)
    with tempfile.TemporaryDirectory(prefix="aether-qualified-image-") as temporary:
        archive = Path(temporary) / "artifact.zip"
        api.download_artifact(manifest["artifact_id"], archive, artifact["size_in_bytes"])
        inspect_bundle(archive, manifest, artifact)
        result = publish_qualified(api, archive, manifest, manifest_hash, args.release_sha, args.checkout)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Rejected, OSError, subprocess.SubprocessError) as error:
        print("Image publication stopped: " + str(error), file=sys.stderr)
        raise SystemExit(1)
