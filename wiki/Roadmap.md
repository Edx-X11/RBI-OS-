# Roadmap

## Done

- **Boot:** Limine on UEFI and BIOS, a hybrid ISO, and Secure Boot signing with hash-pinned kernel and config
- **The screen:** an E_DX Rose framebuffer console with the 8x8 font, £ and ¬, mirrored to COM1
- **Interrupts and timer:** the interrupt table, kernel panics with the fault's name and address, the PIC, and the
  PIT at 100 Hz
- **Keyboard:** PS/2 with a ring buffer, UK and US layouts
- **Memory:** the physical page allocator, and the kernel heap (`kmalloc`, `kfree`, `krealloc`) with a self-test at
  boot
- **Shell:** the `rbi>` shell and its nine commands
- **Tests:** unit tests on Linux, and QEMU tests on BIOS and UEFI that type into the shell

## Next, for the RBI Kernel

Each step boots in QEMU and proves itself with a `[PASS]` check on the serial port before the next starts.

1. **User mode.** Our own GDT with user segments and a TSS, 4-level page tables, and an ELF loader. A small Ring 3
   program prints through the `syscall` instruction. `[PASS] usermode`
2. **Lists and strings for kernels.** The kernel heap is in; next `rbis build` uses it to give kernel code growable
   lists and strings.
3. **Tasks.** A scheduler that switches on the timer, and `futex` waits and wakes. `[PASS] sched_futex`
4. **Files.** A RAM disk from a ustar or `.rbicrate` archive loaded by Limine, and a small file layer over it.
5. **Hardware.** PCI enumeration, then NVMe reading sector 0 of a disk. `[PASS] nvme_read`
6. **The long road.** Unix sockets and memfd, graphics through VirtIO-GPU and DRM/KMS, 32-bit compatibility, and
   the driver and binary compatibility layers in the RBI OS desktop spec.

## RBI OS distribution status

The Arch-based live preview and RBI package repository exist. The CachyOS profile now contains the Rose Software Hub,
Calamares/Btrfs/Limine configuration, and snapshot support setup. Next: build the CachyOS ISO on Linux, boot the live
desktop on BIOS/UEFI, run the Calamares installer in disposable virtual machines, and fix issues found there. A
separate `linux-rbios` desktop kernel depends on publishing and validating that package. See
[[RBI OS Distribution|RBI-OS-Distribution]].
