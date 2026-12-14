#!/usr/bin/env bash
# Maintainer machine only. Keep the signing private key on this machine.
set -Eeuo pipefail
[[ $# == 4 ]] || { echo "Usage: $0 OWNER/REPO CHANNEL PACKAGE_DIR FULL_FINGERPRINT"; exit 2; }
repo=$1; channel=$2; packages=$(realpath "$3"); key=$4
[[ "$repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ && "$channel" =~ ^(stable|preview|developer)$ ]] || exit 2
command -v gh >/dev/null; gh auth status
project=$(cd "$(dirname "$0")" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
# Clone only an existing publication branch; no force pushes.
if gh api "repos/$repo/branches/gh-pages" >/dev/null 2>&1; then
  git clone --single-branch --branch gh-pages "https://github.com/$repo.git" "$scratch/site"
else
  mkdir "$scratch/site"; git -C "$scratch/site" init -b gh-pages
  git -C "$scratch/site" remote add origin "https://github.com/$repo.git"
fi
gh auth setup-git
python3 "$project/make-repository.py" "$scratch/site" "$channel" "$packages" "$key"
gpg --batch --export "$key" > "$scratch/public.gpg"
[[ -s "$scratch/public.gpg" ]] || { echo "Missing public key"; exit 1; }
if [[ -f "$scratch/site/aether-release.gpg" ]]; then
  cmp "$scratch/public.gpg" "$scratch/site/aether-release.gpg" || { echo "Public key changed: explicit rotation required."; exit 1; }
else
  cp "$scratch/public.gpg" "$scratch/site/aether-release.gpg"
fi
# First publication must initialize every channel (empty signed indexes are not provided).
git -C "$scratch/site" add .
if ! git -C "$scratch/site" diff --cached --quiet; then
  git -C "$scratch/site" commit -m "Publish Aether $channel signed repository"
  git -C "$scratch/site" push -u origin gh-pages
fi
# Pages may need to be enabled by the repository administrator.
if ! gh api "repos/$repo/pages" >/dev/null 2>&1; then
  if ! printf '%s' '{"source":{"branch":"gh-pages","path":"/"}}' | gh api -X POST "repos/$repo/pages" --input -; then
    gh api "repos/$repo/pages" >/dev/null || { echo "Pages configuration unavailable"; exit 1; }
  fi
fi
echo "Pages URL (check deployment before enrollment):"
gh api "repos/$repo/pages" --jq .html_url
