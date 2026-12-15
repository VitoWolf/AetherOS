#!/usr/bin/env bash
# Export authenticated Debian tools for unprivileged, isolated local QA.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
project=$(pwd -P)
work="$project/.build/sdk-export"
mkdir -p "$work/debs" "$work/root" "$project/sdk-output"
apt-get update
apt-get upgrade -y --no-install-recommends
apt-get install -y --no-install-recommends \
  build-essential cmake ninja-build pkg-config python3 python3-pyqt6 python3-pil \
  qt6-base-dev qt6-declarative-dev qt6-tools-dev-tools qt6-svg-plugins libqt6svg6 \
  libkf6windowsystem-dev libkf6kio-dev libkf6solid-dev libkf6svg-dev libkf6config-dev \
  qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtquick-dialogs \
  qml6-module-qtquick-window qml6-module-qtquick-templates qml6-module-qtqml-workerscript \
  qml6-module-qtquick-effects qml6-module-org-kde-kcmutils \
  plasma-desktop plasma-workspace kwin-x11 kio-extras kio-fuse \
  xvfb xauth xdotool dbus-x11 qemu-system-x86 qemu-utils ovmf seabios \
  squashfs-tools xorriso gnupg gpgv dpkg-dev nodejs xz-utils git ca-certificates fonts-inter
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' | \
  awk -F '\t' '$3 == "installed" { print $1 "\t" $2 }' | sort > "$work/packages.tsv"
mapfile -t requests < <(awk -F '\t' '{ print $1 "=" $2 }' "$work/packages.tsv")
(cd "$work/debs" && apt-get download "${requests[@]}")
for package in "$work/debs/"*.deb; do dpkg-deb -x "$package" "$work/root"; done
for pair in bin:usr/bin sbin:usr/sbin lib:usr/lib lib64:usr/lib64; do
  name=${pair%%:*}; target=${pair#*:}
  if [[ ! -e "$work/root/$name" && ! -L "$work/root/$name" ]]; then ln -s "$target" "$work/root/$name"; fi
done
mkdir -p "$work/root/"{tmp,proc,sys,dev,run,workspace,home/agent}
chmod 1777 "$work/root/tmp"
printf 'root:x:0:0:root:/root:/bin/bash\nagent:x:1000:1000:QA:/home/agent:/bin/bash\nnobody:x:65534:65534:nobody:/nonexistent:/usr/sbin/nologin\n' > "$work/root/etc/passwd"
printf 'root:x:0:\nagent:x:1000:\nnogroup:x:65534:\n' > "$work/root/etc/group"
install -m644 "$work/packages.tsv" "$work/root/SDK-PACKAGES.tsv"
# Only extracted public Debian package payloads are exported. No runner HOME,
# dpkg-generated host keys, repository credentials or Actions files enter SDK.
tar -C "$work/root" -c . | xz -T2 -3 > "$work/sdk.tar.xz"
split -b 160M -d -a2 --numeric-suffixes=1 "$work/sdk.tar.xz" "$project/sdk-output/sdk.part"
python3 - "$work/sdk.tar.xz" "$project/sdk-output" <<'PY'
import hashlib,json,os,pathlib,sys
archive,output=map(pathlib.Path,sys.argv[1:])
def ident(p):
    with p.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    return {'size':p.stat().st_size,'sha256':digest}
manifest={'schema_version':1,'repository':os.environ['GITHUB_REPOSITORY'],
 'source_commit':os.environ['GITHUB_SHA'],'run_id':os.environ['GITHUB_RUN_ID'],
 'archive':{'name':'sdk.tar.xz',**ident(archive)},
 'parts':{p.name:ident(p) for p in sorted(output.glob('sdk.part*'))},
 'scope':'Public Debian 13 packages extracted without postinst; unprivileged QA SDK'}
(output/'SDK-MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
if len(manifest['parts'])>8: raise SystemExit('SDK exceeds the bounded transfer plan')
print(json.dumps(manifest,indent=2))
PY
