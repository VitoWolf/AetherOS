#!/usr/bin/env bash
# A small, authenticated repository used only during offline installation.
set -Eeuo pipefail
[[ $# = 4 ]] || { echo 'Usage: make-media-repo.sh DEBS ROOTFS ISO_STAGE PRIVATE_KEY_DIR' >&2; exit 2; }
packages=$(realpath "$1")
rootfs=$(realpath "$2")
stage=$(realpath -m "$3")
keydir=$(realpath -m "$4")
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "$stage/pool/main/aether" "$stage/dists/trixie/main/binary-amd64" "$keydir"
chmod 700 "$keydir"
for tool in sq gpg dpkg-scanpackages python3; do command -v "$tool" >/dev/null; done
if [[ ! -s "$keydir/media-signing-key.pgp" ]]; then
  sq --cert-store=none --key-store=none key generate --shared-key \
    --name 'Aether OS Installation Media' --cipher-suite rsa3k --profile rfc4880 \
    --cannot-authenticate --cannot-encrypt --without-password --expiration never \
    --output "$keydir/media-signing-key.pgp" --rev-cert "$keydir/media-signing-key.rev"
fi
sq --cert-store=none --key-store=none keyring filter --experimental --to-cert \
  --output "$keydir/media-public.asc" "$keydir/media-signing-key.pgp"
gpg --batch --yes --dearmor --output "$keydir/aether-media-keyring.gpg" "$keydir/media-public.asc"
install -Dm644 "$keydir/aether-media-keyring.gpg" "$rootfs/usr/share/keyrings/aether-media-keyring.gpg"

while IFS= read -r name; do
  [[ -n "$name" ]] || continue
  found=false
  for deb in "$packages/${name}_"*.deb; do
    [[ -f "$deb" ]] || continue
    cp "$deb" "$stage/pool/main/aether/"
    found=true
  done
  "$found" || { echo "Missing offline installer package: $name" >&2; exit 1; }
done < "$project/build-tools/packages-media.txt"
(cd "$stage"; dpkg-scanpackages --multiversion pool /dev/null) > "$stage/dists/trixie/main/binary-amd64/Packages"
python3 - "$stage" <<'PY'
from pathlib import Path
import email.utils, gzip, hashlib, sys
base = Path(sys.argv[1]) / 'dists/trixie'
index = base / 'main/binary-amd64/Packages'
index.with_suffix('.gz').write_bytes(gzip.compress(index.read_bytes(), mtime=0))
lines = ['Origin: Aether OS', 'Label: Aether OS installation media',
         'Suite: trixie', 'Codename: trixie',
         'Date: ' + email.utils.formatdate(usegmt=True),
         'Architectures: amd64', 'Components: main',
         'Description: Authenticated offline bootloader packages', 'SHA256:']
for path in sorted((base/'main').rglob('*')):
    if path.is_file():
        data = path.read_bytes()
        lines.append(f' {hashlib.sha256(data).hexdigest()} {len(data)} {path.relative_to(base)}')
(base/'Release').write_text('\n'.join(lines)+'\n')
PY
sq --cert-store=none --key-store=none sign --signer-file "$keydir/media-signing-key.pgp" \
  --cleartext --output "$stage/dists/trixie/InRelease" "$stage/dists/trixie/Release"
sq --cert-store=none --key-store=none sign --signer-file "$keydir/media-signing-key.pgp" \
  --signature-file "$stage/dists/trixie/Release.gpg" --binary "$stage/dists/trixie/Release"
sq --cert-store=none --key-store=none verify --signer-file "$keydir/media-public.asc" \
  --signature-file "$stage/dists/trixie/Release.gpg" "$stage/dists/trixie/Release" >/dev/null
echo 'Offline installer repository signed and verified. Only the public key is copied into the image.'

