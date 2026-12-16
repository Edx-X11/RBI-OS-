#!/bin/sh
# Installs what building and booting the image needs in CI: QEMU, OVMF (UEFI firmware), xorriso, and Limine's files
# in /tmp/limine-binary.
set -e
sudo apt-get update -qq > /dev/null
sudo apt-get install -y -qq --no-install-recommends qemu-system-x86 qemu-utils xorriso ovmf > /dev/null
curl -fsSL https://github.com/Limine-Bootloader/Limine/releases/latest/download/limine-binary.tar.gz | tar xz -C /tmp
make -s -C /tmp/limine-binary
