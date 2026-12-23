#!/usr/bin/env bash
# Packs updates/files into dist/mydistro-desktop_<version>_all.deb.
set -euo pipefail
cd "$(dirname "$0")"

VERSION="$(sed -n 's/^VERSION_ID="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' files/usr/lib/os-release)"
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
root="$work/pkg"

mkdir -p "$root/DEBIAN" ../dist
cp -r files/. "$root/"
cp whats-new.txt "$root/usr/share/mydistro/"

if [ -f signing-key.asc ]; then
    mkdir -p "$root/usr/share/keyrings" "$root/etc/apt/sources.list.d"
    cp signing-key.asc "$root/usr/share/keyrings/mydistro.asc"
    cp mydistro.sources "$root/etc/apt/sources.list.d/"
else
    echo "NOTE: no signing key yet, so this build won't receive updates. See updates/setup.sh"
fi

# Permissions are set here because Windows and zip files lose them.
find "$root" -type d -exec chmod 755 {} +
find "$root" -type f -exec chmod 644 {} +
chmod 755 "$root/usr/share/mydistro/whats-new" "$root"/usr/bin/* "$root"/usr/libexec/mydistro/*
for s in preinst postinst postrm; do install -m 755 "$s" "$root/DEBIAN/$s"; done
# The notes go into the package index too, so people can read them before installing.
NOTES="$(tr '\n' ' ' < whats-new.txt)"
while IFS= read -r line; do
    [[ "$line" == \#* ]] && continue          # notes in control, for people only
    line="${line//@VERSION@/$VERSION}"
    printf '%s\n' "${line//@NOTES@/"$NOTES"}"
done < control > "$root/DEBIAN/control"
(cd "$root" && find etc -type f -printf '/%p\n') > "$root/DEBIAN/conffiles"

rm -f ../dist/mydistro-desktop_*.deb
dpkg-deb --root-owner-group -Zxz --build "$root" "../dist/mydistro-desktop_${VERSION}_all.deb"
