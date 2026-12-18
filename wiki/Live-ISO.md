# Live ISO

**RBI OS live** is a bootable ISO with the RBI OS desktop: KDE Plasma (Wayland) dressed in RBiPlaneDE, with
RB-Term, RB-Files, RBIScript, EDX Quill, RBI Crate, E_DX Rose, the RBI Kernel image and Firefox, all from the
[RBI packages](https://packages.etworks.xyz/), on Arch Linux.

![RBI OS live, booted in QEMU by CI](https://raw.githubusercontent.com/Edx-X11/RBI-OS-/main/docs/screenshot-live.png)

This is the **Arch-based live preview**, kept separate from the CachyOS/Calamares development profile. It runs Arch's
kernel and repositories and its current installer is E_DX's Arch install script. The CachyOS builder is
`iso/build-cachyos.sh`; it has a Rose Calamares overlay and Software Hub but still needs its Linux-host build and
installed-system VM checks (see [[RBI OS Distribution|RBI-OS-Distribution]]).

## Try it

1. Download `rbi-os-….iso` from the newest `live-…` [pre-release](https://github.com/Edx-X11/RBI-OS-/releases),
   and check it against `SHA256SUMS`.
2. Write it to a USB stick (Ventoy, Rufus in DD mode, or `sudo dd if=rbi-os-….iso of=/dev/sdX bs=4M status=progress`),
   or boot it in a virtual machine:
   ```sh
   qemu-system-x86_64 -enable-kvm -cpu host -m 4096 -smp 2 -vga virtio -cdrom rbi-os-….iso
   ```
3. Choose **RBI OS live** in the boot menu (BIOS or UEFI). You're logged straight in as the live user `rbi`, with no
   password; `sudo` works without one too.

The first time the desktop starts it switches on RBiPlaneDE: Rose at night, Rose Dawn by day, with its taskbar and
the dynamic wallpaper, which fades through dawn, day, dusk and night.

## Install

**Install RBI OS** on the desktop opens RB-Term and runs
[E_DX's install script](https://github.com/Edx-X11/E_DX-s-Arch-install-Script) (the newest from GitHub if there's
internet, otherwise the copy on the ISO). It installs Arch Linux with KDE Plasma onto a disk you choose, **wiping that
disk** after asking, and adds the RBI package repository with RBiPlaneDE, RB-Term, RB-Files and the RBI apps. It needs
a UEFI machine and an internet connection.

## How it's built

`iso/build.sh` runs as root on Arch Linux (CI runs it in a privileged `archlinux` container):

1. It copies archiso's own `releng` profile, the one the official Arch ISO is made from, so it keeps up with archiso.
2. It adds the packages in `iso/packages.x86_64` and the `[rbi]` repository, both for building and inside the live
   system.
3. It swaps releng's console setup (root logged in on tty1, systemd-networkd and iwd) for SDDM and NetworkManager.
4. It lays `iso/airootfs/` over the top: the live user, SDDM logging that user into Plasma, `os-release` saying RBI OS,
   the first-login setup, and the **Install RBI OS** launcher. It puts a copy of the install script in `/opt/edx-install`.
5. It renames the boot entries to RBI OS live and sends the kernel's messages to the serial port too.
6. `mkarchiso` makes `out/rbi-os-<date>-x86_64.iso`.

```sh
sudo bash iso/build.sh out      # on Arch, with a few GB free
```

## How it's tested

`iso/boot_test.py` boots the ISO in QEMU (with KVM when it can) twice, on BIOS and on UEFI. It reads the serial port
for the kernel and for the live system's own messages ("the live user is ready", "the desktop is starting"), then
takes screenshots until the desktop has drawn and checks it's E_DX Rose. CI prints a small copy of the screenshot
in its log.

On `main`, CI publishes each ISO that passes as a pre-release named `live-<date>.<build>`, so the RBI Kernel's own
releases stay the "latest" ones. GitHub allows 2 GiB per release file, so the ISO's package list is kept lean;
more apps install afterwards with pacman.
