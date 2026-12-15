#!/usr/bin/env bash
# One-time maintainer opt-in. Never run on an Aether client or with sudo.
set +x
set -Eeuo pipefail
umask 077
repo=VitoWolf/AetherOS
pin=1206944B41278832B3DF6568BA712D1AD1ABBC23
sha_rc3=de1a81dd2b3de4cca2fef090d3d7b48e4fc51a893cbbe24cc0ff8cdcc8724fb7
project=$(cd "$(dirname "$0")/.." && pwd)
cd "$project"
fail() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
[[ $(id -u) != 0 ]] || fail 'Run as your regular WSL user.'
[[ $# == 1 && -f "$1" ]] || fail 'Usage: bash updates/enable-ota.sh /absolute/path/Aether-OS-RC3-Aggiornamento.zip'
bundle=$(realpath "$1")
[[ "$(sha256sum "$bundle" | cut -d' ' -f1)" == "$sha_rc3" ]] || fail 'Original RC3 ZIP checksum differs.'
for tool in gh git gpg gpgv python3 dpkg-scanpackages unzip; do
  command -v "$tool" >/dev/null || fail "Missing tool: $tool"
done
[[ "$(gh api user --jq .login)" == VitoWolf ]] || fail 'Sign in as the repository owner.'
[[ "$(git remote get-url origin)" =~ ^https://github\.com/VitoWolf/AetherOS(\.git)?$ ]] || fail 'Unexpected origin.'
git diff --quiet && git diff --cached --quiet || fail 'Working tree has changes.'
git fetch origin development/ota-automation
head=$(git rev-parse HEAD)
[[ "$head" == "$(git rev-parse origin/development/ota-automation)" ]] || fail 'Use the current reviewed automation branch.'
[[ "$(cat VERSION)" == "1.0.0-rc.3" ]] || fail 'This bootstrap is specifically for the original RC3.'
ci=$(gh api "repos/$repo/actions/runs?head_sha=$head&event=push" --jq '[.workflow_runs[] | select(.name=="Aether automated Preview release" and .conclusion=="success")] | length')
[[ "$ci" -ge 1 ]] || fail 'The exact automation commit must pass its CI signing test before activation.'
gpg --batch --list-secret-keys "$pin" >/dev/null || fail 'Original Aether release key is not available in this WSL.'
# A release branch may already exist after a partial setup. Never overwrite it.
if git ls-remote --exit-code origin refs/heads/release/preview >/dev/null 2>&1; then
  fail 'release/preview already exists. Inspect its workflow; do not overwrite or reset it.'
fi
printf '%s\n' \
  'This opt-in gives GitHub Actions access to the existing Aether signing private key' \
  'and its passphrase, stored as encrypted environment secrets. A compromised authorized' \
  'release workflow or runner could use the key. It is not uploaded to Git, Pages, or chat.' \
  'The Preview signing environment is restricted to release/preview; no Stable release is made.'
read -r -p 'Type ATTIVA-OTA to authorize this specific cloud signing setup: ' answer
[[ "$answer" == ATTIVA-OTA ]] || fail 'No cloud signing authorization.'
scratch=$(mktemp -d)
cleanup() {
  unset pass AETHER_GPG_PASSPHRASE
  GNUPGHOME="$scratch/check-key" gpgconf --kill all >/dev/null 2>&1 || true
  rm -rf "$scratch"
}
trap cleanup EXIT
export GPG_TTY=$(tty)
read -r -s -p 'Existing Aether GPG key passphrase (not displayed): ' pass
printf '\n'
[[ -n "$pass" ]] || fail 'A passphrase-protected key is required.'
# Verify that the exact exported private key can sign from a fresh isolated keyring.
gpg --batch --yes --pinentry-mode loopback --passphrase-fd 0 --armor \
  --export-secret-keys "$pin" > "$scratch/key.asc" <<< "$pass"
[[ -s "$scratch/key.asc" ]] || fail 'Private key export failed.'
mkdir -m 700 "$scratch/check-key"
GNUPGHOME="$scratch/check-key" gpg --batch --pinentry-mode loopback --passphrase-fd 0 \
  --import "$scratch/key.asc" <<< "$pass"
printf 'Aether OTA setup key check\n' > "$scratch/probe"
GNUPGHOME="$scratch/check-key" gpg --batch --pinentry-mode loopback --passphrase-fd 0 \
  --local-user "$pin" --detach-sign "$scratch/probe" <<< "$pass"
GNUPGHOME="$scratch/check-key" gpg --batch --verify "$scratch/probe.sig" "$scratch/probe"
# Seed exactly the same six package archives that users already installed.
unzip -q "$bundle" -d "$scratch/bundle"
packages="$scratch/bundle/Aether-OS-RC3-Aggiornamento/packages"
[[ -f "$packages/SHA256SUMS" ]] || fail 'Unexpected RC3 bundle layout.'
gh auth setup-git
git clone --single-branch --branch gh-pages "https://github.com/$repo.git" "$scratch/site"
AETHER_GPG_PASSPHRASE="$pass" python3 -I updates/ota-stage.py "$scratch/site" "$packages" '1.0.0~rc3'
# Before pushing, require the already published RC3 bytes, if any, to match the delivered bundle.
for package in "$packages/"*.deb; do
  cmp "$package" "$scratch/site/pool/preview/$(basename "$package")" || fail 'Published RC3 differs from the original bundle.'
done
git -C "$scratch/site" config user.name "VitoWolf"
git -C "$scratch/site" config user.email "358259721+VitoWolf@users.noreply.github.com"
git -C "$scratch/site" add -- pool/preview dists/preview .nojekyll
if ! git -C "$scratch/site" diff --cached --quiet; then
  git -C "$scratch/site" commit -m 'Seed original RC3 release before OTA automation'
  git -C "$scratch/site" push origin HEAD:gh-pages
fi
# Set a restricted environment; do not remove other user-created rules.
for environment in aether-preview-signing github-pages; do
  endpoint="repos/$repo/environments/$environment"
  printf '%s' '{"deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}}' |
    gh api -X PUT "$endpoint" --input - >/dev/null
  rules=$(gh api --paginate "$endpoint/deployment-branch-policies" --jq '.branch_policies[] | [.name, (.type // "branch")] | @tsv')
  if ! grep -Fxq $'release/preview\tbranch' <<< "$rules"; then
    gh api -X POST "$endpoint/deployment-branch-policies" -f name=release/preview -f type=branch >/dev/null
  fi
  if [[ "$environment" == aether-preview-signing ]]; then
    rules=$(gh api --paginate "$endpoint/deployment-branch-policies" --jq '.branch_policies[] | [.name, (.type // "branch")] | @tsv')
    [[ "$rules" == $'release/preview\tbranch' ]] || fail 'Signing environment has unexpected branch or tag permissions; no secrets uploaded.'
  fi
done
# Values are provided through stdin, not command line arguments.
gh secret set AETHER_GPG_PRIVATE_KEY --repo "$repo" --env aether-preview-signing < "$scratch/key.asc"
printf '%s' "$pass" | gh secret set AETHER_GPG_PASSPHRASE --repo "$repo" --env aether-preview-signing
unset pass
# The previous gh-pages publication remains intact; Actions deploys the complete signed archive.
printf '%s' '{"build_type":"workflow"}' | gh api -X PUT "repos/$repo/pages" --input -
[[ "$(gh api "repos/$repo/pages" --jq .build_type)" == workflow ]] || fail 'Pages source was not switched.'
git push origin HEAD:refs/heads/release/preview
printf '%s\n' \
  'Activation submitted. It is not yet a successful production deploy.' \
  'Inspect: https://github.com/VitoWolf/AetherOS/actions' \
  'After a successful deployment, refresh Aether Control on the VM. Never send the key or password to chat.'
