#!/usr/bin/env python3
"""Generate RC6 pinned release manifests from immutable, already VM-qualified artifacts."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import zipfile

REPO = "VitoWolf/AetherOS"
SHA = "d26cdfcd0637228188f3748b2721c510d6dc4b93"
RUNS = {
    "image": (50056252111, 17118392876, "Aether-OS-1.0.0-rc.6-amd64", "f2e27f99cf9efa297c19c72ad6babca0260cca86cee0ea70ef0d721c428da21b"),
    "packages": (50056252146, 17117364932, "aether-upgrade-packages", "eb18f349a12c7a67f5099e291ea2abcdcf897b0460c64a41bb35d120c08a8579"),
}
COMPONENTS = ("aether-control", "aether-desktop", "aether-power", "aether-release", "aether-runtime", "aether-update")
STEM = "Aether-OS-1.0.0-rc.6-amd64"
REPORT = "docs/releases/RC6-QUALIFICATION.it.md"

def api(path, output=None):
    cmd = ["gh", "api", f"repos/{REPO}/{path}"]
    if output is None:
        return json.loads(subprocess.check_output(cmd))
    with output.open("wb") as stream:
        subprocess.run(cmd, check=True, stdout=stream, timeout=600)

def file_info(data):
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def scan_zip(path, names):
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        assert len(entries) == len(names) and set(archive.namelist()) == set(names)
        result = {}
        for entry in entries:
            assert entry.filename in names and not entry.is_dir() and entry.file_size <= 2 * 1024**3
            assert stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
            h = hashlib.sha256()
            count = 0
            with archive.open(entry) as stream:
                while block := stream.read(1024 * 1024):
                    h.update(block)
                    count += len(block)
                    assert count <= entry.file_size
            assert count == entry.file_size
            result[entry.filename] = {"size": count, "sha256": h.hexdigest()}
        return result

def main():
    assert os.getenv("GITHUB_REPOSITORY") == REPO
    assert os.getenv("GITHUB_REF") == "refs/heads/development/rc6-visual-redesign"
    report = Path(REPORT)
    assert report.is_file()
    report_hash = hashlib.sha256(report.read_bytes()).hexdigest()
    d = Path("qa/rc6-manifests")
    d.mkdir(parents=True, exist_ok=True)
    records = {}
    for kind, (run_id, artifact_id, name, zip_hash) in RUNS.items():
        run = api(f"actions/runs/{run_id}")
        assert run["head_sha"] == SHA and run["status"] == "completed" and run["conclusion"] == "success"
        assert run["head_branch"] == "development/rc6-visual-redesign" and run["run_attempt"] == 1
        artifact = api(f"actions/artifacts/{artifact_id}")
        assert artifact["name"] == name and artifact["expired"] is False
        assert artifact["digest"] == "sha256:" + zip_hash and artifact["workflow_run"]["id"] == run_id
        path = d / (kind + ".zip")
        api(f"actions/artifacts/{artifact_id}/zip", path)
        with path.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == zip_hash
        records[kind] = (run, artifact, path)
    image_run, image_art, image_path = records["image"]
    imgnames = [STEM + ".iso", STEM + ".iso.sha256", STEM + "-packages.tsv", STEM + "-provenance.json"]
    images = scan_zip(image_path, imgnames)
    with zipfile.ZipFile(image_path) as z:
        provenance = json.loads(z.read(STEM + "-provenance.json"))
        checksum = z.read(STEM + ".iso.sha256").decode()
    assert provenance["source"]["git_commit"] == SHA
    assert provenance["iso_sha256"] == images[STEM + ".iso"]["sha256"]
    assert checksum == images[STEM + ".iso"]["sha256"] + "  " + STEM + ".iso\n"
    image_manifest = {
        "schema_version": 1, "repository": REPO, "version": "1.0.0-rc.6",
        "architecture": "amd64", "tag": "v1.0.0-rc.6", "source_commit": SHA,
        "run_id": image_run["id"], "run_attempt": 1,
        "artifact_id": image_art["id"], "artifact_name": STEM,
        "artifact_digest": image_art["digest"],
        "iso": {"name": STEM + ".iso", **images[STEM + ".iso"]},
        "assets": {n: images[n] for n in imgnames if n != STEM + ".iso"},
        "qualification": {"boot_verified": True, "installation_verified": True, "report": REPORT, "report_sha256": report_hash}
    }
    pkg_run, pkg_art, pkg_path = records["packages"]
    names = [f"{name}_1.0.0~rc6_{'amd64' if name == 'aether-control' else 'all'}.deb" for name in COMPONENTS]
    names += ["SHA256SUMS", "PACKAGE-VALIDATION.json"]
    packages = scan_zip(pkg_path, names)
    with zipfile.ZipFile(pkg_path) as z:
        checksums = z.read("SHA256SUMS").decode()
    assert checksums == "".join(packages[n]["sha256"] + "  ./" + n + "\n" for n in sorted(names[:-2]))
    packages_manifest = {
        "schema_version": 1, "repository": REPO, "version": "1.0.0-rc.6",
        "architecture": "amd64", "source_commit": SHA,
        "run_id": pkg_run["id"], "run_attempt": 1,
        "artifact_id": pkg_art["id"], "artifact_name": "aether-upgrade-packages",
        "artifact_digest": pkg_art["digest"], "artifact_size": pkg_art["size_in_bytes"],
        "packages": {n: packages[n] for n in names[:-2]},
        "sidecars": {n: packages[n] for n in names[-2:]},
        "qualification": {"vm_verified": True, "report": REPORT, "report_sha256": report_hash}
    }
    target = Path("docs/releases")
    for filename, obj in (("rc6-image.json", image_manifest), ("rc6-packages.json", packages_manifest)):
        out = target / filename
        if out.exists():
            assert json.loads(out.read_text()) == obj, f"Existing {out} differs from independently verified artifact"
        else:
            out.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
        print("Verified manifest:", out)
    image_path.unlink()
    pkg_path.unlink()

if __name__ == "__main__":
    main()
