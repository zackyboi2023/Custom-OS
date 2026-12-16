# MyDistro

A desktop Linux you can run from a USB stick or install, built on Debian 13
("trixie") with the Xfce desktop.

![The MyDistro desktop](docs/desktop.png)

This repo is a set of instructions for Debian's
[`live-build`](https://wiki.debian.org/DebianLive) tool, which turns them into a
bootable `.iso`.

## Build it

You need Debian 13; a virtual machine is fine. Ubuntu won't work, as its
`live-build` is too old. Allow about 30 GB of free disk space.

```bash
sudo apt install live-build curl xz-utils
sudo bash build.sh
```

The first build takes 20-40 minutes and leaves `live-image-amd64.hybrid.iso` in
this folder. Run the same command again after any change.

On Windows, keep the project inside the virtual machine's own disk (for example
`~/Custom-OS`), not in a shared folder. `build.sh` stops if it spots one.

## Try it

```bash
sudo apt install qemu-system-x86 qemu-system-gui ovmf
bash test-vm.sh               # live session
bash test-vm.sh --install     # with an empty disk, to test installing
bash test-vm.sh --installed   # start what you installed
```

Add `--uefi` to test the way modern PCs start. The ISO also works in VirtualBox,
or on a USB stick written with [balenaEtcher](https://etcher.balena.io).

The live session logs in by itself. If it locks, the password is `live`.

## Control Panel

![The Updates page of the Control Panel](docs/control-panel.png)

Open it from the menu or with **Super + I**. Updates, Wi-Fi, Accounts, Date and
time, and About are built in. The other pages open the matching Xfce tool. Start typing to
find any setting.

People sitting at the computer can install updates without a password, because only
signed updates are accepted and they install daily anyway. Turning automatic
updates off does ask for a password.

## Keyboard shortcuts

| Keys | Does |
|---|---|
| Super (Windows key) | Open the menu, then type to search |
| Super + E / T / I | Files / Terminal / Control Panel |
| Super + Left or Right | Snap the window to half the screen |
| Super + Up or Down | Maximise / minimise |
| Super + D | Show the desktop |
| Super + L | Lock |
| Super + Shift + S | Screenshot of an area |
| Print Screen | Screenshot |

## Send out updates

Installed devices check for updates every day and install them in the
background: yours from this repo, and security fixes straight from Debian.

### Set up (once)

1. Run `bash updates/setup.sh`. It makes your signing key and tells you which two
   GitHub settings to change. The repo has to be public on GitHub's free plan.
2. Send the first release: `bash release.sh 0.4.0 "First release"`
3. When the repo's **Actions** tab shows a green tick, build the ISO. Devices
   installed from that ISO, or any later one, get updates. Devices installed from
   an older ISO don't.

### Send an update

Change something in `updates/`, then:

```bash
bash release.sh 0.4.1 "What changed"
```

GitHub installs it on a clean Debian 13 first and only publishes it if that
works. Devices normally have it within a day, and people see your "what changed"
message at their next login. Desktop changes also appear at the next login.

To get it on one device straight away, open **Control Panel > Updates** and press
**Check for updates**.

### Good to know

- **Try it first.** Keep one test machine (a VM is fine), and update it as above
  before everyone else gets it. GitHub's check can't see how the desktop looks.
- **Undoing a bad update:** put the old files back and release a higher number.
  Devices never go backwards.
- **People's own choices win.** If someone picked their own wallpaper, yours won't
  replace it. Pinned taskbar icons are also kept per person, so changes to those
  only reach new accounts.
- **Never change** the package name `mydistro-desktop`, the signing key or the
  address in `updates/mydistro.sources` once devices are out there. The name
  people see can change at any time.
- **Protect your GitHub account** with two-factor sign-in. Anyone who can push
  here can install software on every device.

## Change it

These reach **every device** when you release an update. Paths are inside
`updates/`, and the Xfce settings are in
`files/usr/share/mydistro/xdg/xfce4/xfconf/xfce-perchannel-xml/`.

| What | Where |
|---|---|
| Name and website | `files/usr/lib/os-release` (`release.sh` sets the version) |
| Add an app | a new line in `Depends:` in `control` |
| Wallpaper | `files/usr/share/backgrounds/mydistro/default.jpg` |
| Logo | `files/usr/share/pixmaps/mydistro.png` |
| Panel, theme, shortcuts, terminal | the Xfce settings |
| Control Panel tiles | `files/usr/share/mydistro/control-panel/tiles.py` |
| Any other file | put it in `files/` at the path it should have |
| Run a command once | `postinst` (there's an example inside) |

These only affect **newly built ISOs**. Paths are inside `config/`.

| What | Where |
|---|---|
| Apps included from the start | `package-lists/apps.list.chroot` |
| No LibreOffice (smaller ISO) | delete `package-lists/office.list.chroot` |
| Language, keyboard, timezone | `includes.chroot/etc/live/config.conf.d/region.conf` |
| Installer logo and colours | `includes.chroot/etc/calamares/branding/mydistro/` |

The easiest way to change the look: set it up by hand, then copy the settings you
changed from `~/.config/xfce4/xfconf/xfce-perchannel-xml/` into the matching Xfce
settings file here.

After adding apps, run `bash check-packages.sh` to catch names that don't exist in
Debian.

## If something goes wrong

- **No Wi-Fi on a computer:** start it from the USB stick and look at Control
  Panel > Wi-Fi *before* installing. Most Wi-Fi chips work. Some older Broadcom
  ones (many older MacBooks) need the `broadcom-sta-dkms` package, and brand-new
  laptops may need a newer Linux version than Debian 13 starts with.
- **The build failed:** the reason is near the end of `build.log`.
- **An update didn't publish:** open the red run in the repo's Actions tab; the
  failed step says why. Fix it, then use "Re-run all jobs".
- **You want a completely fresh build:** `sudo lb clean --purge`, then build again.

The earlier Arch and Hyprland version is kept in `Hidden/`. It isn't used.

## Ideas for later

- [ ] Branded boot menu and boot splash
- [ ] A "beta" channel, so test machines get updates before everyone else
