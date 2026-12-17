# RBI OS Distribution

**Status: a live preview exists.** The **RBI OS live** ISO ([[Live ISO]]) boots KDE Plasma with RBiPlaneDE, RB-Term,
RB-Files and the RBI apps on Arch Linux, and can install that onto a disk with E_DX's install script. The parts
marked *later* below don't exist yet.

RBI OS is a desktop operating system built on CachyOS, which is itself built on Arch. It's set up for gaming, VR and
VRChat out of the box. Its parts:

| Part | What it is |
|---|---|
| linux-rbios | *later*: the kernel that runs the desktop, CachyOS's kernel with RBI settings, rebuilt automatically when CachyOS updates. The live ISO uses Arch's `linux` for now |
| RBiPlaneDE | **in the live ISO**: KDE Plasma with E_DX Rose and Rose Dawn themes, Windows 7 Aero-style glass, optional tiling |
| The [RBI packages](https://packages.etworks.xyz/) | **working**: the `rbi` pacman repository everything installs and updates from |
| RBI OS Software Hub | *later*: one place for the RBI and CachyOS repos, the AUR, Flatpak and Snap |
| RB-Term, RB-Files | **in the live ISO**: RBI OS's own terminal and file manager |
| E_DX's apps | **in the live ISO**: RBIScript, EDX Quill, RBI Crate, the RBI archive tool, gromfetch and E_DX Rose |
| The installer | *for now*, E_DX's Arch install script from the desktop; *later*, Calamares branded in Rose, with the script as the "advanced" option |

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
