#!/usr/bin/env python3
"""Validate deliverable identity, ownership, and an acyclic component closure."""
import argparse
import io
import json
from pathlib import Path
import subprocess
import tarfile

p=argparse.ArgumentParser()
p.add_argument('directory',type=Path)
p.add_argument('version')
a=p.parse_args()
expected={'aether-runtime','aether-release','aether-power','aether-desktop','aether-control','aether-update'}
packages={}
owners={}
for deb in sorted(a.directory.glob('*.deb')):
    fields=subprocess.check_output(['dpkg-deb','--field',str(deb),'Package','Version','Architecture','Depends'],text=True)
    metadata=dict(line.split(': ',1) for line in fields.splitlines() if ': ' in line)
    name=metadata['Package']
    if name not in expected or name in packages: raise SystemExit('Unexpected or duplicate package: '+name)
    assert metadata['Version']==a.version, 'Mixed component versions'
    assert metadata['Architecture']==('amd64' if name=='aether-control' else 'all')
    payload=subprocess.check_output(['dpkg-deb','--fsys-tarfile',str(deb)])
    with tarfile.open(fileobj=io.BytesIO(payload)) as archive:
        files=[]
        for entry in archive:
            path=entry.name.removeprefix('./')
            assert not path.startswith('/') and '..' not in Path(path).parts
            assert entry.uid==0 and entry.gid==0, 'Non-root payload owner'
            if entry.isdir(): continue
            assert path not in owners, 'Overlapping payload: '+path
            owners[path]=name
            files.append(path)
            assert not path.endswith(('.pyc','.key','.secret')), 'Unexpected generated/private payload'
        packages[name]={'file':deb.name,'version':metadata['Version'],'dependencies':metadata['Depends'],'file_count':len(files)}
assert set(packages)==expected, 'Incomplete component set'
assert 'var/lib/aether-power/profile' not in owners, 'Mutable power profile must not be package-owned'
assert owners['usr/lib/aether/update_model.py']=='aether-update'
assert owners['usr/share/aether/release.json']=='aether-release'
assert owners['usr/bin/aether-desktop-migrate']=='aether-desktop'
assert owners['usr/bin/aether-control']=='aether-control'
assert 'usr/lib/os-release' not in owners, 'Do not overwrite diverted Debian metadata through dpkg'
# Dependencies between Aether components must be exact and cycle-free.
edges={}
for name, data in packages.items():
    edges[name]=[]
    for dep in data['dependencies'].split(','):
        dep=dep.strip()
        if dep.startswith('aether-'):
            target=dep.split()[0]
            assert target in packages and dep==f'{target} (= {a.version})', 'Incomplete component closure: '+dep
            edges[name].append(target)
def walk(name, trail):
    assert name not in trail, 'Circular dependency'
    for target in edges[name]: walk(target,trail+[name])
for name in packages: walk(name,[])
for name in ('aether-power','aether-release'):
    data=subprocess.check_output(['dpkg-deb','--ctrl-tarfile',str(a.directory/packages[name]['file'])])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        names={x.name.removeprefix('./'):x for x in archive}
        assert 'postinst' in names and names['postinst'].mode & 0o111
        if name=='aether-power': assert 'preinst' in names and names['preinst'].mode & 0o111
report={'version':a.version,'packages':packages,'payload_files':len(owners),'validation':'passed'}
(a.directory/'PACKAGE-VALIDATION.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'packages':len(packages),'files':len(owners),'validation':'passed'}))
