#!/bin/sh
# Builds the RBI Kernel: build/rbi-kernel.elf, and build/rbi-kernel.iso that boots on UEFI and BIOS through Limine.
#   sh build.sh                    build the image
#   sh build.sh --run              ...and boot it in QEMU (serial in this terminal)
#   sh build.sh --run --uefi       ...under UEFI firmware (OVMF)
#   sh build.sh --sign db.key db.crt   ready for Secure Boot
# Needs rbis (RBIScript) on PATH, or RBIS="java -jar path/to/rbis.jar"; Limine's files in ./limine-binary or
# $LIMINE_DIR; xorriso; and QEMU for --run.
set -e
cd "$(dirname "$0")"
mkdir -p build
python3 tools/embed-programs.py "${RBIS:-rbis}"     # the programs in user/, for /bin
${RBIS:-rbis} build kernel/main.rbis -o build/rbi-kernel.elf --iso "$@"
