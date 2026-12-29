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
- **Shell:** the `rbi>` shell and its seventeen commands, with `ls`, `cd`, `cat`, `mkdir`, `rm` and `echo TEXT > FILE`
- **Tests:** unit tests on Linux, and QEMU tests on BIOS and UEFI that type into the shell

## Next, for the RBI Kernel: its own ecosystem

The aim is a kernel that stands on its own: its own programs, its own desktop, and in time real software. It takes
the best of FreeBSD and Linux as its BSD 2-Clause licence allows: FreeBSD's code may be ported (notices kept);
from Linux come ideas and its documented interfaces, never its code.

Each step boots in QEMU and proves itself with a `[PASS]` check on the serial port before the next starts.

1. **Programs outside the kernel.** Our own GDT with user segments and a TSS, 4-level page tables with an address
   space per program, and the `syscall` instruction. A small Ring 3 program prints through a system call.
   `[PASS] usermode`
2. **System calls that match Linux's numbers** (`read`, `write`, `open`, `close`, `exit`, `brk`, `mmap`...), the way
   FreeBSD's Linux compatibility layer does it. A program built for Linux with no libraries (a static ELF) then
   runs unchanged, which is the route to real software later. `[PASS] linux_hello`
3. **Tasks.** A scheduler that switches on the timer, `fork`/`exec`/`wait`, and pipes. Several programs at once.
   `[PASS] sched`
4. **Programs from the boot disk.** Limine loads a ustar archive; the kernel unpacks it into `/` (the in-memory
   filesystem is in), and the shell runs programs from `/bin`. A static BusyBox would give the usual Unix
   commands.
5. **A desktop of its own.** A PS/2 mouse, a compositor with windows you can drag, a taskbar with a Start menu
   and a clock, a terminal window and a file browser, in E_DX Rose, in the classic style of early-2000s desktops.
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
