# Roadmap

## Done

- **Boot:** Limine on UEFI and BIOS, a hybrid ISO, and Secure Boot signing with hash-pinned kernel and config
- **The screen:** an E_DX Rose framebuffer console with the 8x8 font, £ and ¬, mirrored to COM1
- **Interrupts and timer:** the interrupt table, kernel panics with the fault's name and address, the PIC, and the
  PIT at 100 Hz
- **Keyboard:** PS/2 with a ring buffer, UK and US layouts
- **Memory:** the physical page allocator, and the kernel heap (`kmalloc`, `kfree`, `krealloc`) with a self-test at
  boot
- **Files:** a filesystem in memory: folders and files under `/`, Unix-style paths, files that grow to 1 MiB
- **Programs (0.3):** code outside the kernel, in Ring 3: the kernel's own GDT and TSS, 4-level page tables with
  an address space per program, the `syscall` instruction, an ELF loader, and system calls with Linux's numbers
  (files, memory, the terminal, time). An RBIScript program and a C program built by gcc for Linux both run
  unchanged; a program that breaks the rules is stopped and the kernel carries on. `[PASS] usermode`,
  `[PASS] linux_hello`. See [[Programs]]
- **Tasks (0.4):** up to 16 programs at once, the timer sharing the CPU between them (round robin), `fork`,
  `execve`, `wait4`, `kill`, pipes and `dup2`, sleeping, and a terminal that hands programs whole typed lines.
  Ctrl+C from the keyboard or a serial terminal stops everything running. `[PASS] sched`
- **A C library (0.5):** programs linked against musl run unchanged, at fixed addresses or position-independent
  (static PIE): `printf`, `malloc`, `stdio` files, `opendir`, `fork`, pipes. `[PASS] libc`
- **Floating point per task (0.5):** SSE state is saved and restored as tasks take turns, and AVX too where the CPU has
  it. One QEMU run boots with AVX and one without, so both ways are tested.
- **The real date and time, and an environment:** the PC's clock is read at boot (`date`, `time()`,
  `clock_gettime`); programs get `PATH` and `HOME`, and `execve` passes the environment on.
- **Hardening:** `stress` tries to break the kernel from a program and can't; a program's fault is reported to
  its parent as the signal Linux would send (SIGSEGV, SIGILL, SIGFPE).
- **Windows for programs (0.8):** a program asks for a window and draws in a picture it shares with the desktop;
  keys and the mouse reach it as events. `paint` and `clock` are the first. `[PASS] windows`
- **The desktop (0.7):** `desktop` at the prompt: windows you can drag, a taskbar with a Start menu and a clock,
  a terminal running `sh`, a file browser, a PS/2 mouse. See [[The Desktop|Desktop]]. `[PASS] desktop`
- **The boot disk (0.6):** programs and files come from a tar archive that Limine loads with the kernel and the
  kernel unpacks into `/` at boot; adding a file to the system is putting it under `disk/`. `[PASS] bootdisk`
- **Userland (0.5):** a shell that is a program (`sh`, with pipes and redirection) and `ls`, `cat`, `wc`, `echo`, all in
  Ring 3. Ctrl+C stops the program the shell is running, not the shell. `[PASS] userland`
- **Shell:** the `rbi>` shell and its eighteen commands, with `ls`, `cd`, `cat`, `mkdir`, `rm`, `echo TEXT > FILE`
  and `run`; a program in `/bin` runs by its name
- **Tests:** unit tests on Linux, and QEMU tests on BIOS and UEFI that type into the shell

## Next, for the RBI Kernel: its own ecosystem

The aim is a kernel that stands on its own: its own programs, its own desktop, and in time real software. It takes
the best of FreeBSD and Linux as its BSD 2-Clause licence allows: FreeBSD's code may be ported (notices kept);
from Linux come ideas and its documented interfaces, never its code.

Each step boots in QEMU and proves itself with a `[PASS]` check on the serial port before the next starts.

1. ~~Programs outside the kernel~~ **done in 0.3.** `[PASS] usermode`
2. ~~System calls that match Linux's numbers~~ **about sixty are in**, enough for static programs linked against
   the musl C library. `[PASS] linux_hello`, `[PASS] libc`. Still to come here: a dynamic loader (shared
   libraries), `poll`/`select`, sockets.
3. ~~Tasks~~ **done in 0.4.** `[PASS] sched`. Still to come here: signals a program can catch (ignoring one
   works), copy-on-write
   `fork`, threads, and running things in the background from the shell (`&`, `|`).
4. ~~Programs from the boot disk~~ **done in 0.6.** Limine loads `disk.tar` with the kernel and the kernel unpacks
   it into `/`. `[PASS] bootdisk`. Still to come here: a static BusyBox for the usual Unix commands (it needs
   more system calls, and files bigger than 1 MiB).
5. **A desktop of its own.** In so far: a PS/2 mouse, windows you can drag, a taskbar with a Start menu and a
   clock, a terminal window running `sh`, a file browser (0.7); and programs opening windows of their own, with
   Paint and Clock as the first two (0.8). `[PASS] desktop`, `[PASS] windows`. Still to come: more than one
   terminal, resizing, starting straight into the desktop, and a toolkit so programs needn't draw every pixel.
6. **Hardware.** PCI, then disks (AHCI/NVMe) so files survive a restart, with a FAT or ext2 filesystem; USB
   keyboards and mice; a network card and a TCP/IP stack (FreeBSD's is the model, and may be ported).
7. **The long road.** Dynamic linking and a C library so ordinary Linux programs run, graphics drivers, sound.
   A modern web browser, Snap and Flatpak sit at the far end of this road: they need most of what Linux provides.
   Until then, the Linux-based RBI OS is the one for everyday use.

## RBI OS distribution status

Done: the CachyOS-based live ISO builds in CI; the installer is CachyOS's current Calamares, set up for RBI OS when it
starts; every package it adds is checked to exist; and an installed RBI OS (installed the way the installer does it)
boots from its own disk on UEFI and BIOS to the RBiPlaneDE desktop. See [[RBI OS Distribution|RBI-OS-Distribution]].

Next:

- run the real Calamares installer in a virtual machine, by hand, before calling a release stable
- RBI OS's own name in `/etc/os-release` on installed systems (it says CachyOS: CachyOS's `filesystem` package writes it). The boot menu already says RBI OS
- a smaller ISO, so it fits in one download
- a separate `linux-rbios` desktop kernel, once it's packaged and tested
