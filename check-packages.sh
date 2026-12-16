#!/usr/bin/env bash
# Checks that every package in config/package-lists, and every app that updates
# add (updates/control), exists in Debian.
# Runs on any Linux with curl and xz; does not need root.
set -euo pipefail
cd "$(dirname "$0")"

SUITE="${SUITE:-trixie}"
MIRROR="${MIRROR:-http://deb.debian.org/debian}"
AREAS="${AREAS:-main contrib non-free non-free-firmware}"

for tool in curl xz; do
    command -v "$tool" >/dev/null || { echo "Missing '$tool'. Run: sudo apt install curl xz-utils"; exit 1; }
done

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

echo "==> Checking package names against Debian $SUITE"
for area in $AREAS; do
    if ! curl -fsSL "$MIRROR/dists/$SUITE/$area/binary-amd64/Packages.xz" -o "$tmp/p.xz"; then
        echo "Could not download the $SUITE package index from $MIRROR ($area). Are you online?"
        exit 1
    fi
    xz -dc "$tmp/p.xz" | sed -n 's/^Package: //p' >> "$tmp/available"
done
sort -u -o "$tmp/available" "$tmp/available"

# Package names in a list file, one per line
names() {
    if [ "$1" = updates/control ]; then
        awk '/^[^ ]/ {on = /^Depends:/} on' "$1" | sed 's/^Depends://' | tr ',' '\n' | awk 'NF {print $1}'
    else
        sed -e 's/#.*//' -e '/^!/d' "$1" | tr -s '[:space:]' '\n' | sed '/^$/d'
    fi
}

bad=0
# live-build would read a note after a package name as more package names
if grep -nE '^[^#!].*#' config/package-lists/*.list.chroot; then
    echo "  ^ Put notes on a line of their own, starting with #"
    bad=1
fi
for list in config/package-lists/*.list.chroot updates/control; do
    while read -r pkg; do
        [ "$pkg" = mydistro-desktop ] && continue    # built here, not by Debian
        if ! grep -qxF -- "$pkg" "$tmp/available"; then
            echo "  NOT IN DEBIAN: $pkg   ($list)"
            bad=1
        fi
    done < <(names "$list")
done

if [ "$bad" -eq 0 ]; then echo "    All package names are valid."; fi
exit "$bad"
