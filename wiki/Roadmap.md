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

## Next, for the RBI Kernel

Each step boots in QEMU and proves itself with a `[PASS]` check on the serial port before the next starts.

1. **User mode.** Our own GDT with user segments and a TSS, 4-level page tables, and an ELF loader. A small Ring 3
   program prints through the `syscall` instruction. `[PASS] usermode`
2. **Lists and strings for kernels.** The kernel heap is in; next `rbis build` uses it to give kernel code growable
   lists and strings.
3. **Tasks.** A scheduler that switches on the timer, and `futex` waits and wakes. `[PASS] sched_futex`
4. **Files from the boot disk.** The in-memory filesystem is in; next Limine loads a ustar or `.rbicrate` archive
   and the kernel unpacks it into `/` at boot, then files get saved to a real disk (after step 5).
5. **Hardware.** PCI enumeration, then NVMe reading sector 0 of a disk. `[PASS] nvme_read`
6. **The long road.** Unix sockets and memfd, graphics through VirtIO-GPU and DRM/KMS, 32-bit compatibility, and
   the driver and binary compatibility layers in the RBI OS desktop spec.

## RBI OS distribution status

Done: the CachyOS-based live ISO builds in CI; the installer is CachyOS's current Calamares, set up for RBI OS when it
starts; every package it adds is checked to exist; and an installed RBI OS (installed the way the installer does it)
boots from its own disk on UEFI and BIOS to the RBiPlaneDE desktop. See [[RBI OS Distribution|RBI-OS-Distribution]].

Next:

- run the real Calamares installer in a virtual machine, by hand, before calling a release stable
- RBI OS's own name in `/etc/os-release` on installed systems (it says CachyOS: CachyOS's `filesystem` package writes it). The boot menu already says RBI OS
- a smaller ISO, so it fits in one download
- a separate `linux-rbios` desktop kernel, once it's packaged and tested
