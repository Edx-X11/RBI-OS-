# RBI OS

[![Build and boot](https://github.com/Edx-X11/RBI-OS-/actions/workflows/ci.yml/badge.svg)](https://github.com/Edx-X11/RBI-OS-/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Edx-X11/RBI-OS-?label=release&color=f472b6)](https://github.com/Edx-X11/RBI-OS-/releases/latest)
[![MIT](https://img.shields.io/badge/licence-MIT-c084fc)](LICENSE)

**[os.etworks.xyz](https://os.etworks.xyz/)** · [Wiki](https://github.com/Edx-X11/RBI-OS-/wiki) · [Releases](https://github.com/Edx-X11/RBI-OS-/releases) · written in [RBIScript](https://script.etworks.xyz/)

RBI OS is RBIndustries' operating system. This repo holds two parts of it:

- **`kernel/`: the RBI Kernel**, a kernel written in [RBIScript](https://github.com/Edx-X11/RBIScript) and compiled
  to machine code by `rbis build`. It boots through Limine on UEFI and BIOS machines. In RBI OS it'll appear in the
  boot menu as the **RBI Kernel shell**, a built-in diagnostics tool, and it's where RBIScript grows towards
  running a whole system by itself.
- **`iso/`: RBI OS live**, a preview of the distribution: KDE Plasma with [RBiPlaneDE](https://github.com/Edx-X11/RBiPlaneDE),
  [RB-Term](https://github.com/Edx-X11/-RB-Term), [RB-Files](https://github.com/Edx-X11/RB-Files) and the RBI apps
  from the [RBI packages](https://packages.etworks.xyz/), on Arch Linux, with **Install RBI OS** on the desktop.
  Built with archiso and booted to the desktop in QEMU by CI. See [the live ISO](#rbi-os-live).

## RBI OS live

![RBI OS live: the RBiPlaneDE desktop with Install RBI OS, RB-Term, RB-Files and Firefox on the taskbar](docs/screenshot-live.png)

<sub>Taken by CI, booting the ISO in QEMU on UEFI.</sub>

A live ISO: boot it from a USB stick or in a virtual machine and you're straight into KDE Plasma, dressed in
RBiPlaneDE, with RB-Term, RB-Files, RBIScript, EDX Quill, RBI Crate, Firefox, and **Install RBI OS** on the desktop.
That runs [E_DX's install script](https://github.com/Edx-X11/E_DX-s-Arch-install-Script), which installs Arch Linux
with Plasma and the RBI apps onto a disk you choose (wiping it; it asks first).

```
iso/build.sh        archiso's releng profile + the [rbi] repo, Plasma, RBiPlaneDE, the live user, RBI branding
iso/boot_test.py    boots the ISO in QEMU on BIOS and UEFI until the desktop draws in E_DX Rose
```

Download it from the newest `live-…` [pre-release](https://github.com/Edx-X11/RBI-OS-/releases). It's a preview:
it runs Arch's own kernel and repositories; linux-rbios, CachyOS's repositories and the Calamares installer come
later. The [Live ISO](https://github.com/Edx-X11/RBI-OS-/wiki/Live-ISO) wiki page has the details.

## The RBI Kernel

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
- **Shell**: `help`, `about`, `mem`, `uptime`, `cpuinfo`, `echo`, `layout uk|us`, `clear`, `reboot`.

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
| `kernel/keyboard.rbis`, `kernel/keymap.rbis` | the PS/2 keyboard and UK/US layouts |
| `kernel/pmm.rbis` | the physical memory manager |
| `kernel/heap.rbis` | the kernel heap: `kmalloc`, `kfree`, `krealloc` |
| `kernel/shell.rbis` | the `rbi>` prompt and its commands |

### What's next

Each step boots in QEMU and proves itself with a `[PASS]` check before the next one starts:

1. Our own GDT and TSS, 4-level paging, and an ELF loader running a small Ring 3 program that prints through
   `syscall` (`[PASS] usermode`)
2. Growable lists and strings for kernel code, from `rbis build`, on the kernel heap (the heap itself is done)
3. A scheduler with `futex` (`[PASS] sched_futex`), and a RAM disk from a ustar or `.rbicrate` module
4. PCI, then NVMe reading sector 0 (`[PASS] nvme_read`), then the BSD driver shim
5. The long road from the RBI OS desktop spec: AF_UNIX sockets and memfd, DRM/KMS (VirtIO-GPU first), and 32-bit
   compatibility

### Licence

[MIT](LICENSE). Everything here is written for RBI OS. Hardware specifications, OSDev documentation and other
kernels' source (Linux, the BSDs) are read to understand how hardware behaves; GPL code is never copied in.
