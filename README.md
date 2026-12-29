# RBI OS

[![Build and boot](https://github.com/Edx-X11/RBI-OS-/actions/workflows/ci.yml/badge.svg)](https://github.com/Edx-X11/RBI-OS-/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Edx-X11/RBI-OS-?label=release&color=f472b6)](https://github.com/Edx-X11/RBI-OS-/releases/latest)
[![Kernel: BSD-2-Clause](https://img.shields.io/badge/kernel-BSD--2--Clause-c084fc)](kernel/LICENSE) [![The rest: MIT](https://img.shields.io/badge/the%20rest-MIT-c084fc)](LICENSE)

**[os.etworks.xyz](https://os.etworks.xyz/)** · [Wiki](https://github.com/Edx-X11/RBI-OS-/wiki) · [Releases](https://github.com/Edx-X11/RBI-OS-/releases) · written in [RBIScript](https://script.etworks.xyz/)

RBI OS is RBIndustries' operating system. This repository contains both a CachyOS-based desktop distribution foundation and a freestanding kernel written in RBIScript.

## RBI OS desktop distribution

![An installed RBI OS, booted from its own disk by CI](docs/screenshot-installed.png)

RBI OS is a desktop Linux distribution on [CachyOS](https://cachyos.org) and Arch: CachyOS's kernels and optimised
repositories underneath, KDE Plasma in [RBiPlaneDE](https://github.com/Edx-X11/RBiPlaneDE) on top, with
[RB-Term](https://github.com/Edx-X11/-RB-Term), [RB-Files](https://github.com/Edx-X11/RB-Files), RBIScript and the
other RBIndustries apps from the [RBI packages](https://packages.etworks.xyz/), Btrfs with snapshots, the Limine boot
menu (with the RBI Kernel as another entry), and the Rose **Software Hub** for the repositories, the AUR, Flathub and
Snap.

- **Install** with CachyOS's own Calamares installer, set up for RBI OS when it starts (`iso/cachyos/`).
- **Tested in CI** on every change: the live ISO is built and booted, every package the installer adds is checked
  to exist, and an RBI OS installed onto a disk the way the installer does it boots on UEFI and BIOS to the
  RBiPlaneDE desktop (the picture above).
- **Download** the `cachyos-…` [pre-releases](https://github.com/Edx-X11/RBI-OS-/releases) (in parts: the ISO is
  over GitHub's 2 GiB limit; the notes say how to join them).

```sh
bash iso/build-cachyos.sh --validate          # quick checks
sudo bash iso/build-cachyos.sh out-cachyos     # build the ISO on Arch or CachyOS
```

More: [RBI OS distribution](https://github.com/Edx-X11/RBI-OS-/wiki/RBI-OS-Distribution) (what you get, how the
installer is set up, how it's tested), [Software Hub](software-hub/README.md), and the older Arch-based
[live preview](https://github.com/Edx-X11/RBI-OS-/wiki/Live-ISO).

## The RBI Kernel

The latest published RBI Kernel release is **v0.1.5**. It is a freestanding `.rbis` bare-metal kernel, not the Linux kernel that runs the desktop distribution.

```
power on
 └─► UEFI or BIOS firmware
      └─► Limine (Secure Boot ready)
           └─► the RBI Kernel: E_DX Rose screen, interrupts, timer, keyboard, memory, the rbi> shell
```

What it does today:

- **Screen**: Limine's framebuffer in E_DX Rose colours, with the RBI Kernel banner, the 8x8 font (with £ and ¬)
  and a console that scrolls. Everything is copied to the serial port, COM1.
- **Interrupts**: a 256-entry IDT built by `rbis build`'s `@interrupt` support. CPU exceptions stop the kernel with
  a clear message (a page fault names the address). The 8259 PIC sends IRQs to vectors 32–47.
- **Timer**: the PIT at 100 Hz, with `sleep_ms` between ticks.
- **Keyboard**: PS/2, read in its interrupt into a ring buffer. **UK layout** by default (`"` on 2, `£` on 3, `@`
  on `'`, `#~` by enter, `\|` by left shift), US available. Shift, caps lock and arrow keys work.
- **Memory**: a bitmap physical memory manager over Limine's memory map, with 4 KiB pages, and a kernel heap (`kmalloc`, `kfree`, `krealloc`) that catches double frees, checked by a self-test at every boot.
- **Files**: a filesystem in memory under `/` (`/etc`, `/home`, `/tmp`), with folders, files up to 1 MiB, and paths
  that work as on Linux and FreeBSD (`/`, `.`, `..`). Nothing is saved to a disk yet: it starts again at each boot.
- **Programs**: code outside the kernel, in Ring 3, each in its own address space (4-level page tables), asking
  the kernel through the `syscall` instruction. System calls use Linux's numbers, so a static Linux program runs
  unchanged as far as the calls it makes are there: `/bin/hello` (RBIScript), `/bin/chello` (C, built by gcc)
  and `/bin/crash`, which breaks the rules and is stopped while the kernel carries on.
- **Tasks**: up to 16 programs at once. The timer shares the CPU between them; `fork`, `execve`, `wait4`, pipes
  and `dup2` let programs start each other and pass data along. `/bin/tasks` tries all of it.
- **A C library**: ordinary C programs linked against musl run unchanged (`printf`, `malloc`, `fopen`, `fork`),
  at fixed addresses or as static position-independent programs. Each task keeps its own floating point
  registers (SSE, and AVX where the CPU has it).
- **A desktop**: type `desktop` for windows you can drag, a taskbar with a Start menu and a clock, a terminal
  running `sh` and a file browser, with a PS/2 mouse. The windows are the kernel's own so far; programs still
  talk through the terminal.
- **A boot disk**: the programs and files arrive as one tar archive that Limine loads with the kernel; the kernel
  unpacks it into `/` when it starts. (It can't read a disk itself yet.)
- **Userland**: `sh`, a shell that is itself a program in Ring 3, with `hello | wc`, `> FILE` and `< FILE`; and
  `ls`, `cat`, `wc` and `echo`.
- **Shell**: `run FILE`, `help`, `about`, `mem`, `uptime`, `cpuinfo`, `echo` (with `>` and `>>`), `ls`, `cd`, `pwd`, `cat`,
  `write`, `mkdir`, `touch`, `rm`, `layout uk|us`, `clear`, `reboot`. The prompt shows the folder you are in.

### Try it

Download `rbi-kernel.iso` from the [latest release](https://github.com/Edx-X11/RBI-OS-/releases/latest) and boot it:

```sh
qemu-system-x86_64 -M q35 -m 256M -cdrom rbi-kernel.iso -serial stdio
```

Add `-bios /usr/share/ovmf/OVMF.fd` (or your system's OVMF) for UEFI. [Getting Started](https://os.etworks.xyz/getting-started.html)
has VirtualBox, VMware and every OS.

### Build and run

You need [RBIScript](https://github.com/Edx-X11/RBIScript) (`rbis`), Limine's files, `xorriso`, and QEMU to try it:

```sh
curl -fL https://github.com/Limine-Bootloader/Limine/releases/latest/download/limine-binary.tar.gz | tar xz
make -C limine-binary
sh build.sh --run            # boots in QEMU on BIOS; add --uefi for UEFI firmware
```

On Arch, the tools are `pacman -S libisoburn qemu-full edk2-ovmf`, and on Debian or Ubuntu `apt install xorriso
qemu-system-x86 ovmf`. `build/rbi-kernel.iso` is a hybrid image made to boot from a USB stick too; it's tested in
virtual machines so far. `sh build.sh --sign db.key
db.crt` makes an image for Secure Boot: see RBIScript's
[Bare Metal and Kernels](https://script.etworks.xyz/bare-metal.html) guide.

### How it's tested

Every push goes through two stages:

1. **Unit tests** (`tests/unit`). The keymaps, the memory manager and the shell are built as ordinary Linux
   programs (`rbis build --target linux`) and their output is checked line by line. No reboot needed.
2. **QEMU** (`tests/qemu_test.py`). The image boots on BIOS and on UEFI. The test then types into the shell with
   real PS/2 key presses (QEMU's `sendkey`) and checks each answer on the serial port. That covers every command,
   the UK and US layouts, backspace, and the timer really running at 100 Hz. It also takes screenshots and checks
   the E_DX Rose colours on screen. The screenshots and serial logs are saved with each CI run.

Run the unit tests yourself with `sh tests/run_unit.sh path/to/rbis.jar`.

### Documentation

The guide is on [os.etworks.xyz](https://os.etworks.xyz/) and in the [wiki](https://github.com/Edx-X11/RBI-OS-/wiki), from the
same files in `wiki/`: getting started, using the shell, how it works, writing kernel code, testing, Secure Boot,
the RBI OS distribution plan and the roadmap. Every push to `main` that changes the kernel makes a release, after
booting it on BIOS and UEFI.

### Layout

| File | What's in it |
| --- | --- |
| `kernel/main.rbis` | `kmain`: brings everything up in order, then runs the shell |
| `kernel/os.rbis` | imports every part (the tests import this too) |
| `kernel/console.rbis` | the E_DX Rose screen, banner and scrolling text console |
| `kernel/font8x8.rbis` | the 8x8 font, ASCII plus £ and ¬ |
| `kernel/interrupts.rbis` | the `@interrupt` handler and kernel panics |
| `kernel/pic.rbis`, `kernel/pit.rbis` | the interrupt controllers and the 100 Hz timer |
| `kernel/rtc.rbis` | the real date and time, from the PC's clock |
| `kernel/keyboard.rbis`, `kernel/keymap.rbis` | the PS/2 keyboard and UK/US layouts |
| `kernel/pmm.rbis` | the physical memory manager |
| `kernel/heap.rbis` | the kernel heap: `kmalloc`, `kfree`, `krealloc` |
| `kernel/fs.rbis` | the in-memory filesystem: folders, files and paths |
| `kernel/tar.rbis` | unpacks the boot disk (a tar archive Limine loads) into `/` |
| `kernel/gdt.rbis` | the segment table with Ring 3's segments, and the TSS |
| `kernel/vm.rbis` | page tables: an address space per program |
| `kernel/elf.rbis` | loads a program file (static ELF64) |
| `kernel/proc.rbis` | the `syscall` entry, stepping into Ring 3 and out again |
| `kernel/task.rbis` | tasks, the scheduler, pipes and the terminal |
| `kernel/syscall.rbis` | the system calls, with Linux's numbers |
| `kernel/gfx.rbis`, `kernel/mouse.rbis`, `kernel/term.rbis`, `kernel/wm.rbis` | the desktop: drawing, the PS/2 mouse, the terminal's grid, and the windows, taskbar and Start menu |
| `kernel/shell.rbis` | the `rbi>` prompt and its commands |
| `user/` | the programs put in `/bin`: `hello.rbis`, `chello.c`, `crash.rbis`, `tasks.c`, `sh.c`, `ls.c`, `cat.c`, `wc.c`, `echo.c` (and `rbi.h`, which they share) |

### What's next

The kernel is being built into its own ecosystem, a step at a time, each proven in QEMU before the next:
programs outside the kernel with Linux's system call numbers (0.3), several tasks at once (0.4), and a Ring 3 shell
and C library support (0.5), programs loaded from the boot disk (0.6) and the first part of a desktop (0.7) are in; next come windows for programs, a dynamic loader, and more of the desktop of
its own (mouse, windows, taskbar, Start menu), and disks, USB and networking. The full list, in order, is in the
[Roadmap](https://github.com/Edx-X11/RBI-OS-/wiki/Roadmap).

### Licence

The **RBI Kernel** (`kernel/`) is [BSD 2-Clause](kernel/LICENSE), the licence FreeBSD uses. Everything else here
(the distribution's build scripts, the Software Hub, the tests and the site) is [MIT](LICENSE).

The kernel takes the best of FreeBSD and Linux in the way its licence allows: code from FreeBSD and other
BSD- or MIT-licensed projects may be ported, with its copyright notice kept; from Linux, which is GPL, only ideas,
designs and its documented interfaces (the system call numbers, file formats) are used, never its code.
