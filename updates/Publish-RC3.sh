#!/usr/bin/env bash
# Run on the maintainer's already enrolled WSL; never uploads a private key.
set -Eeuo pipefail
bundle=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
fingerprint=1206944B41278832B3DF6568BA712D1AD1ABBC23
python3 -I "$bundle/install-upgrade.py" --check
gpg --batch --list-secret-keys "$fingerprint" >/dev/null
exec bash "$bundle/publication/publish.sh" VitoWolf/AetherOS preview "$bundle/packages" "$fingerprint"
