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
# Exercise the exact secret import path used by the hosted signer.
gpg --batch --pinentry-mode loopback --passphrase-fd 0 --armor --export-secret-keys "$pin" > "$scratch/key.asc" <<< "$AETHER_GPG_PASSPHRASE"
gpgconf --kill all
export GNUPGHOME="$scratch/imported"
mkdir -m 700 "$GNUPGHOME"
gpg --batch --pinentry-mode loopback --passphrase-fd 0 --import "$scratch/key.asc" <<< "$AETHER_GPG_PASSPHRASE"
rm "$scratch/key.asc"
python3 -I "$project/updates/ota-stage.py" "$scratch/site" "$packages" "$version" --fingerprint "$pin" --initialize-test
python3 -I "$project/updates/ota-stage.py" "$scratch/site" "$packages" "$version" --fingerprint "$pin"
python3 -I "$project/updates/ota-stage.py" "$scratch/site" "$packages" "$version" --fingerprint "$pin" --verify-only
# APT itself must accept the signed fixture through an isolated source and list directory.
chmod 755 "$scratch"
mkdir -p "$scratch/apt/lists/partial" "$scratch/apt/cache/archives/partial"
printf 'deb [arch=amd64 signed-by=%s] file:%s preview main\n' "$scratch/site/aether-release.gpg" "$scratch/site" > "$scratch/apt/source.list"
apt_opts=(-o "Dir::Etc::sourcelist=$scratch/apt/source.list" -o Dir::Etc::sourceparts=- -o "Dir::State::lists=$scratch/apt/lists" -o "Dir::Cache=$scratch/apt/cache" -o Acquire::Languages=none -o Acquire::IndexTargets::deb::DEP-11::DefaultEnabled=false -o APT::Get::AllowUnauthenticated=false -o Acquire::AllowInsecureRepositories=false)
apt-get "${apt_opts[@]}" update --error-on=any
for name in aether-control aether-desktop aether-power aether-release aether-runtime aether-update; do
  candidate=$(apt-cache "${apt_opts[@]}" policy "$name" | awk '/Candidate:/{print $2}')
  test "$candidate" = "$version"
done
echo 'APT signed candidate verification PASS'
archive=$(find "$scratch/site/pool/preview" -name '*.deb' -print -quit)
printf 'tamper' >> "$archive"
if python3 -I "$project/updates/ota-stage.py" "$scratch/site" "$packages" "$version" --fingerprint "$pin" --verify-only; then
  echo 'Tampered package was accepted' >&2; exit 1
fi
echo 'OTA real-signing and tamper rejection PASS'
