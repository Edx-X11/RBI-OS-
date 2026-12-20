# RBI OS Distribution

RBI OS is a desktop Linux distribution built on [CachyOS](https://cachyos.org) and Arch Linux: CachyOS's optimised
kernels and repositories underneath, KDE Plasma dressed in [RBiPlaneDE](https://github.com/Edx-X11/RBiPlaneDE) on
top, and the RBIndustries apps from the [RBI packages](https://packages.etworks.xyz/).

![An installed RBI OS, booted from its own disk by CI](https://raw.githubusercontent.com/Edx-X11/RBI-OS-/main/docs/screenshot-installed.png)

*An installed RBI OS, booted from its own disk in QEMU by CI: RBiPlaneDE switched itself on at first login.*

## What you get

- **The desktop**: Plasma with RBiPlaneDE (Rose by night, Rose Dawn by day, its taskbar and the dynamic wallpaper),
  the RBiPlane login screen, RB-Term, RB-Files, RBIScript, EDX Quill, RBI Crate and E_DX Rose (`rbi-desktop`).
  RBiPlaneDE switches itself on the first time each person logs in (`rbi-os-settings`).
- **CachyOS underneath**: `linux-cachyos` and `linux-cachyos-lts`, CachyOS's x86-64-v3/v4 packages on PCs that can
  run them, its hardware detection (`chwd`) and settings.
- **Btrfs with snapshots**: CachyOS's subvolume layout, Snapper, `snap-pac` snapshots around every package change,
  and the snapshots in the boot menu (`limine-snapper-sync`).
- **Limine** as the boot menu, under the RBI OS name, with **the RBI Kernel** as another entry: the bare-metal
  RBIScript shell from this repository.
- **The RBI Software Hub** (`software-hub/`): one place to search and install from the Arch, CachyOS and RBI
  repositories, the AUR (through Shelly, in a terminal you can read), Flathub and Snap. Every install shows the exact
  command first. snapd is only in the AUR, so the Hub offers to build it with Shelly the first time you choose Snap.

## Installing

Boot the live ISO and choose **Install RBI OS** on the desktop. It starts **CachyOS's own Calamares installer**, in
E_DX Rose, after bringing it up to date. `iso/cachyos/rbi-calamares-setup` then sets it up for RBI OS at that moment,
from whatever CachyOS's installer is that day, changing as little as it can:

- RBI OS's branding, and Plasma as the desktop (the desktop question is skipped)
- SDDM as the login screen instead of Plasma Login, the RBI Software Hub instead of CachyOS's package installer, and
  no CachyOS welcome app
- an **RBI OS desktop** package group that can't be unticked
- one step of RBI OS's own just before the installer finishes (`iso/cachyos/configure-limine`): the RBI OS name on
  the boot menu, the RBI Kernel entry, Snapper if it isn't set up yet, and the Software Hub

Everything else is CachyOS's: partitioning (Btrfs by default, the EFI system partition at `/boot` for Limine),
encryption, users, the boot loader choice (Limine by default; GRUB, systemd-boot and rEFInd can still be chosen,
without the RBI Kernel entry, but CI only tests Limine). The installer needs the internet: it installs the newest packages.

## How it's tested

Every push that touches the ISO or installer runs `.github/workflows/iso-cachyos.yml`:

1. **The installer setup** runs against CachyOS's newest Calamares (`tests/calamares_setup_test.py`): RBI OS's step
   runs once, after the boot loader and before unmounting; every other CachyOS step is kept, in order; Plasma is
   selected; the RBI group is there once.
2. **Every package the installer adds** resolves against Arch, CachyOS and the RBI repositories, the way an install
   sees them, so a renamed or missing package fails CI rather than someone's install.
3. **The live ISO** is built (`iso/build-cachyos.sh`, on CachyOS's own live profile) and booted in QEMU on BIOS and
   UEFI until the Rose desktop draws.
4. **An installed system**: `iso/install_test.sh` installs RBI OS onto a disk image the way the installer does (the
   same partitions, packages, Limine setup and RBI OS step), and CI boots that disk on **UEFI and BIOS** until
   SDDM logs in and RBiPlaneDE's desktop draws.

What CI doesn't do is click through Calamares itself, which needs a person. `tests/configure_limine_test.sh` checks the
boot-menu step against a CachyOS-style `limine.conf`.

## Build it yourself

On Arch or CachyOS, as root, with `archiso`, `mkinitcpio-archiso`, `git`, `curl`, `python-yaml`, a Java 21 JDK and
CachyOS's signing key trusted (`tests/cachyos-host-repos.sh` does that in a container):

```sh
bash iso/build-cachyos.sh --validate          # quick checks, no root or network
sudo bash iso/build-cachyos.sh out-cachyos     # the ISO, about 3 GiB
```

`CACHYOS_REF` picks CachyOS's live profile revision (a pinned commit by default) and `RBI_KERNEL_VERSION` an RBI
Kernel release (the newest by default).

## Downloads

CachyOS-based ISOs are published from `main` as `cachyos-…` pre-releases. The whole ISO is on the Internet Archive, linked from each release (once that upload is set up; until then it comes in parts). They're about 3 GiB, over GitHub's 2 GiB
limit for one file, so they come in parts: download them all, join them (`cat rbi-os-cachyos-….iso.part* >
rbi-os-cachyos-….iso`, or `cmd /c copy /b` on Windows: the release notes give the exact command) and check the result
against `SHA256SUMS`.

The older `live-…` pre-releases are the Arch-based preview ([[Live ISO]]), whose installer is E_DX's Arch install
script.

## The RBI Kernel

The freestanding RBI Kernel is a second project in this repository, written in RBIScript. It isn't the Linux kernel
that runs the desktop: it's an extra entry in the installed Limine menu, to boot into the `rbi>` shell.
