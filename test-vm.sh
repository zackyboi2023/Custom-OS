#!/usr/bin/env bash
# Runs the ISO in QEMU.   sudo apt install qemu-system-x86 qemu-system-gui ovmf
#
#   bash test-vm.sh              try the live session
#   bash test-vm.sh --install    same, plus an empty 25 GB disk to install onto
#   bash test-vm.sh --installed  boot what you installed
#   add --uefi to any of these to test modern (UEFI) boot
set -euo pipefail
cd "$(dirname "$0")"

MODE=live
UEFI=0
for arg in "$@"; do
    case "$arg" in
        --install)   MODE=install ;;
        --installed) MODE=installed ;;
        --uefi)      UEFI=1 ;;
        *) sed -n '2,7s/^# \{0,1\}//p' "$0"; exit 1 ;;
    esac
done

command -v qemu-system-x86_64 >/dev/null || {
    echo "QEMU not found. Run: sudo apt install qemu-system-x86 qemu-system-gui ovmf"; exit 1; }

DISK=.build-vm/disk.qcow2
args=(
    -m "${RAM:-4G}" -smp 2
    -vga virtio -display "${QEMU_DISPLAY:-gtk}"
    -device intel-hda -device hda-duplex          # sound
    -nic user,model=virtio-net-pci                # wired internet
    -device qemu-xhci -device usb-tablet          # mouse isn't trapped in the window
)

# Without KVM the VM still works, just slowly. (The old script refused to start.)
if [ -w /dev/kvm ]; then
    args+=(-enable-kvm -cpu host)
else
    echo "==> KVM not available: this will be slow. On real hardware, enable"
    echo "    virtualisation in the BIOS and run: sudo usermod -aG kvm \$USER"
fi

if [ "$MODE" != installed ]; then
    ISO="$(find . -maxdepth 1 -name '*.hybrid.iso' | sort | tail -n1)"
    [ -n "$ISO" ] || { echo "No ISO found. Run: sudo bash build.sh"; exit 1; }
    echo "==> Booting $ISO"
    args+=(-cdrom "$ISO" -boot d)
fi

if [ "$MODE" != live ]; then
    mkdir -p .build-vm
    if [ ! -f "$DISK" ]; then
        [ "$MODE" = install ] || { echo "Nothing installed yet. Run: bash test-vm.sh --install"; exit 1; }
        qemu-img create -q -f qcow2 "$DISK" 25G
    fi
    args+=(-drive "file=$DISK,if=virtio")
fi

if [ "$UEFI" -eq 1 ]; then
    [ -f /usr/share/OVMF/OVMF_CODE_4M.fd ] || { echo "Run: sudo apt install ovmf"; exit 1; }
    mkdir -p .build-vm
    # The firmware remembers what it booted last, so booting the ISO needs a clean
    # copy. Trying the live session must not disturb an installed system's copy.
    vars=.build-vm/efivars.fd
    [ "$MODE" != live ] || vars=.build-vm/efivars-live.fd
    if [ "$MODE" != installed ] || [ ! -f "$vars" ]; then
        cp /usr/share/OVMF/OVMF_VARS_4M.fd "$vars"
    fi
    args+=(-drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
           -drive if=pflash,format=raw,file="$vars")
fi

exec qemu-system-x86_64 "${args[@]}"
