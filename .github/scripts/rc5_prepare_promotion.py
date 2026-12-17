#!/usr/bin/env python3
"""One-shot gate for the exact RC5 candidate. No QA success is synthesized."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import zipfile

REPO="VitoWolf/AetherOS"
SOURCE="57da8970fe4c7ae94e6af0db5092b62f7053e086"
RUNS={
    49639483190:(SOURCE,{"package"}),
    49639483378:(SOURCE,{"image"}),
    49639700307:("b7b6f55b1828d5d6133d1a41b8015ae70942efb3",{"boot (bios)","boot (uefi)"}),
    49639953481:("56f88344201a9cd171c94e438f97c1f7468addff",{"ota"}),
    50021179417:("a6bde2aff25c4f8f896886239bcb721c8b70e0a3",{"fresh-install"}),
}
ISO_ART=16928116331
ISO_DIGEST="sha256:e7b1521b41e54fc17b6446879e371b1701b01dcabec8eb8b17ea4701c000cf49"
DEB_ART=16925954718
DEB_DIGEST="sha256:dcf53d07daf115bb80e1a9cc8a79b222ac8b316dbd1067ea9325211df3d80756"
VERSION="1.0.0-rc.5"
STEM="Aether-OS-"+VERSION+"-amd64"
NAMES={f"{n}_1.0.0~rc5_{'amd64' if n=='aether-control' else 'all'}.deb" for n in
       ("aether-control","aether-desktop","aether-power","aether-release","aether-runtime","aether-update")}
SIDE={"SHA256SUMS","PACKAGE-VALIDATION.json"}
IMAGE_SIDE={STEM+".iso.sha256",STEM+"-packages.tsv",STEM+"-provenance.json"}

def api(path):
    return json.loads(subprocess.check_output(["gh","api","repos/"+REPO+path],timeout=90))

def check(ok,message):
    if not ok:raise RuntimeError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def artifact(run,name):
    values=api(f"/actions/runs/{run}/artifacts?per_page=100")["artifacts"]
    matches=[a for a in values if a["name"]==name and not a["expired"]]
    check(len(matches)==1,"Expected one artifact: "+name)
    a=matches[0]
    check(re.fullmatch(r"sha256:[0-9a-f]{64}",a.get("digest","")) is not None,"Missing digest")
    return a

def read_zip(a):
    check(0<a["size_in_bytes"]<=64*1024**2,"Evidence exceeds bound")
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/"evidence.zip"
        with path.open("wb") as stream:
            subprocess.run(["gh","api",f"repos/{REPO}/actions/artifacts/{a['id']}/zip"],stdout=stream,check=True,timeout=240)
        check(path.stat().st_size==a["size_in_bytes"],"Evidence size mismatch")
        check("sha256:"+sha(path.read_bytes())==a["digest"],"Evidence digest mismatch")
        with zipfile.ZipFile(path) as z:
            names=z.namelist()
            check(len(names)==len(set(names)),"Duplicate evidence names")
            check(sum(i.file_size for i in z.infolist())<=256*1024**2,"Evidence expansion exceeds limit")
            return {i.filename:z.read(i) for i in z.infolist()
                    if not i.is_dir() and i.file_size<=16*1024**2 and i.filename.endswith((".json",".txt",".log"))}

def wait_runs():
    deadline=time.monotonic()+5400
    pending=set(RUNS)
    result={}
    while pending and time.monotonic()<deadline:
        for run in sorted(pending.copy()):
            info=api(f"/actions/runs/{run}")
            expected,jobs=RUNS[run]
            check(info["head_sha"]==expected,f"Unexpected source in run {run}")
            if info["status"]=="completed":
                check(info["conclusion"]=="success",f"Run {run} did not pass; no promotion")
                actual=api(f"/actions/runs/{run}/jobs?per_page=100")["jobs"]
                check({j["name"] for j in actual}==jobs and len(actual)==len(jobs)
                      and all(j["conclusion"]=="success" for j in actual),f"Incomplete jobs {run}")
                result[run]=info
                pending.remove(run)
                print("Verified successful run",run,flush=True)
        if pending:time.sleep(20)
    check(not pending,"Qualification deadline expired")
    return result

def main():
    check(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/development/rc5-experience","Unexpected release context")
    runs=wait_runs()
    image=artifact(49639483378,STEM)
    packages=artifact(49639483190,"aether-upgrade-packages")
    check(image["id"]==ISO_ART and image["digest"]==ISO_DIGEST,"Wrong ISO artifact")
    check(packages["id"]==DEB_ART and packages["digest"]==DEB_DIGEST,"Wrong package artifact")
    evidence={}
    identities=None
    for mode in ("bios","uefi"):
        a=artifact(49639700307,"rc5-boot-"+mode)
        e=read_zip(a)
        ident=json.loads(e["asset-identities.json"])
        check(identities is None or identities==ident,"Firmware tests used different bytes")
        identities=ident
        for run,expected in ((49639483378,image),(49639483190,packages)):
            actual=json.loads(e[f"build-artifact-{run}.json"])
            check(actual["id"]==expected["id"] and actual["digest"]==expected["digest"],"Boot artifact identity mismatch")
        stable=e[f"{mode}/stability.txt"].decode()
        graphics=e[f"{mode}/graphics.txt"].decode()
        check("SELECTED_SESSION=plasmax11.desktop" in graphics and "GRAPHICS_X11" in graphics
              and "compositing is not active" in graphics.lower(),"Wrong compatibility session")
        check(all(s in stable for s in ("ActiveState=active","NRestarts=0","Result=success","PLASMA_SOFTWARE_BACKEND")),"Unstable Plasma")
        check(not re.search(r"KCrash:|crashing|segmentation fault|status=255/EXCEPTION",stable,re.I),"Crash recorded")
        ex=json.loads(e[f"{mode}/exit.json"])
        check(ex["qemu_exit_code"]==0 and ex["error"] is None,"Unclean VM exit")
        evidence[mode]={"artifact_id":a["id"],"digest":a["digest"]}
    check(set(identities["iso"])==IMAGE_SIDE|{STEM+".iso"},"Wrong image asset set")
    check(set(identities["debs"])==NAMES|SIDE,"Wrong package asset set")
    ota=artifact(49639953481,"rc5-ota-vm-evidence")
    e=read_zip(ota)
    ids=json.loads(e["package-identities.json"])
    check(all(ids[n]==identities["debs"][n] for n in NAMES),"OTA did not use exact package bytes")
    serial=e["serial.log"].decode(errors="replace").splitlines()
    for marker in ("BASELINE","UPGRADE","ROLLBACK","AUTOMATIC_RECOVERY","FINAL"):
        check("AETHER_QA_"+marker+"_PASS" in serial,"Missing actual OTA marker "+marker)
    check(not any(l.startswith("AETHER_QA_FAILED ") for l in serial),"OTA failure marker")
    evidence["ota"]={"artifact_id":ota["id"],"digest":ota["digest"]}
    install=artifact(50021179417,"rc5-real-install-evidence")
    e=read_zip(install)
    ready=e["live/preinstall.txt"].decode()
    check(all(line in ready.splitlines() for line in ("plasmax11.desktop","ActiveState=active","NRestarts=0","migration-marker-present","GRAPHICS_X11","PLASMA_SOFTWARE_BACKEND")),"Missing actual live session readiness evidence")
    launch=e["live/installer-launch.txt"].decode()
    check(any(marker in launch.splitlines() for marker in ("Desktop shortcut activated by Return","INSTALLED_DESKTOP_EXEC_STARTED","INSTALLER_ALREADY_RUNNING")),"Missing installer launch record")
    proof=json.loads(e["installed-verification.json"])
    ident=json.loads(e["iso-identity.json"])
    check(ident["source"]==SOURCE and ident["sha256"]==identities["iso"][STEM+".iso"]["sha256"]
          and ident["size"]==identities["iso"][STEM+".iso"]["size"],"Installation used wrong ISO")
    actual=json.loads(e["iso-artifact.json"])
    check(actual["id"]==image["id"] and actual["digest"]==image["digest"],"Install artifact mismatch")
    check(proof["gui_session_proof"] is True and proof["iso_detached"] is True and proof["installed_components"]==6
          and proof["account_profile"]=="passwordless-local","Missing installed GUI proof")
    check(proof["installer"]["offline"] is True and proof["installer"]["media_repository_signature_checked"] is True
          and proof["installer"]["firmware"]=="efi","Installation not qualified")
    evidence["install"]={"artifact_id":install["id"],"digest":install["digest"]}
    dest=Path("docs/releases")
    report=dest/"RC5-QUALIFICATION.it.md"
    check(not report.exists() and not (dest/"rc5-image.json").exists() and not (dest/"rc5-packages.json").exists(),"Existing manifest must not be overwritten")
    body=f"""# Aether OS 1.0.0-rc.5 — qualifica del candidato Preview

Sorgente esatto: {SOURCE}.

Le cinque esecuzioni GitHub Actions vincolate al candidato sono concluse con successo:
- [Compilazione pacchetti e 334 test](https://github.com/{REPO}/actions/runs/49639483190).
- [Compilazione immagine](https://github.com/{REPO}/actions/runs/49639483378).
- [Avvio BIOS e UEFI, X11 software, stabilità Plasma](https://github.com/{REPO}/actions/runs/49639700307).
- [OTA RC4→RC5, rollback esplicito, recupero automatico e conservazione dati di prova](https://github.com/{REPO}/actions/runs/49639953481).
- [Installer reale, avvio senza ISO, sessione utente e verifica offline](https://github.com/{REPO}/actions/runs/50021179417).

Il gate ha verificato le identità degli artifact originali, i due report di avvio, la corrispondenza dei sei DEB effettivi con il test OTA, i cinque marker seriali e il risultato dell'installazione dell'identica ISO.

Limiti: prove virtuali QEMU, non certificazione hardware fisico; repository OTA locale firmato con chiave temporanea su fixture RC4; non è una prova di perdita fisica di alimentazione. La modalità grafica software ha effetti ridotti. L'accesso senza password è stato verificato in un'installazione personale di prova. Il trasporto HTTPS pubblico e la firma di produzione restano compito della pipeline ufficiale successiva. RC5 è una release candidate, non la versione 1.0.0 stabile.

Identità verificate:
"""
    body+="\n"+json.dumps({"source":SOURCE,"image_artifact":image["id"],"image_digest":image["digest"],
                            "package_artifact":packages["id"],"package_digest":packages["digest"],
                            "assets":identities,"evidence":evidence},indent=2)+"\n"
    report.write_text(body,encoding="utf-8")
    qa={"report":str(report),"report_sha256":sha(report.read_bytes())}
    common={"schema_version":1,"repository":REPO,"version":VERSION,"architecture":"amd64","source_commit":SOURCE}
    pm={**common,"run_id":49639483190,"run_attempt":runs[49639483190]["run_attempt"],
        "artifact_id":packages["id"],"artifact_name":packages["name"],"artifact_digest":packages["digest"],
        "artifact_size":packages["size_in_bytes"],"packages":{n:identities["debs"][n] for n in sorted(NAMES)},
        "sidecars":{n:identities["debs"][n] for n in sorted(SIDE)},"qualification":{**qa,"vm_verified":True}}
    im={**common,"tag":"v"+VERSION,"run_id":49639483378,"run_attempt":runs[49639483378]["run_attempt"],
        "artifact_id":image["id"],"artifact_name":image["name"],"artifact_digest":image["digest"],
        "iso":{"name":STEM+".iso",**identities["iso"][STEM+".iso"]},
        "assets":{n:identities["iso"][n] for n in sorted(IMAGE_SIDE)},
        "qualification":{**qa,"boot_verified":True,"installation_verified":True}}
    for name,value in (("rc5-packages.json",pm),("rc5-image.json",im)):
        (dest/name).write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")
    for filename,manifest in (("promote_packages.py","rc5-packages.json"),("publish_image.py","rc5-image.json")):
        spec=importlib.util.spec_from_file_location(filename,Path(__file__).with_name(filename))
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.load_manifest(dest/manifest)
    print("All qualification gates passed; exact manifests generated.",flush=True)

if __name__=="__main__":main()
