#!/usr/bin/env bash
# Runs iso/cachyos/configure-limine against a pretend installed system with a limine.conf the way CachyOS's
# installer writes it, and checks it adds the RBI OS name and the RBI Kernel once, keeping every CachyOS entry.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/../iso/cachyos/configure-limine"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
fail() { echo "✗ $*" >&2; exit 1; }

mkdir -p "$work/boot" "$work/usr/share/rbi-os"
printf 'pretend kernel' > "$work/usr/share/rbi-os/rbi-kernel.elf"
cat > "$work/boot/limine.conf" <<'CONF'
timeout: 5
default_entry: 2
remember_last_entry: yes

/+CachyOS
    comment: machine-id=0123456789abcdef0123456789abcdef order-priority=50
    //linux-cachyos
        protocol: linux
        path: boot():/0123456789abcdef0123456789abcdef/linux-cachyos/vmlinuz-linux-cachyos
        cmdline: quiet zswap.enabled=0 rw rootflags=subvol=/@ root=UUID=11111111-2222-3333-4444-555555555555
        module_path: boot():/0123456789abcdef0123456789abcdef/linux-cachyos/initramfs-linux-cachyos
    //Snapshots
CONF
before="$(cat "$work/boot/limine.conf")"
RBI_TEST_ROOT="$work" bash "$script" > "$work/out1"
RBI_TEST_ROOT="$work" bash "$script" > "$work/out2"
conf="$work/boot/limine.conf"

[ "$(head -1 "$conf")" = "interface_branding: RBI OS" ] || fail "the menu isn't named RBI OS"
[ "$(grep -c '^interface_branding:' "$conf")" = 1 ] || fail "the name was added twice"
[ "$(grep -c '^/RBI Kernel' "$conf")" = 1 ] || fail "the RBI Kernel entry isn't there exactly once"
grep -A3 '^/RBI Kernel' "$conf" | grep -q 'protocol: limine' || fail "the RBI Kernel entry isn't a Limine-protocol entry"
grep -A3 '^/RBI Kernel' "$conf" | grep -q 'path: boot():/rbi-kernel.elf' || fail "the RBI Kernel entry points elsewhere"
cmp -s "$work/usr/share/rbi-os/rbi-kernel.elf" "$work/boot/rbi-kernel.elf" || fail "the kernel wasn't copied next to limine.conf"
while IFS= read -r line; do
    grep -qxF -- "$line" "$conf" || fail "CachyOS's line was lost: $line"
done <<< "$before"
# the RBI Kernel comes after CachyOS's entries, so the default entry still boots RBI OS
[ "$(grep -n '^/+CachyOS' "$conf" | cut -d: -f1)" -lt "$(grep -n '^/RBI Kernel' "$conf" | cut -d: -f1)" ] || fail "the RBI Kernel came first"

# with another boot loader there's no limine.conf: nothing to do, and no error
rm "$conf"
RBI_TEST_ROOT="$work" bash "$script" | grep -q "nothing to do" || fail "it should do nothing without limine.conf"
echo "✓ configure-limine: names the menu RBI OS, adds the RBI Kernel once, keeps CachyOS's entries"
