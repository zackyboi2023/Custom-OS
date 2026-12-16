#!/usr/bin/env bash
# Turns dist/*.deb into a signed update site in dist/site. GitHub runs this.
set -euo pipefail
cd "$(dirname "$0")/../dist"

rm -rf site
mkdir -p site/pool site/dists/stable/main/binary-amd64
cp mydistro-desktop_*.deb site/pool/
cp ../updates/signing-key.asc site/
cd site

apt-ftparchive packages pool > dists/stable/main/binary-amd64/Packages
gzip -9kn dists/stable/main/binary-amd64/Packages
apt-ftparchive \
    -o APT::FTPArchive::Release::Origin=MyDistro \
    -o APT::FTPArchive::Release::Label=MyDistro \
    -o APT::FTPArchive::Release::Suite=stable \
    -o APT::FTPArchive::Release::Codename=stable \
    -o APT::FTPArchive::Release::Architectures=amd64 \
    -o APT::FTPArchive::Release::Components=main \
    release dists/stable > ../Release
mv ../Release dists/stable/Release

# Devices refuse anything that isn't signed with your key.
gpg --batch --yes --clearsign -o dists/stable/InRelease dists/stable/Release
gpg --batch --yes --dearmor -o ../key.gpg signing-key.asc
gpgv --keyring "$PWD/../key.gpg" dists/stable/InRelease >/dev/null 2>&1 \
    || { echo "The APT_SIGNING_KEY secret doesn't match updates/signing-key.asc"; exit 1; }
echo "Update site ready in dist/site"
