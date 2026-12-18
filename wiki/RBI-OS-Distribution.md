# RBI OS Distribution

RBI OS is a CachyOS-based desktop distribution with a custom RBIndustries desktop, software catalog, and installer. The image profile is in active development; the CachyOS ISO has not yet completed its Linux-host build and UEFI/BIOS installer boot checks.

## Desktop and software

- **RBiPlaneDE** is the default Plasma desktop, using the E_DX Rose / Rose Dawn visual theme and RBiPlane-Icons from [RBiPlaneDE](https://github.com/Edx-X11/RBiPlaneDE).
- **RB-Term**, **RB-Files**, RBIScript, and other RBIndustries apps are packaged in [rbi-packages](https://github.com/Edx-X11/rbi-packages).
- The Rose-themed **Software Hub** is in `software-hub/`. It can search system repositories, AUR through Shelly, Flathub, and Snap; package actions show a confirmation with the package identifier and command. Results show repository badges, version, and reported package size. Snap browsing/installing checks `snapd.socket` and offers an administrator-confirmed enable button when it is inactive.
- Featured catalog sections include RBIndustries Suite, Gaming & VR, and Creation & Media. They are curated recommendations; availability depends on the enabled repositories and package IDs.

## Build the CachyOS ISO

Run a quick local validation without root, network access, or `mkarchiso`:

```sh
bash iso/build-cachyos.sh --validate
```

Build from an Arch or CachyOS host with `archiso`, `git`, `curl`, Java 21, `shellcheck`, and the packages needed by the pinned CachyOS desktop image:

```sh
sudo bash iso/build-cachyos.sh out-cachyos
```

The builder pins CachyOS Live ISO and CachyOS Calamares commits, adds the RBI desktop/package repo and Hub, and stages the current RBI Kernel ELF. Change the pin only after reviewing upstream changes. The Calamares overlay selects Limine and puts the EFI system partition at `/boot`, defaults automatic formatting to Btrfs, and creates root/home/cache/log subvolumes. The post-install step initializes Snapper for the Btrfs root and enables its timeline/cleanup timers plus `limine-snapper-sync`; `snap-pac` creates package transaction snapshots.

The installed boot menu has an RBI OS `linux-cachyos` entry and the RBI Kernel 0.1.5 bare-metal shell entry. A distinct `linux-rbios` entry is added when both its kernel and initramfs are installed; the RBI package repository currently does not publish that kernel, so it does not appear in a normal install yet. The separate CachyOS live image still uses its upstream live boot flow.

The currently published `live-…` pre-release is a separate Arch-based preview built with `iso/build.sh`. Its **Install RBI OS** button runs E_DX's Arch install script. Do not confuse it with the newer CachyOS/Calamares profile.

## Design direction

RBI OS takes useful ideas from RebornOS's guided first-run setup and Manjaro's hardware/kernel management while keeping a single Plasma edition initially. CachyOS's supported hardware tooling and kernel remain the base. The installer, desktop, store, welcome experience, and boot menu use the Rose identity.

## RBI Kernel relationship

The freestanding RBI Kernel is a second project in this repository, built in RBIScript and tested with Linux unit tests and BIOS/UEFI QEMU boots. The latest released kernel is v0.1.5. It is not the Linux kernel used to run the desktop; it appears as an optional diagnostics/bare-metal entry in the installed Limine menu.

The desktop and kernel have separate build/test paths. See [[Live ISO]], [[Testing]], and the [Software Hub README](../software-hub/README.md).
