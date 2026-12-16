# RBI OS Distribution

**Status: planned, not started.** This page describes what the distribution will be. Nothing in it exists yet
except the RBI Kernel.

RBI OS is a desktop operating system built on CachyOS, which is itself built on Arch. It's set up for gaming, VR and
VRChat out of the box. Its parts:

| Part | What it is |
|---|---|
| linux-rbios | the kernel that runs the desktop: CachyOS's kernel with RBI settings, rebuilt automatically when CachyOS updates |
| RBiPlaneDE | the desktop: KDE Plasma with E_DX Rose and Rose Dawn themes, Windows 7 Aero-style glass, optional tiling |
| RBI OS Software Hub | one place for the RBI and CachyOS repos, the AUR, Flatpak and Snap |
| RB-Term, RB-Files | RBI OS's own terminal and file manager |
| E_DX's apps | EDX Quill, EDX Live Weather, the RBI archive tool, gromfetch and baafetch, preinstalled |
| The installer | Calamares, branded in Rose, with the Arch install script as an "advanced" option |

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

This repository's `iso/` folder will hold the archiso profile, the package list, the installer's settings and
branding, and the workflow that builds the ISO and boot-tests it, as `kernel/` is tested today. The desktop, the
packages, the terminal and the file manager get repositories of their own.
