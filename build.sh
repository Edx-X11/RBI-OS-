#!/bin/sh
# Builds the RBI Kernel: build/rbi-kernel.elf, its boot disk build/disk.tar (the programs and files it unpacks into /),
# and build/rbi-kernel.iso, which holds both and boots on UEFI and BIOS through Limine.
#   sh build.sh                    build the image
#   sh build.sh --run              ...and boot it in QEMU (serial in this terminal)
#   sh build.sh --run --uefi       ...under UEFI firmware (OVMF)
#   sh build.sh --sign db.key db.crt   ready for Secure Boot
# Needs rbis (RBIScript) on PATH, or RBIS="java -jar path/to/rbis.jar"; Limine's files in ./limine-binary or
# $LIMINE_DIR; xorriso; and QEMU for --run.
set -e
cd "$(dirname "$0")"
mkdir -p build
# The programs in user/ and the files in disk/ go on the boot disk, build/disk.tar, which Limine loads with the kernel.
python3 tools/embed-programs.py "${RBIS:-rbis}" --disk build/disk.tar
${RBIS:-rbis} build kernel/main.rbis -o build/rbi-kernel.elf --iso --module build/disk.tar "$@"
