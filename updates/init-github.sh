#!/usr/bin/env bash
# One-time publication, on a maintainer machine with gh authenticated.
set -Eeuo pipefail
[[ $# == 1 && "$1" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || { echo "Usage: $0 OWNER/REPO"; exit 2; }
repo=$1
cd "$(dirname "$0")/.."
gh auth status
if gh repo view "$repo" >/dev/null 2>&1; then echo "Repository exists: refusing to overwrite. Use a normal reviewed push."; exit 1; fi
[[ ! -e .git ]] || { echo "Existing git repository: refusing to reinitialize."; exit 1; }
git init -b main
git add .
git commit -m "Import Aether RC1 source and RC2 update infrastructure"
gh repo create "$repo" --public --source=. --remote=origin --push
