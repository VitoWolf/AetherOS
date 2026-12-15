#!/usr/bin/env bash
# The real repository and its signing key are never touched here.
set -Eeuo pipefail
packages=$(realpath "$1")
project=$(cd "$(dirname "$0")/.." && pwd)
version=$(cat "$project/VERSION")
version="${version/-rc./~rc}"
scratch=$(mktemp -d)
export GNUPGHOME="$scratch/gnupg"
mkdir -m 700 "$GNUPGHOME"
trap 'gpgconf --kill all || true; rm -rf "$scratch"' EXIT
export AETHER_GPG_PASSPHRASE=disposable-ci-test-only
gpg --batch --pinentry-mode loopback --passphrase-fd 0 --quick-generate-key 'Disposable Aether CI fixture' ed25519 sign 1d <<< "$AETHER_GPG_PASSPHRASE"
pin=$(gpg --batch --with-colons --list-keys | awk -F: '$1=="fpr"{print $10;exit}')
mkdir "$scratch/site"
gpg --batch --export "$pin" > "$scratch/site/aether-release.gpg"
python3 -I "$project/updates/ota-stage.py" "$scratch/site" "$packages" "$version" --fingerprint "$pin" --initialize-test
python3 -I "$project/updates/ota-stage.py" "$scratch/site" "$packages" "$version" --fingerprint "$pin"
python3 -I "$project/updates/ota-stage.py" "$scratch/site" "$packages" "$version" --fingerprint "$pin" --verify-only
archive=$(find "$scratch/site/pool/preview" -name '*.deb' -print -quit)
printf 'tamper' >> "$archive"
if python3 -I "$project/updates/ota-stage.py" "$scratch/site" "$packages" "$version" --fingerprint "$pin" --verify-only; then
  echo 'Tampered package was accepted' >&2; exit 1
fi
echo 'OTA real-signing and tamper rejection PASS'
