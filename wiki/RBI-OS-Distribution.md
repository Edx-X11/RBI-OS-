# RBI OS Distribution

**Status: an Arch-based live preview exists.** The **RBI OS live** ISO ([[Live ISO]]) boots KDE Plasma with RBiPlaneDE,
RB-Term, RB-Files and the RBI apps. Its current installer uses E_DX's Arch install script. This is the development
and recovery image while the CachyOS-based install path is prepared; the parts marked *later* below don't exist yet.

RBI OS is a desktop operating system built on CachyOS, which is itself built on Arch. It's set up for gaming, VR and
VRChat out of the box. Its parts:

| Part | What it is |
|---|---|
| linux-rbios | *later*: the kernel that runs the desktop, CachyOS's kernel with RBI settings, rebuilt automatically when CachyOS updates. The live ISO uses Arch's `linux` for now |
| RBiPlaneDE | **in the live ISO**: KDE Plasma with E_DX Rose and Rose Dawn themes, Windows 7 Aero-style glass, optional tiling |
| The [RBI packages](https://packages.etworks.xyz/) | **working**: the `rbi` pacman repository everything installs and updates from; its packages target both Arch Linux and CachyOS |
| RBI OS Software Hub | *early implementation*: a Rose-themed app for system repositories, AUR, Flatpak and Snap |
| RB-Term, RB-Files | **in the live ISO**: RBI OS's own terminal and file manager |
| E_DX's apps | **in the live ISO**: RBIScript, EDX Quill, RBI Crate, the RBI archive tool, gromfetch and E_DX Rose |
| The installer | *for now*, E_DX's Arch install script from the Arch preview; *in progress*, a Rose-branded Calamares path in the CachyOS image, pending Linux build and virtual-machine checks |

## Linux distribution setup

The CachyOS path builds on CachyOS's own live-image profile and installer components, then adds the RBI desktop
packages, RBiPlaneDE configuration and the initial Software Hub. Calamares copies the Hub into the installed system. `iso/build-cachyos.sh` is the starting build path; it pins the upstream
CachyOS profile and layers on the RBI packages. The profile includes a Rose-branded Calamares launcher and a local
installer package manifest that selects RBI OS apps while preserving CachyOS kernel and hardware groups. This is
still an early integration and needs a Linux build plus UEFI/BIOS virtual-machine checks. The existing Arch-based image stays available as the known-good
preview and recovery environment while the new image is brought up and checked in virtual machines.

The desktop pieces are already packaged: `rbi-desktop` installs RBiPlaneDE, RB-Term, RB-Files, RBIScript, and the
RBI apps from the `rbi` repository. The current setup work is therefore the system image, hardware defaults,
installation flow, Software Hub, and first-run experience; it does not need to repackage those applications.

The Software Hub has an initial Rose-themed desktop app under `software-hub/`. It searches Arch/CachyOS and RBI
repositories, AUR through CachyOS Shelly, Flathub, and Snap. Install, removal, and update actions show
the source and exact package identifier before using the existing package tools. It is bundled into the CachyOS image;
Snap and AUR sources require their system helper to be configured. This first version needs broader package result
coverage and Linux desktop checks before it is ready for release.

The first-run experience will take cues from [RebornOS](https://rebornos.org/): guided setup, helpful links, and
choices that let people opt out of optional apps. Hardware and kernel tools will take cues from
[Manjaro's hardware detection and kernel manager](https://wiki.manjaro.org/index.php?title=Manjaro_Hardware_Detection_Overview),
using CachyOS's supported hardware tooling where it fits the base. RBI OS starts with one polished KDE Plasma edition;
additional editions can follow once that default is reliable.

The first installable milestone should keep the CachyOS kernel and package repositories intact, install the RBI
desktop package set, and boot to the configured Plasma desktop in QEMU on both UEFI and BIOS. The GUI installer will
use a maintained install engine with an RBI OS interface, clear disk and partition choices, a final erase summary,
and optional package selection. It will install the same tested system. Desktop, login and boot screens, store,
welcome experience, and installer will share the E_DX Rose visual language. Until the installer has passed
virtual-machine checks, the CachyOS image remains a live preview and must not claim to install RBI OS.

To build the CachyOS-based preview on an Arch or CachyOS host with `archiso`, `git`, `squashfs-tools`, `grub`, and a Java 21+ JDK:

```sh
sudo bash iso/build-cachyos.sh out-cachyos
```

`CACHYOS_REF` can select a different upstream CachyOS Live ISO commit after that revision has been reviewed.

## How RBIScript and the RBI Kernel fit in

- **RBIScript is part of the system.** `rbis` comes preinstalled, and the distribution's own tools can be written
  in it: setup scripts, settings, services (`rbis service`), the firewall (`net.rules`), and monitors that watch the
  Linux kernel through eBPF (`@kernel_hook`).
- **One boot chain.** RBI OS boots with Limine, on UEFI and BIOS, ready for Secure Boot. That's the same chain the
  RBI Kernel uses today.
- **"RBI Kernel shell" in the boot menu.** Next to "RBI OS" and its fallback, the boot menu will offer the RBI
  Kernel as a diagnostics tool, like memtest: memory and CPU checks now, disks and hardware later.
- **Shared looks.** The E_DX Rose palette, the RBI 8x8 font and the UK-first keyboard layouts are the same in both.

linux-rbios stays the kernel that runs the desktop, Steam and VR. The RBI Kernel grows alongside it.

## Where it'll live

This repository's `iso/` folder holds the archiso profile and the workflow that builds the ISO and boot-tests it
(see [[Live ISO]]), as `kernel/` is tested. The desktop, the packages, the terminal and the file manager have
repositories of their own: [RBiPlaneDE](https://github.com/Edx-X11/RBiPlaneDE),
[rbi-packages](https://github.com/Edx-X11/rbi-packages), [RB-Term](https://github.com/Edx-X11/-RB-Term) and
[RB-Files](https://github.com/Edx-X11/RB-Files).
