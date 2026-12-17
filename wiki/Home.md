# RBI OS

RBI OS is RBIndustries' operating system. This repository holds two parts of it:

- **The RBI Kernel** (`kernel/`): a kernel written in [RBIScript](https://script.etworks.xyz/) and compiled to
  machine code with `rbis build`. It starts through the Limine bootloader on UEFI and BIOS machines, draws an E_DX
  Rose screen, takes keyboard input and runs the `rbi>` shell. This part exists and is tested on every change.
- **The RBI OS distribution** (`iso/`, not started yet): a desktop operating system on CachyOS and Arch, with the
  linux-rbios kernel, the RBiPlaneDE desktop and E_DX's apps. It will boot the RBI Kernel as a diagnostics tool
  from its boot menu. See [[RBI OS Distribution|RBI-OS-Distribution]].

## What the RBI Kernel does today

| Part | What it does |
|---|---|
| Screen | Limine's framebuffer in E_DX Rose colours: the banner, an 8x8 font with £ and ¬, a console that scrolls. Everything is copied to the serial port too |
| Interrupts | A 256-entry interrupt table; CPU exceptions stop the kernel with the exception's name and address |
| Timer | The PIT, ticking 100 times a second |
| Keyboard | PS/2, UK layout by default with US as an option; shift, caps lock and arrows |
| Memory | A page allocator over Limine's memory map, in 4 KiB pages, and a kernel heap: `kmalloc` and `kfree` for any size |
| Shell | `help`, `about`, `mem`, `uptime`, `cpuinfo`, `echo`, `layout`, `clear`, `reboot` |

Everything is tested in QEMU, on BIOS and UEFI firmware, by a script that types into the shell. See [[Testing]].

## Pages

- [[Getting Started]]: download it, boot it in a virtual machine, or build it yourself
- [[Using the Shell]]: the commands and the keyboard layouts
- [[How It Works]]: from power-on to the prompt, part by part
- [[Writing Kernel Code]]: add a command or a driver, and test it
- [[Testing]]: unit tests on Linux, and QEMU tests that type into the shell
- [[Secure Boot]]: signing an image for a machine with Secure Boot on
- [[RBI OS Distribution|RBI-OS-Distribution]]: the CachyOS-based desktop OS this repo will also hold
- [[Roadmap]]: what's next, step by step
- [[FAQ]]

The website, [os.etworks.xyz](https://os.etworks.xyz/), shows the same pages.
