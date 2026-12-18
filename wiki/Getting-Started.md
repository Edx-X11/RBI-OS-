# Getting Started

This repository has two ways to try RBI OS: the freestanding RBI Kernel in a virtual machine, and an in-development CachyOS-based desktop profile. The kernel path below is the one with existing QEMU BIOS/UEFI boot checks.

## Build the CachyOS desktop image

On an Arch or CachyOS build host, validate the profile first. This check does not need root, network access, or `mkarchiso`:

```sh
bash iso/build-cachyos.sh --validate
```

To build the ISO, install `archiso`, `git`, `curl`, Java 21, `shellcheck`, and the CachyOS image dependencies, then run:

```sh
sudo bash iso/build-cachyos.sh out-cachyos
```

The profile layers RBI branding, RBiPlaneDE packages, the Software Hub, and Calamares configuration over the pinned CachyOS desktop image. Calamares defaults automatic disk formatting to Btrfs and Limine, with Snapper snapshot support. The CachyOS ISO and installed-system boot need Linux-host UEFI and BIOS VM checks before this should be used as a production installer. See [[RBI OS Distribution|RBI-OS-Distribution]] for the package sources and boot-entry details.

## Try the RBI Kernel

The quickest verified path to meet the RBI Kernel is in a virtual machine: download one file, run one command, and you're at
the `rbi>` prompt. Nothing on your computer changes.

## 1. Download the image

Get `rbi-kernel.iso` from the [latest release](https://github.com/Edx-X11/RBI-OS-/releases/latest). It's a few
megabytes, and it boots on both UEFI and BIOS. The release also has `SHA256SUMS`, if you want to check the
download:

```sh
sha256sum -c SHA256SUMS --ignore-missing
```

## 2. Install QEMU

QEMU is a free virtual machine. Install it for your system:

```sh
# Arch
sudo pacman -S qemu-full edk2-ovmf

# Debian, Ubuntu, Mint
sudo apt install qemu-system-x86 ovmf

# Fedora
sudo dnf install qemu-system-x86 edk2-ovmf

# macOS (with Homebrew)
brew install qemu
```

On Windows, use the installer from [qemu.org](https://www.qemu.org/download/#windows).

## 3. Boot it

From the folder you downloaded the ISO to:

```sh
qemu-system-x86_64 -M q35 -m 256M -cdrom rbi-kernel.iso -serial stdio
```

A window opens with the RBI Kernel banner, and a few `[ ok ]` lines show each part starting, then the `rbi>`
prompt. The terminal shows the same text through the serial port.

That boots with BIOS firmware. To boot with UEFI firmware instead, add your system's firmware to the same command:

```sh
# Arch
-bios /usr/share/edk2/x64/OVMF.4m.fd

# Debian, Ubuntu, Mint
-bios /usr/share/ovmf/OVMF.fd

# Fedora
-drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/ovmf/OVMF_CODE.fd

# macOS
-drive if=pflash,format=raw,readonly=on,file=$(brew --prefix qemu)/share/qemu/edk2-x86_64-code.fd

# Windows
-drive if=pflash,format=raw,readonly=on,file="C:\Program Files\qemu\share\edk2-x86_64-code.fd"
```

Prefer VirtualBox or VMware? Make a new virtual machine of type "Other" (64-bit) with 256 MB of memory, and attach
`rbi-kernel.iso` as its CD drive. Turn on EFI in its settings to try UEFI.

## 4. Try the shell

Click into the window so it gets your keys, then try these:

```text
rbi> help
rbi> mem
rbi> cpuinfo
rbi> uptime
rbi> echo Hello from RBI OS £
rbi> layout us
rbi> clear
```

The keyboard starts on the UK layout; `layout us` switches. [[Using the Shell]] has every command and key.

To leave, close the QEMU window, or press Ctrl+C in the terminal.

## On a real PC

The ISO is a hybrid image, made to boot from a USB stick on UEFI and BIOS PCs. So far it's only tested in virtual
machines, so try real hardware with that in mind.

1. Write the ISO to a USB stick with Ventoy, Fedora Media Writer or `dd`. `dd` overwrites the whole device you name,
   so check it's the stick.
2. Start the PC and pick the stick in its boot menu (often F12, F11, F8 or Esc).
3. You need a PS/2 keyboard, or a USB keyboard with "USB legacy support" turned on in the firmware settings.
4. If Secure Boot is on, the PC won't start it until the image is signed with a key it trusts: see [[Secure Boot]].

Nothing on the PC's disks is touched. The RBI Kernel has no disk drivers yet.

## Build it yourself

You need [RBIScript](https://script.etworks.xyz/getting-started.html) (`rbis`), Git, `xorriso` (to make the
image) and QEMU (to run it):

```sh
git clone https://github.com/Edx-X11/RBI-OS-
cd RBI-OS-
curl -fL https://github.com/Limine-Bootloader/Limine/releases/latest/download/limine-binary.tar.gz | tar xz
make -C limine-binary
sh build.sh --run
```

`sh build.sh --run` builds `build/rbi-kernel.iso` and boots it on BIOS. `sh build.sh --run --uefi` boots it under
UEFI firmware, and `--asm` also keeps the assembly that RBIScript made (`build/rbi-kernel.elf.s`).

`xorriso` is `libisoburn` on Arch, `xorriso` on Debian, Ubuntu and Fedora, and `brew install xorriso` on macOS.

Before changing anything, run the unit tests ([[Testing]] explains them):

```sh
sh tests/run_unit.sh path/to/rbis.jar
```

Then [[Writing Kernel Code]] walks through adding your first command.
