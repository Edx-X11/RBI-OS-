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
if grep -q 'rbi-disk.tar' "$conf"; then fail "a boot disk was listed though the package shipped none"; fi
cmp -s "$work/usr/share/rbi-os/rbi-kernel.elf" "$work/boot/rbi-kernel.elf" || fail "the kernel wasn't copied next to limine.conf"
[ "$(grep -c '^/+RBI OS$' "$conf")" = 1 ] || fail "the installed system's entries aren't under the RBI OS name"
grep -q '^/+CachyOS' "$conf" && fail "the CachyOS name is still on the menu"
while IFS= read -r line; do
    [ "$line" = "/+CachyOS" ] && continue
    grep -qxF -- "$line" "$conf" || fail "CachyOS's line was lost: $line"
done <<< "$before"
# the RBI Kernel comes after the system's entries, so the default entry still boots RBI OS
[ "$(grep -n '^/+RBI OS' "$conf" | cut -d: -f1)" -lt "$(grep -n '^/RBI Kernel' "$conf" | cut -d: -f1)" ] || fail "the RBI Kernel came first"

# with another boot loader there's no limine.conf: nothing to do, and no error
rm "$conf"
RBI_TEST_ROOT="$work" bash "$script" | grep -q "nothing to do" || fail "it should do nothing without limine.conf"

# when the package ships the kernel's boot disk too, the entry loads it as a module
printf '%s\n' "$before" > "$conf"
printf 'pretend archive' > "$work/usr/share/rbi-os/rbi-disk.tar"
RBI_TEST_ROOT="$work" bash "$script" > /dev/null
RBI_TEST_ROOT="$work" bash "$script" > /dev/null
[ "$(grep -c 'module_path: boot():/rbi-disk.tar' "$conf")" = 1 ] || fail "the boot disk isn't listed exactly once"
[ "$(tail -1 "$conf")" = "    module_path: boot():/rbi-disk.tar" ] || fail "the boot disk isn't under the RBI Kernel entry"
cmp -s "$work/usr/share/rbi-os/rbi-disk.tar" "$work/boot/rbi-disk.tar" || fail "the boot disk wasn't copied next to limine.conf"
echo "✓ configure-limine: names the menu and the system's entries RBI OS, adds the RBI Kernel once (with its boot disk when there is one), keeps every other line"
