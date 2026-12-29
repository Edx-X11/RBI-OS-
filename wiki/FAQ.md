# FAQ

**Is RBI OS something I can install?**
The CachyOS-based distribution and Calamares profile are in development, but the CachyOS image has not passed its
Linux-host build and installer VM checks yet. The separately published Arch live preview can be tried today. The
freestanding RBI Kernel boots in a virtual machine and does not install anything or touch your disks.

**What's the difference between RBI OS and the RBI Kernel?**
RBI OS is the whole desktop operating system, built on CachyOS with the CachyOS Linux kernel as its current desktop
kernel. The planned `linux-rbios` package is not published yet. The RBI Kernel is a
separate, much smaller kernel written in RBIScript. RBI OS will include it as a diagnostics tool in its boot menu.

**Why write a kernel in a scripting language?**
RBIScript has a second life as a systems language: `rbis build` compiles a subset of it (numbers, pointers, structs,
`match`, inline assembly, interrupts) straight to machine code, with no runtime underneath. The RBI Kernel is where
that gets tested for real.

**Does it run on real hardware?**
It's built to, as an image that boots from a USB stick on UEFI and BIOS PCs, but so far it's only tested in virtual
machines. It needs a PS/2 keyboard, or USB legacy support in the firmware.

**Can it run Linux or Windows programs?**
No. It has no user programs, files or drivers beyond the keyboard, timer and screen yet. Running other systems'
programs is on the long road in the [[Roadmap]].

**Does it use Linux's code?**
No. The RBI Kernel is BSD 2-Clause, the licence FreeBSD uses. Code from FreeBSD and other BSD- or MIT-licensed
projects may be ported in with its copyright notice kept. Linux is GPL, so its code is never copied in: only its
ideas, designs and documented interfaces (system call numbers, file formats) are used.

**The screen stays black, or the keyboard does nothing.**
The kernel needs a 32-bit framebuffer: QEMU, VirtualBox and most PCs give one. Without it, everything still goes to
the serial port (`-serial stdio` in QEMU). For the keyboard, click into the QEMU window first; on a real PC, turn on
"USB legacy support" in the firmware.

**Where do I report a problem?**
[Open an issue](https://github.com/Edx-X11/RBI-OS-/issues) with what you did and what the screen or serial port
showed.
