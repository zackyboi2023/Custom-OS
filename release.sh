#!/usr/bin/env bash
# Sends an update to every device:
#   bash release.sh 0.4.0 "New wallpaper and a music app"
# Only to devices with "Get updates early" turned on, to test it first:
#   bash release.sh 0.4.0 "New wallpaper and a music app" --early
# Then, once it works, to everyone else:
#   bash release.sh everyone
set -euo pipefail
cd "$(dirname "$0")"
OSR=updates/files/usr/lib/os-release

new="${1:-}"; note="${2:-}"; early="${3:-}"
old="$(sed -n 's/^VERSION_ID="\(.*\)"$/\1/p' $OSR)"
STABLE=updates/stable-version
everyone="$(cat $STABLE 2>/dev/null || echo "$old")"

if [ "$new" = everyone ]; then
    [ "$everyone" != "$old" ] || { echo "Everyone already gets $old."; exit 0; }
    [ -z "$(git status --porcelain)" ] || { echo "Send or undo your other changes first:"; git status --short; exit 1; }
    read -rp "Give $old (now on early devices only) to everyone? [y/N] " ok
    [[ "$ok" =~ ^[Yy] ]] || { echo "Cancelled. Nothing was changed."; exit 1; }
    echo "$old" > $STABLE
    git add $STABLE
    git commit -q -m "$old for everyone"
    git push
    echo "Sent. Every device gets $old within about a day."
    exit 0
fi
if [ -n "$early" ] && [ "$early" != --early ]; then
    echo "The third word can only be --early"; exit 1
fi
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

if [ -n "$early" ]; then
    echo "These changes will go to early devices only, as version $new (everyone else stays on $everyone):"
else
    echo "These changes will go to every device as version $new:"
fi
git status --short
read -rp "Send it? [y/N] " ok
[[ "$ok" =~ ^[Yy] ]] || { echo "Cancelled. Nothing was changed."; exit 1; }

if [ -n "$early" ]; then
    echo "$everyone" > $STABLE      # everyone else stays where they are
else
    echo "$new" > $STABLE
fi
sed -i "s/^\(VERSION\|VERSION_ID\)=.*/\1=\"$new\"/; s/^\(PRETTY_NAME=.*\) [0-9.]*\"$/\1 $new\"/" $OSR
printf '%s\n' "$note" > updates/whats-new.txt
git add -A
git commit -q -m "$new${early:+ (early)}: $note"
git push
echo "Sent. GitHub tests and publishes it in a few minutes (see the Actions tab);"
echo "devices pick it up within about a day."
