#!/usr/bin/env bash
# Remove build-only tools from an isolated image, preserving its declared runtime.
# SPDX-License-Identifier: GPL-3.0-or-later
set -Eeuo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
unset LD_PRELOAD LD_LIBRARY_PATH PYTHONPATH PYTHONHOME APT_CONFIG
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8
mode=${1:---plan}
[[ "$mode" == --plan || "$mode" == --apply ]] || { echo 'Usage: trim-image.sh --plan|--apply' >&2; exit 2; }
[[ $(id -u) == 0 && ${AETHER_IMAGE_BUILD:-} == 1 && -f /aether-source/VERSION && -f /etc/debian_version ]] || {
  echo 'Run only inside the prepared image with AETHER_IMAGE_BUILD=1 and /aether-source mounted.' >&2
  exit 2
}
[[ ! -d /run/systemd/system ]] || { echo 'Refusing to trim a running systemd system; use the offline image chroot.' >&2; exit 2; }
project=/aether-source
evidence=/usr/share/aether/build/trim
install -d "$evidence"
temporary=$(mktemp -d /tmp/aether-trim.XXXXXXXX)
trap 'rm -rf "$temporary"' EXIT
dpkg-query -W -f='${binary:Package}\t${Version}\t${Installed-Size}\t${Status}\n' > "$evidence/packages-before.tsv"

# Only a private copy of APT's manual/automatic marks is changed during --plan.
if [[ -f /var/lib/apt/extended_states ]]; then
  cp /var/lib/apt/extended_states "$temporary/extended_states"
else
  : > "$temporary/extended_states"
fi
python3 - "$project" "$temporary" "$evidence" <<'PY'
from pathlib import Path
import json, re, sys
project, temporary, evidence = map(Path, sys.argv[1:])
packages = {}
for paragraph in Path('/var/lib/dpkg/status').read_text().split('\n\n'):
    fields = {}
    for line in paragraph.splitlines():
        if line and not line[0].isspace() and ': ' in line:
            key, value = line.split(': ', 1)
            fields[key] = value
    if fields.get('Status') == 'install ok installed':
        packages[fields['Package']] = fields
def manifest(name):
    result = set()
    for line in (project / 'build-tools' / name).read_text().splitlines():
        value = line.split('#', 1)[0].strip()
        if not value:
            continue
        if not re.fullmatch(r'[a-z0-9][a-z0-9+.-]*', value):
            raise SystemExit('Invalid package name in ' + name + ': ' + value)
        result.add(value)
    return result
runtime = manifest('packages-runtime.txt') | manifest('runtime-rc3.txt') | {
    'aether-runtime', 'aether-release', 'aether-power',
    'aether-desktop', 'aether-control', 'aether-update',
    'xauth', 'squashfs-tools', 'qdbus-qt6', 'xserver-xorg',
}
missing = runtime - packages.keys()
if missing:
    raise SystemExit('Runtime packages missing before trimming: ' + ', '.join(sorted(missing)))
critical = {name for name, values in packages.items()
            if values.get('Essential') == 'yes' or values.get('Protected') == 'yes'
            or values.get('Priority') == 'required'}
critical |= {name for name in packages if name.startswith(('linux-image-', 'grub-', 'grub2-', 'shim-'))}
protected = runtime | critical
build_only = (manifest('packages-build.txt') | {'libfakeroot', 'fakeroot'}) - protected
build_only &= packages.keys()
for filename, values in [('protected.txt', protected), ('build-only.txt', build_only)]:
    (temporary / filename).write_text(''.join(name + '\n' for name in sorted(values)))
(evidence / 'declared-runtime.txt').write_text(''.join(name + '\n' for name in sorted(runtime)))
(evidence / 'protected-packages.txt').write_text(''.join(name + '\n' for name in sorted(protected)))
(evidence / 'build-only-packages.txt').write_text(''.join(name + '\n' for name in sorted(build_only)))
PY
mapfile -t protected < "$temporary/protected.txt"
mapfile -t build_only < "$temporary/build-only.txt"
apt-mark -o "Dir::State::extended_states=$temporary/extended_states" manual "${protected[@]}" > "$evidence/manual-marks.log"
apt_options=(
  -o "Dir::State::extended_states=$temporary/extended_states"
  -o APT::Install-Recommends=false
  -o APT::Get::AllowUnauthenticated=false
  -o Acquire::AllowInsecureRepositories=false
  -o Acquire::AllowDowngradeToInsecureRepositories=false
  -o Dpkg::Use-Pty=0
)
operation=(--purge --auto-remove remove)
if [[ ${#build_only[@]} == 0 ]]; then
  operation=(--purge autoremove)
fi
apt-get "${apt_options[@]}" --simulate "${operation[@]}" "${build_only[@]}" > "$evidence/plan.log" 2>&1
python3 - "$temporary" "$evidence" <<'PY'
from pathlib import Path
import json, re, sys
temporary, evidence = map(Path, sys.argv[1:])
plan = (evidence / 'plan.log').read_text()
protected = set((temporary / 'protected.txt').read_text().splitlines())
removed = set(re.findall(r'^(?:Remv|Purg)\s+(\S+)', plan, re.M))
normalized = {name.split(':', 1)[0] for name in removed}
installs = re.findall(r'^Inst\s+(\S+)', plan, re.M)
if normalized & protected:
    raise SystemExit('Unsafe trim plan removes protected runtime: ' + ', '.join(sorted(normalized & protected)))
if installs:
    raise SystemExit('Trim plan requires replacement installs; install/protect them first: ' + ', '.join(installs))
(evidence / 'planned-removals.txt').write_text(''.join(name + '\n' for name in sorted(removed)))
(evidence / 'plan-summary.json').write_text(json.dumps({
    'protected_runtime_check': 'PASS', 'replacement_installs': installs,
    'planned_removal_count': len(removed), 'applied': False,
}, indent=2) + '\n')
print('Trim plan verified: {} packages removable; all declared runtime protected.'.format(len(removed)))
PY
if [[ "$mode" == --plan ]]; then
  echo "No package or persistent APT-mark changes applied. Plan: $evidence/plan.log"
  exit 0
fi

# Apply exactly the checked dependency policy. No package downloads are allowed.
apt-get "${apt_options[@]}" --assume-yes --no-download "${operation[@]}" "${build_only[@]}" > "$evidence/apply.log" 2>&1
install -m0644 "$temporary/extended_states" /var/lib/apt/extended_states
python3 - "$evidence" <<'PY'
from pathlib import Path
import json, subprocess, sys
evidence = Path(sys.argv[1])
query = subprocess.run(['/usr/bin/dpkg-query', '-W', '-f=${binary:Package}\t${Version}\t${Installed-Size}\t${Status}\n'],
                       check=True, text=True, capture_output=True)
(evidence / 'packages-after.tsv').write_text(query.stdout)
installed = {line.split('\t', 1)[0].split(':', 1)[0] for line in query.stdout.splitlines()
             if line.endswith('\tinstall ok installed')}
protected = set((evidence / 'protected-packages.txt').read_text().splitlines())
missing = protected - installed
if missing:
    raise SystemExit('Runtime verification failed after trimming: ' + ', '.join(sorted(missing)))
audit = subprocess.run(['/usr/bin/dpkg', '--audit'], check=True, text=True, capture_output=True)
if audit.stdout.strip() or audit.stderr.strip():
    raise SystemExit('dpkg audit is not clean:\n' + audit.stdout + audit.stderr)
summary = json.loads((evidence / 'plan-summary.json').read_text())
summary.update(applied=True, runtime_verification='PASS', dpkg_audit='PASS')
(evidence / 'plan-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
PY
for executable in aether-control aether-power aether-system aether-installer qdbus6 xauth unsquashfs calamares startplasma-wayland sddm tlp; do
  command -v "$executable" >/dev/null || { echo "Required runtime executable missing after trim: $executable" >&2; exit 1; }
done
ldd /usr/bin/aether-control > "$evidence/native-app-libraries.log"
if grep -q 'not found' "$evidence/native-app-libraries.log"; then
  echo 'The native app has a missing runtime library after trimming.' >&2
  exit 1
fi
echo 'Image trimmed; runtime package set, executables, native libraries and dpkg audit verified.'
