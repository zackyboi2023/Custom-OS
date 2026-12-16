#!/usr/bin/env bash
# Sends an update to every device:
#   bash release.sh 0.4.0 "New wallpaper and a music app"
set -euo pipefail
cd "$(dirname "$0")"
OSR=updates/files/usr/lib/os-release

new="${1:-}"; note="${2:-}"
old="$(sed -n 's/^VERSION_ID="\(.*\)"$/\1/p' $OSR)"
if [ -z "$note" ] || ! [[ "$new" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "Usage: bash release.sh <version> \"What changed\"     (current version: $old)"
    exit 1
fi
if [ "$new" = "$old" ] || [ "$(printf '%s\n' "$old" "$new" | sort -V | tail -n1)" != "$new" ]; then
    echo "The new version must be higher than $old; devices ignore anything else."
    exit 1
fi
[ -f updates/signing-key.asc ] || { echo "Run this once first: bash updates/setup.sh"; exit 1; }
[ "$(git branch --show-current)" = main ] || { echo "Switch to the main branch first."; exit 1; }

# A JPG renamed to .png looks fine in Windows, but the boot screen can't read it
while IFS= read -r picture; do
    if [ "$(head -c 4 "$picture" | tail -c 3)" != PNG ]; then
        echo "$picture isn't a real PNG. Open it in Paint and use File > Save as > PNG picture."
        exit 1
    fi
done < <(find updates/files -name '*.png')

echo "These changes will go to every device as version $new:"
git status --short
read -rp "Send it? [y/N] " ok
[[ "$ok" =~ ^[Yy] ]] || { echo "Cancelled. Nothing was changed."; exit 1; }

sed -i "s/^\(VERSION\|VERSION_ID\)=.*/\1=\"$new\"/; s/^\(PRETTY_NAME=.*\) [0-9.]*\"$/\1 $new\"/" $OSR
printf '%s\n' "$note" > updates/whats-new.txt
git add -A
git commit -q -m "$new: $note"
git push
echo "Sent. GitHub tests and publishes it in a few minutes (see the Actions tab);"
echo "devices pick it up within about a day."
