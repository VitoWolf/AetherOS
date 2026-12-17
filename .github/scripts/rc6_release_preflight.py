#!/usr/bin/env python3
"""Fail-closed RC6 promotion preflight: exact manifests, VM upgrade, rollback and GUI evidence."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import time
import zipfile
from PIL import Image

REPO = "VitoWolf/AetherOS"
OTA_RUN = 50091962640
INSTALL_RUN = 50076526485
INSTALL_ARTIFACT = 17130588051
INSTALL_DIGEST = "sha256:d8e6d9e776186cb21f1340cc27a3b5d34360023adecc11bc526151495a49d321"
SOURCE = "d26cdfcd0637228188f3748b2721c510d6dc4b93"

def api(path):
    return json.loads(subprocess.check_output(["gh","api",f"repos/{REPO}/{path}"],timeout=60))

def archive(artifact, bound):
    assert artifact["expired"] is False
    assert 0 < artifact["size_in_bytes"] <= bound
    blob = subprocess.check_output(["gh","api",f"repos/{REPO}/actions/artifacts/{artifact['id']}/zip"],timeout=300)
    assert len(blob)==artifact["size_in_bytes"]
    assert artifact["digest"]=="sha256:"+hashlib.sha256(blob).hexdigest()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names=z.namelist()
        assert len(names)==len(set(names))
        assert all(not x.is_dir() for x in z.infolist())
        assert sum(x.file_size for x in z.infolist())<=4*bound
        return {n:z.read(n) for n in names if z.getinfo(n).file_size <= 16*1024**2}

def load(script,name):
    spec=importlib.util.spec_from_file_location(name,Path(".github/scripts")/script)
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

def main():
    assert os.getenv("GITHUB_REPOSITORY")==REPO
    assert os.getenv("GITHUB_REF")=="refs/heads/development/rc6-visual-redesign"
    image=load("publish_image_rc6.py","rc6_image")
    packages=load("promote_packages_rc6.py","rc6_packages")
    image_manifest,_=image.load_manifest(Path(image.MANIFEST))
    pkg_manifest=packages.load_manifest(Path(packages.MANIFEST))
    assert image_manifest["source_commit"]==pkg_manifest["source_commit"]==SOURCE
    image.validate_git(Path.cwd(),os.environ["GITHUB_SHA"],image_manifest,Path(image.MANIFEST))
    packages.validate_git(Path.cwd(),os.environ["GITHUB_SHA"],pkg_manifest,Path(packages.MANIFEST))
    # Confirm all upstream compiled ISO, exact packages and real installation evidence.
    subprocess.run(["python3","-I",".github/scripts/rc6_qualification_gate.py"],check=True)
    # The installed GUI evidence must be genuinely rendered, not just a successful CLI test.
    install=api(f"actions/artifacts/{INSTALL_ARTIFACT}")
    assert install["digest"]==INSTALL_DIGEST and install["workflow_run"]["id"]==INSTALL_RUN
    evidence=archive(install,16*1024**2)
    for filename in ("live/live-desktop.png","installed/installed-stable-0.png"):
        assert filename in evidence, ("Missing actual rendered GUI screenshot",filename)
        with Image.open(io.BytesIO(evidence[filename])) as screenshot:
            screenshot.load()
            assert screenshot.size==(1440,900)
            pixels=list(screenshot.convert("RGB").resize((144,90)).getdata())
            assert len(set(pixels))>100 and sum(max(p)>32 for p in pixels)>len(pixels)*0.20
    # Require real RC5 -> RC6 package upgrade, rollback, recovery and final upgrade
    # inside an isolated QEMU guest before public signing can ever be attempted.
    deadline=time.monotonic()+3600
    while True:
        run=api(f"actions/runs/{OTA_RUN}")
        assert run["head_branch"]=="development/rc6-visual-redesign"
        assert run["repository"]["full_name"]==REPO and run["head_repository"]["full_name"]==REPO
        if run["status"]=="completed":
            assert run["conclusion"]=="success", "RC6 VM OTA did not qualify"
            break
        assert time.monotonic()<deadline, "Timed out waiting for real VM OTA proof"
        time.sleep(20)
    artifacts=api(f"actions/runs/{OTA_RUN}/artifacts?per_page=100")["artifacts"]
    matches=[a for a in artifacts if a["name"]=="rc6-ota-vm-evidence" and not a["expired"]]
    assert len(matches)==1
    ota=archive(matches[0],32*1024**2)
    serial=ota["serial.log"].decode(errors="replace").replace("\r","")
    for marker in ("BASELINE","UPGRADE","ROLLBACK","AUTOMATIC_RECOVERY","FINAL"):
        assert "AETHER_QA_"+marker+"_PASS" in serial.splitlines(),marker
    assert "AETHER_QA_FAILED " not in serial
    entries=json.loads(ota["package-identities.json"])
    for filename,identity in pkg_manifest["packages"].items():
        assert entries[filename]==identity,filename
    result={"version":"1.0.0-rc.6","source":SOURCE,"result":"release-candidate-evidence-qualified",
            "installer_run":INSTALL_RUN,"ota_run":OTA_RUN,
            "ota_evidence_artifact":matches[0]["id"],"ota_evidence_digest":matches[0]["digest"],
            "checks":["ISO manifest","package manifest","source ancestry","bios/uefi","installer",
                      "live and installed GUI screenshots","real OTA","rollback","automatic recovery"]}
    out=Path("qa/rc6-release")
    out.mkdir(parents=True,exist_ok=True)
    (out/"qualification.json").write_text(json.dumps(result,indent=2)+"\n")
    print("PASS RC6 prerelease qualification - publication requires separate official signer and public verification")

if __name__=="__main__":
    main()
