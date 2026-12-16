#!/usr/bin/env bash
# Run ONCE. Makes the key that proves updates really come from you.
set -euo pipefail
cd "$(dirname "$0")"

PRIVATE="$HOME/mydistro-signing-key.PRIVATE.asc"
if [ -f signing-key.asc ]; then
    echo "Already set up. Making a new key would cut off every device you have installed."
    exit 1
fi
[ ! -f "$PRIVATE" ] || { echo "$PRIVATE already exists; move it first."; exit 1; }
command -v gpg >/dev/null || { echo "Run: sudo apt install gnupg"; exit 1; }

GNUPGHOME="$(mktemp -d)"; export GNUPGHOME
trap 'gpgconf --kill all 2>/dev/null || true; rm -rf "$GNUPGHOME"' EXIT
gpg --batch --quiet --passphrase '' --quick-generate-key "MyDistro updates" ed25519 sign never
gpg --armor --export > signing-key.asc
(umask 077; gpg --batch --pinentry-mode loopback --passphrase '' --armor --export-secret-keys > "$PRIVATE")

cat <<EOF

Done. Two files were made:

  updates/signing-key.asc   public; goes in the project
  $PRIVATE
                            PRIVATE; never put this in the project

Now, on your repo's GitHub page:

  1. Settings > Secrets and variables > Actions > New repository secret
       Name:   APT_SIGNING_KEY
       Secret: everything inside the PRIVATE file
  2. Settings > Pages > Source: choose "GitHub Actions"

Then keep a backup of the PRIVATE file somewhere safe and offline. If you lose
it you can't update installed devices. If someone else gets it along with your
GitHub account, they can install anything on them.
EOF
