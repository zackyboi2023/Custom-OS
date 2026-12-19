#!/usr/bin/env bash
# Turns the .debs in dist/ into a signed update site in dist/site. GitHub runs this.
#   bash updates/build-repo.sh <version for everyone> <version for early devices>
# "stable" is what every device gets; "beta" is for devices with
# Control Panel > Updates > Get updates early turned on.
set -euo pipefail
cd "$(dirname "$0")/../dist"
stable="$1"; beta="$2"

rm -rf site
mkdir -p site/pool
for version in "$stable" "$beta"; do
    cp "mydistro-desktop_${version}_all.deb" site/pool/
done
cp ../updates/signing-key.asc site/
gpg --batch --yes --dearmor -o key.gpg ../updates/signing-key.asc
cd site
apt-ftparchive packages pool > ../all-packages

for suite in stable beta; do
    version="$stable"; [ "$suite" = beta ] && version="$beta"
    dir="dists/$suite/main/binary-amd64"
    mkdir -p "$dir"
    # Only that version's entry
    awk -v RS= -v ORS='\n\n' -v v="$version" '$0 ~ "\nVersion: " v "\n"' ../all-packages > "$dir/Packages"
    grep -q "^Version: $version\$" "$dir/Packages" || { echo "No package for $suite ($version)"; exit 1; }
    gzip -9kn "$dir/Packages"
    apt-ftparchive \
        -o APT::FTPArchive::Release::Origin=MyDistro \
        -o APT::FTPArchive::Release::Label=MyDistro \
        -o APT::FTPArchive::Release::Suite="$suite" \
        -o APT::FTPArchive::Release::Codename="$suite" \
        -o APT::FTPArchive::Release::Architectures=amd64 \
        -o APT::FTPArchive::Release::Components=main \
        release "dists/$suite" > ../Release
    mv ../Release "dists/$suite/Release"
    # Devices refuse anything that isn't signed with your key.
    gpg --batch --yes --clearsign -o "dists/$suite/InRelease" "dists/$suite/Release"
    gpgv --keyring "$PWD/../key.gpg" "dists/$suite/InRelease" >/dev/null 2>&1 \
        || { echo "The APT_SIGNING_KEY secret doesn't match updates/signing-key.asc"; exit 1; }
done
echo "Update site ready in dist/site: everyone gets $stable, early devices get $beta"
