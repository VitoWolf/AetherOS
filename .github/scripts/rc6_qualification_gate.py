#!/usr/bin/env python3
"""Read-only, fail-closed RC6 qualification: exact upstream GitHub runs and artifacts."""
import json
import os
from pathlib import Path
import subprocess

REPO = "VitoWolf/AetherOS"
SOURCE = "d26cdfcd0637228188f3748b2721c510d6dc4b93"
EXPECTED = (
    (50056252111, "Aether-OS-1.0.0-rc.6-amd64", 17118392876,
     "sha256:f2e27f99cf9efa297c19c72ad6babca0260cca86cee0ea70ef0d721c428da21b"),
    (50056252146, "aether-upgrade-packages", 17117364932,
     "sha256:eb18f349a12c7a67f5099e291ea2abcdcf897b0460c64a41bb35d120c08a8579"),
    (50058099368, "rc6-boot-evidence-uefi", 17119730125,
     "sha256:b18a0246a8d1df8393cd84ffa8c1bb26f660f2b2426c02b7cbf5a962b35e15b8"),
    (50058099368, "rc6-boot-evidence-bios", 17119278373,
     "sha256:23c105ac437997f4c775b4f8df2440be27f14ab6a24ddbcc38c17fb5b61fd210"),
    (50076526485, "rc6-real-install-evidence", 17130588051,
     "sha256:d8e6d9e776186cb21f1340cc27a3b5d34360023adecc11bc526151495a49d321"),
    (50076526485, "rc6-installed-disk-checkpoint", 17131128042,
     "sha256:b75ad9e1e33641224c592b3379ba1d981deb245a05fb76538d13bb9f3dec7be3"),
)

def api(path):
    result = subprocess.run(["gh", "api", f"repos/{REPO}/{path}"], capture_output=True,
                            text=True, timeout=40, check=True)
    return json.loads(result.stdout)

def verify():
    assert os.getenv("GITHUB_REPOSITORY") == REPO
    assert os.getenv("GITHUB_REF") == "refs/heads/development/rc6-visual-redesign"
    assert os.getenv("GITHUB_ACTIONS") == "true"
    evidence = {"schema": 1, "source": SOURCE, "checks": []}
    runs = {}
    for run_id, name, artifact_id, digest in EXPECTED:
        if run_id not in runs:
            run = api(f"actions/runs/{run_id}")
            assert run["status"] == "completed" and run["conclusion"] == "success", run_id
            assert run["head_repository"]["full_name"] == REPO and run["repository"]["full_name"] == REPO
            assert run["head_branch"] == "development/rc6-visual-redesign"
            assert run["run_attempt"] == 1
            if run_id in (50056252111, 50056252146):
                assert run["head_sha"] == SOURCE, (run_id, run["head_sha"])
            runs[run_id] = run
        artifact = api(f"actions/artifacts/{artifact_id}")
        assert artifact["name"] == name and artifact["expired"] is False
        assert artifact["digest"] == digest
        assert artifact["workflow_run"]["id"] == run_id
        assert artifact["workflow_run"]["head_sha"] == runs[run_id]["head_sha"]
        evidence["checks"].append({"run": run_id, "artifact": artifact_id,
                                   "name": name, "digest": digest, "verified": True})
    # This report qualifies the observed CI evidence only. It MUST NOT authorize signing
    # or publication: visual review, OTA migration and signature remain separate gates.
    evidence["status"] = "technical-qa-passed-not-release-approved"
    out = Path("qa/rc6-gate")
    out.mkdir(parents=True, exist_ok=True)
    (out / "qualification.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print("PASS: verified exact ISO, packages, BIOS, UEFI and fresh-install evidence")
    print("NOT APPROVED: signed OTA, release publication and manual visual QA")

if __name__ == "__main__":
    verify()
