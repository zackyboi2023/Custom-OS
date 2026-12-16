#!/usr/bin/env bash
# Builds the ISO. Run on Debian 13 (a VM is fine):  sudo bash build.sh
set -euo pipefail
cd "$(dirname "$0")"

die() { echo "ERROR: $*" >&2; exit 1; }

# --- Is this machine able to build? ---
[ "$(id -u)" -eq 0 ] || die "Needs root. Run: sudo bash build.sh"
command -v lb >/dev/null || die "live-build not found. Run: sudo apt install live-build curl xz-utils"

# Ubuntu ships a 2012-era live-build (3.0) that cannot build this.
case "$(dpkg-query -W -f='${Version}' live-build 2>/dev/null || true)" in
    3.*) die "This is Ubuntu's old live-build. Build on Debian 13 instead." ;;
esac

# Windows/VirtualBox shared folders can't hold Linux device files or permissions.
case "$(stat -f -c %T .)" in
    v9fs|9p|ntfs*|fuseblk|msdos|vfat|exfat|vboxsf|smb*|cifs|UNKNOWN*)
        die "This folder is on a Windows or shared drive. Copy it somewhere like ~/Custom-OS and build there." ;;
esac

# --- Repair permissions lost by Windows and zip files ---
# live-build silently ignores auto/config unless it is executable, and copies
# the permissions of config/includes.chroot straight into the finished system.
chmod 755 auto/config
find config/hooks -name '*.hook.*' ! -type l -exec chmod 755 {} +
find config/includes.chroot -type d -exec chmod 755 {} +
find config/includes.chroot -type f -exec chmod 644 {} +

# --- Catch package typos now, not 20 minutes into the build ---
if [ "${SKIP_CHECK:-0}" != 1 ]; then
    bash check-packages.sh || die "Fix the package lists first (or set SKIP_CHECK=1 to try anyway)."
fi

# --- Pack your customisations into the package that also delivers updates ---
if [ -f updates/signing-key.asc ]; then
    url="$(sed -n 's/^URIs: *//p' updates/mydistro.sources)"
    curl -fsSL -o /dev/null "$url/dists/stable/InRelease" ||
        die "No updates are published at $url yet. Send a first one (bash release.sh), wait for GitHub's Actions tab to go green, then build."
fi
bash updates/build-deb.sh
mkdir -p config/packages.chroot
rm -f config/packages.chroot/mydistro-desktop_*.deb
cp dist/mydistro-desktop_*.deb config/packages.chroot/

# If this version has been released, use the exact file devices download. Two
# files with the same version but different contents make apt stop the build.
if [ -f updates/signing-key.asc ]; then
    deb="$(basename dist/mydistro-desktop_*.deb)"
    if curl -fsSL -o dist/released.deb "$url/pool/$deb"; then
        mv dist/released.deb "config/packages.chroot/$deb"
        echo "==> Using the released $deb"
        echo "    (Changes in updates/ since then need a new release to be included.)"
    else
        echo "==> $deb hasn't been released yet, so using the one built here"
    fi
fi

# --- Build ---
# Without this, live-build skips every stage it finished last time and your
# changes never reach the ISO. Downloaded packages stay in cache/.
echo "==> Clearing the previous build"
lb clean

echo "==> Configuring (auto/config)"
lb config
# live-build deletes the icon index to save space, which costs every running
# app tens of MB of memory. Skip that step.
rm -f config/hooks/normal/*remove-gnome-icon-cache*

echo "==> Building the ISO (20-40 minutes the first time)"
lb build 2>&1 | tee build.log || die "Build failed. The reason is near the end of build.log."

shopt -s nullglob
isos=(*.hybrid.iso)
[ ${#isos[@]} -gt 0 ] || die "No ISO was produced. The reason is near the end of build.log."

[ -e chroot/usr/share/icons/Papirus/icon-theme.cache ] ||
    echo "WARNING: the icon index is missing, so apps will use more memory on new installs."

echo "==> Done: ${isos[0]} ($(du -h "${isos[0]}" | cut -f1))"
echo "    Try it with: bash test-vm.sh"
