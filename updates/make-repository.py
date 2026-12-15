#!/usr/bin/env python3
"""Build a signed APT channel from existing .deb files; no secret keys are copied."""
import argparse, datetime as dt, gzip, hashlib, os, re, shutil, subprocess
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("root",type=Path);p.add_argument("channel",choices=["stable","preview","developer"])
p.add_argument("packages",type=Path);p.add_argument("fingerprint")
p.add_argument("--expires",type=int,default=90)
a=p.parse_args()
if not re.fullmatch(r"[A-Fa-f0-9]{40,64}",a.fingerprint):p.error("Full signing fingerprint required")
root=a.root.resolve(); root.mkdir(parents=True,exist_ok=True)
pool=root/"pool"/a.channel; pool.mkdir(parents=True,exist_ok=True)
files=sorted(a.packages.glob("*.deb"))
if not files:p.error("No packages")
for f in files:
    if not re.fullmatch(r"[A-Za-z0-9.+~_-]+\.deb",f.name):p.error("Bad package filename")
    arch=subprocess.check_output(["dpkg-deb","-f",str(f),"Architecture"],text=True).strip()
    if arch not in ("all","amd64"):p.error("Unsupported architecture")
    target=pool/f.name
    if target.exists() and hashlib.sha256(target.read_bytes()).digest()!=hashlib.sha256(f.read_bytes()).digest():
        p.error('Immutable package version: '+f.name+' already exists with different content')
    if not target.exists(): shutil.copy2(f,target)
dist=root/"dists"/a.channel; index=dist/"main/binary-amd64";index.mkdir(parents=True,exist_ok=True)
data=subprocess.check_output(["dpkg-scanpackages","--multiversion","pool/"+a.channel,"/dev/null"],cwd=root)
(index/"Packages").write_bytes(data); (index/"Packages.gz").write_bytes(gzip.compress(data,mtime=0))
now=dt.datetime.now(dt.timezone.utc)
from email.utils import format_datetime
release=f"Origin: Aether OS\nLabel: Aether OS\nSuite: {a.channel}\nCodename: {a.channel}\nDate: {format_datetime(now,usegmt=True)}\nArchitectures: amd64\nComponents: main\nDescription: Aether OS signed updates\n"
if a.expires>0:release+=f"Valid-Until: {format_datetime(now+dt.timedelta(days=a.expires),usegmt=True)}\n"
release+="SHA256:\n"
for f in sorted(index.glob("Packages*")):
    b=f.read_bytes();release+=f" {hashlib.sha256(b).hexdigest()} {len(b):16d} {f.relative_to(dist)}\n"
(dist/"Release").write_text(release)
for name,opts in [("InRelease",["--clearsign"]),("Release.gpg",["--armor","--detach-sign"])]:
    # Only the signing job supplies this value. Never pass it in argv or logs.
    secret=os.environ.get("AETHER_GPG_PASSPHRASE")
    env=dict(os.environ);env.pop("AETHER_GPG_PASSPHRASE",None)
    flags=["--pinentry-mode","loopback","--passphrase-fd","0"] if secret is not None else []
    subprocess.run(["gpg","--batch","--yes"]+flags+["--local-user",a.fingerprint,"--digest-algo","SHA256","--output",str(dist/name)]+opts+[str(dist/"Release")],check=True,env=env,**({"input":secret+"\n","text":True} if secret is not None else {}))
(root/".nojekyll").touch()
