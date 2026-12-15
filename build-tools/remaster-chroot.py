#!/usr/bin/python3
"""Configure a disposable Aether Live image, as real root in a chroot.

This does not operate on the running guest root. remaster-chroot.sh validates the image marker, isolates runtime mounts and
chroots here. The input directory contains the six packages and a signed Debian
mirror; production APT sources and the existing public Aether trust remain intact.
"""
from pathlib import Path
import datetime, hashlib, json, os, re, shutil, stat, subprocess, sys
INPUT = Path('/run/aether-remaster-input')
OUT = Path('/usr/share/aether/build/image-remaster')
VERSION = None
NAMES = ['aether-control','aether-desktop','aether-power','aether-release','aether-runtime','aether-update']
KEY = '1206944B41278832B3DF6568BA712D1AD1ABBC23'
URL = 'https://vitowolf.github.io/AetherOS'

def command(args, *, capture=False):
    print('REMASTER_COMMAND', ' '.join(args), flush=True)
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.STDOUT if capture else None).stdout

def package_versions():
    text = command(['/usr/bin/dpkg-query','-W','-f=${binary:Package}\t${Version}\t${db:Status-Status}\n'],capture=True)
    return {p.split('\t')[0]:p.split('\t')[1] for p in text.splitlines() if p.endswith('\tinstalled')}

def critical_metadata():
    result = {}
    for name in ['usr/bin/sudo','usr/bin/pkexec','etc/shadow','var/lib/sddm','bin','sbin','lib','lib64','etc/os-release']:
        p=Path('/')/name; st=p.lstat()
        result[name]={'uid':st.st_uid,'gid':st.st_gid,'mode':oct(st.st_mode)}
        if p.is_symlink():result[name]['target']=os.readlink(p)
    assert result['usr/bin/sudo']=={'uid':0,'gid':0,'mode':'0o104755'}, result
    assert result['usr/bin/pkexec']=={'uid':0,'gid':0,'mode':'0o104755'}, result
    assert result['etc/shadow']=={'uid':0,'gid':42,'mode':'0o100640'}, result
    assert result['bin']['target']=='usr/bin',result
    assert result['etc/os-release']['target']=='../usr/lib/os-release',result
    return result

def assert_clean_identity():
    users=[line.split(':') for line in Path('/etc/passwd').read_text().splitlines()]
    humans=[p[0] for p in users if 1000<=int(p[2])<65534]
    assert not humans, 'Image contains human/QA accounts: '+str(humans)
    assert not list(Path('/home').iterdir()),'Image contains user homes'
    shadows=[line.split(':') for line in Path('/etc/shadow').read_text().splitlines()]
    assert all(p[1].startswith(('!','*')) for p in shadows),'Unexpected image password hash'
    return [p[0] for p in users]

assert os.geteuid()==0
assert (OUT/'provenance.json').is_file(), 'This is not the prepared disposable image'
assert Path('/usr/sbin/policy-rc.d').read_text()=='#!/bin/sh\nexit 101\n'
assert not Path('/run/systemd/system').exists(),'Host systemd runtime must not be shared with image'
assert len(list((INPUT/'bundle/packages').glob('*.deb')))==6
provenance = json.loads((OUT/'provenance.json').read_text())
release = provenance['release']
assert re.fullmatch(r'[0-9][A-Za-z0-9.+~\-]{0,63}', release)
VERSION = release.replace('-rc.', '~rc')
assert (OUT/'component-SHA256SUMS').read_bytes()==(INPUT/'bundle/packages/SHA256SUMS').read_bytes(), 'Image component provenance differs from frozen package bundle'
before=package_versions()
pre_metadata=critical_metadata()
pre_users=assert_clean_identity()
bootstrap_config=Path('/etc/apt/apt.conf.d/99mmdebstrap')
if bootstrap_config.exists():
    assert bootstrap_config.read_text()=='APT::Sandbox::User "root";\nAPT::Install-Recommends "false";\n', 'Unknown bootstrap APT configuration'
    bootstrap_config.unlink()
sandbox=command(['/usr/bin/apt-config','shell','SANDBOX','APT::Sandbox::User'],capture=True).strip()
assert sandbox=="SANDBOX='_apt'", 'Standard APT sandbox user was not restored: '+sandbox
for line in (INPUT/'bundle/packages/SHA256SUMS').read_text().splitlines():
    digest,name=line.split(None,1); name=name.lstrip('*').removeprefix('./')
    assert Path(name).name==name
    assert hashlib.sha256((INPUT/'bundle/packages'/name).read_bytes()).hexdigest()==digest,name

sources=Path('/run/aether-remaster.sources.list')
sources.write_text('deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] file:/run/aether-remaster-input/debian trixie main contrib non-free non-free-firmware\n'
    'deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] file:/run/aether-remaster-input/debian trixie-updates main contrib non-free non-free-firmware\n'
    'deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] file:/run/aether-remaster-input/debian-security trixie-security main contrib non-free non-free-firmware\n')
apt=['/usr/bin/apt-get','-o','Dir::Etc::sourcelist='+str(sources),'-o','Dir::Etc::sourceparts=-',
     '-o','Acquire::Languages=none','-o','Acquire::IndexTargets::deb::DEP-11::DefaultEnabled=false',
     '-o','Acquire::CompressionTypes::Order::=uncompressed','-o','APT::Get::AllowUnauthenticated=false',
     '-o','Acquire::AllowInsecureRepositories=false','-o','Acquire::AllowDowngradeToInsecureRepositories=false']
for target in ['DEP-11-icons-small','DEP-11-icons','DEP-11-icons-hidpi','DEP-11-icons-large','DEP-11-icons-large-hidpi']:
    apt.extend(['-o','Acquire::IndexTargets::deb::'+target+'::DefaultEnabled=false'])
command(apt+['--error-on=any','update'])
debs=[str(p) for p in sorted((INPUT/'bundle/packages').glob('*.deb'))]
plan=command(apt+['--simulate','--no-install-recommends','--no-remove','install']+debs,capture=True)
(OUT/'apt-plan.txt').write_text(plan)
print(plan,flush=True)
assert not re.search(r'^Remv ',plan,re.M),'Unexpected package removal in image plan'
assert not re.search(r'^Inst linux-image-',plan,re.M),'A kernel change requires explicit new kernel/initramfs ISO stage'
command(apt+['-o','Dpkg::Options::=--force-confnew','--no-install-recommends','--no-remove','--assume-yes','install']+debs)
audit=command(['/usr/bin/dpkg','--audit'],capture=True)
assert not audit.strip(),audit
command(apt+['check'])
after=package_versions()
assert {n:after.get(n) for n in NAMES}==dict.fromkeys(NAMES,VERSION)
changed={n:v for n,v in after.items() if before.get(n)!=v}
# mapped-xattr cannot carry security.capability. Fail if a changed package's
# scripts request it; never silently publish an image with missing capabilities.
cap_scripts=[]
for package in changed:
    for suffix in ['preinst','postinst','prerm','postrm']:
        path=Path('/var/lib/dpkg/info')/(package+'.'+suffix)
        if path.is_file() and re.search(rb'\b(?:setcap|cap_set_file)\b',path.read_bytes()):cap_scripts.append(str(path))
assert not cap_scripts,'File-capability installation requires explicit preservation: '+str(cap_scripts)
ldd=command(['/usr/bin/ldd','/usr/bin/aether-control'],capture=True)
assert 'not found' not in ldd,ldd
(OUT/'native-libraries.txt').write_text(ldd)
post_metadata=critical_metadata()
post_users=assert_clean_identity()
assert ('VERSION_ID="' + release + '"') in Path('/usr/lib/os-release').read_text()
assert json.loads(Path('/etc/aether-update/remote.json').read_text())=={'url':URL,'channel':'preview','fingerprint':KEY}
expected_source='Types: deb\nURIs: '+URL+'\nSuites: preview\nComponents: main\nArchitectures: amd64\nSigned-By: /usr/share/keyrings/aether-release.gpg\n'
assert Path('/etc/apt/sources.list.d/aether-release.sources').read_text()==expected_source
Path('/run/aether-remaster-gpg').mkdir(mode=0o700)
keys=command(['/usr/bin/gpg','--batch','--no-options','--homedir','/run/aether-remaster-gpg','--with-colons','--show-keys','/usr/share/keyrings/aether-release.gpg'],capture=True)
assert 'fpr:::::::::'+KEY+':' in keys,keys
assert not list(Path('/root/.gnupg/private-keys-v1.d').glob('*'))
manifest=command(['/usr/bin/dpkg-query','-W','-f=${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\n'],capture=True)
(OUT/'package-manifest.tsv').write_text(manifest)
Path('/usr/share/aether/package-manifest.tsv').write_text(manifest)
report={'release':release,'image_package_install':'PASS','dpkg_audit':'PASS','apt_dependency_check':'PASS',
        'native_libraries':'PASS','component_versions':{n:after[n] for n in NAMES},'changed_packages':changed,
        'critical_metadata_before':pre_metadata,'critical_metadata_after':post_metadata,
        'system_users_before':pre_users,'system_users_after':post_users,'human_accounts':[],
        'file_capability_maintainer_scripts':cap_scripts,'public_ota_fingerprint':KEY,
        'private_signing_key_in_image':False,'hardware_qualification':False,'apt_sandbox_user':'_apt',
        'base_kernel_preserved':True,'image_build_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'build_timestamp_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(OUT/'image-verification.json').write_text(json.dumps(report,indent=2)+'\n')
# Image hygiene. Runtime mounts disappear when the outer wrapper unmounts them.
for pattern in ['ssh_host_*']:
    for p in Path('/etc/ssh').glob(pattern):p.unlink()
for name in ['/var/lib/systemd/random-seed','/root/.bash_history']:
    Path(name).unlink(missing_ok=True)
for name in ['/root/.cache','/root/.gnupg']:
    p=Path(name)
    if p.exists():shutil.rmtree(p)
Path('/etc/machine-id').write_text('')
Path('/var/lib/dbus/machine-id').unlink(missing_ok=True)
Path('/var/lib/dbus/machine-id').symlink_to('/etc/machine-id')
for directory in ['/tmp','/var/tmp','/var/lib/apt/lists','/var/cache/apt/archives']:
    for p in Path(directory).iterdir():
        if p.is_dir() and not p.is_symlink():shutil.rmtree(p)
        else:p.unlink()
for p in Path('/var/log').rglob('*'):
    if p.is_file() and not p.is_symlink():p.write_bytes(b'')
Path('/usr/sbin/policy-rc.d').unlink()
assert_clean_identity()
print('AETHER_IMAGE_CHROOT_PASS',flush=True)
