import hashlib,json,pathlib,subprocess,tempfile,zipfile,stat
R="VitoWolf/AetherOS"
S="2f8ea05b7488e054f6f105ee3796d3b43e3522c3"
D="3aacf8c226fc7141fc2c8f6f89d03eb6bc9783e99d54cb02ea13eafa5161842c"
A=17419416513
B=50756294939
stem="Aether-OS-1.0.0-rc.7-amd64"
def api(p):
    return json.loads(subprocess.check_output(["gh","api",f"repos/{R}/{p}"]))
for run,sha,path in [(B,S,"image-build.yml"),(50758488142,"c561afa9abe6499eb25bbff725d15122ff274a64","rc7-boot-qualification.yml"),(50782320301,"ffa1912cfa8224ff9b1c1931893f3524b73ecaa6","rc7-install-vm.yml")]:
    r=api(f"actions/runs/{run}")
    assert r["head_sha"]==sha and r["conclusion"]=="success" and r["status"]=="completed" and r["path"].split("@")[0]==".github/workflows/"+path
a=api(f"actions/artifacts/{A}")
assert a["digest"]=="sha256:"+D and a["workflow_run"]["id"]==B and not a["expired"]
with tempfile.TemporaryDirectory() as tmp:
    p=pathlib.Path(tmp)/"iso.zip"
    with p.open("wb") as out: subprocess.run(["gh","api",f"repos/{R}/actions/artifacts/{A}/zip"],stdout=out,check=True)
    with p.open("rb") as f: assert hashlib.file_digest(f,"sha256").hexdigest()==D
    names={stem+".iso",stem+".iso.sha256",stem+"-packages.tsv",stem+"-provenance.json"}
    assets={}
    with zipfile.ZipFile(p) as z:
        assert len(z.infolist())==4 and set(z.namelist())==names
        for e in z.infolist():
            assert not e.is_dir() and stat.S_IFMT(e.external_attr>>16) in (0,stat.S_IFREG)
            with z.open(e) as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
            assets[e.filename]={"size":e.file_size,"sha256":digest}
        iso=assets.pop(stem+".iso")
        assert z.read(stem+".iso.sha256").decode()==iso["sha256"]+"  "+stem+".iso\n"
        prov=json.loads(z.read(stem+"-provenance.json"))
        assert prov["source"]["git_commit"]==S and prov["iso_sha256"]==iso["sha256"]
report=pathlib.Path("docs/releases/RC7-ISO-QUALIFICATION.it.md")
report.write_text("# RC7 ISO: qualificazione virtuale\n\nBuild 50756294939: successo. BIOS e UEFI 50758488142: successo. Installazione Calamares e avvio indipendente UEFI 50782320301: successo. Artefatto esatto 17419416513, SHA256 ZIP "+D+".\n\nHardware fisico non verificato.\n")
m={"schema_version":1,"repository":R,"version":"1.0.0-rc.7","architecture":"amd64","tag":"v1.0.0-rc.7","source_commit":S,"run_id":B,"run_attempt":1,"artifact_id":A,"artifact_name":stem,"artifact_digest":"sha256:"+D,"iso":{"name":stem+".iso",**iso},"assets":assets,"qualification":{"boot_verified":True,"installation_verified":True,"report":str(report),"report_sha256":hashlib.sha256(report.read_bytes()).hexdigest()}}
pathlib.Path("docs/releases/rc7-image.json").write_text(json.dumps(m,indent=2,sort_keys=True)+"\n")
