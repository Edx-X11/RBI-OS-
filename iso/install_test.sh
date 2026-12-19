#!/usr/bin/env bash
# Installs RBI OS onto a disk image the way the RBI OS installer does, so CI can boot what a person would get.
#
#   sudo bash iso/install_test.sh CACHYOS_CALAMARES_DIR OUT.img
#
# Run as root on Arch, with CachyOS's and the RBI repositories in /etc/pacman.conf and their keys trusted
# (.github/workflows/iso-cachyos.yml sets that up), and arch-install-scripts, gptfdisk, dosfstools,
# btrfs-progs and python-yaml installed. CACHYOS_CALAMARES_DIR is a checkout of CachyOS's installer, for its
# package lists.
#
# What it does, in the installer's order:
#   1. GPT: a 1 MiB BIOS boot partition, a 1 GiB EFI system partition mounted at /boot (Limine's layout in CachyOS's installer), and Btrfs
#      with CachyOS's subvolumes (@, @home, @root, @srv, @cache, @tmp, @log)
#   2. CachyOS's base packages and every package group ticked by default, Plasma, and the RBI OS desktop group,
#      exactly the list tests/install_packages.py prints (the same list CI resolves before building the ISO)
#   3. a person: the user rbi, logged straight in by SDDM (for the test only: a real install asks)
#   4. Limine as CachyOS's installer sets it up (/etc/default/limine, limine-install, the entries from
#      limine-entry-tool), for UEFI and BIOS both
#   5. RBI OS's own install step (iso/cachyos/configure-limine): the RBI OS name and the RBI Kernel entry
# and, for the boot test only, the kernel's console on the serial port and two lines there when it's up.
# It doesn't run Calamares itself, which needs someone to click through it.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
calamares="${1:?usage: install_test.sh CACHYOS_CALAMARES_DIR OUT.img}"
img="${2:?usage: install_test.sh CACHYOS_CALAMARES_DIR OUT.img}"
mnt="$(mktemp -d)"
loop=""
cleanup() {
    set +e
    if mountpoint -q "$mnt"; then umount -R "$mnt"; fi
    if [ -n "$loop" ]; then losetup -d "$loop"; fi
    rmdir "$mnt"
}
trap cleanup EXIT
say() { printf '\n==> %s\n' "$*"; }

say "1. Partitions"
rm -f "$img"
truncate -s 32G "$img"
# (a 1 MiB BIOS boot partition too, so the same disk also boots on BIOS: Limine keeps its BIOS stage there)
sgdisk -Z -n 1:0:+1M -t 1:ef02 -c 1:"BIOS boot" -n 2:0:+1G -t 2:ef00 -c 2:"EFI system" \
    -n 3:0:0 -t 3:8304 -c 3:"RBI OS" "$img" >/dev/null
loop="$(losetup -fP --show "$img")"
for _ in $(seq 20); do [ -b "${loop}p3" ] && break; sleep 0.5; done
# a container's /dev may not get the partition nodes on its own
if [ ! -b "${loop}p3" ]; then
    for n in 1 2 3; do
        mm="$(cat "/sys/class/block/$(basename "$loop")p$n/dev")"
        mknod "${loop}p$n" b "${mm%%:*}" "${mm##*:}"
    done
fi
mkfs.fat -F 32 -n RBIOS-ESP "${loop}p2" >/dev/null
mkfs.btrfs -q -f -L rbi-os "${loop}p3"
mount "${loop}p3" "$mnt"
for sv in @ @home @root @srv @cache @tmp @log; do btrfs -q subvolume create "$mnt/$sv"; done
umount "$mnt"
opts=noatime,compress=zstd
mount -o "subvol=/@,$opts" "${loop}p3" "$mnt"
for pair in home:@home root:@root srv:@srv var/cache:@cache var/tmp:@tmp var/log:@log; do
    mkdir -p "$mnt/${pair%%:*}"
    mount -o "subvol=/${pair##*:},$opts" "${loop}p3" "$mnt/${pair%%:*}"
done
mkdir -p "$mnt/boot"
mount "${loop}p2" "$mnt/boot"
root_uuid="$(blkid -s UUID -o value "${loop}p3")"
[ -n "$root_uuid" ] || { echo "no UUID for the Btrfs partition" >&2; exit 1; }

say "2. Packages"
pkgs="$(python3 "$here/../tests/install_packages.py" "$calamares/src/modules/netinstall/netinstall.yaml" \
    --base "$calamares/src/modules/pacstrap/pacstrap.conf")"
echo "$(wc -w <<< "$pkgs") packages and their dependencies"
# The installer sets up Limine after the packages, so its hook has nothing to write to yet: tell it where.
mkdir -p "$mnt/etc/default"
printf 'ESP_PATH="/boot"\n' > "$mnt/etc/default/limine"
# shellcheck disable=SC2086
pacstrap -K "$mnt" $pkgs > "$img.pacstrap.log" 2>&1 || { tail -40 "$img.pacstrap.log"; exit 1; }
tail -3 "$img.pacstrap.log"
grep -E '^(error|warning: .*failed)' "$img.pacstrap.log" || true
cp /etc/pacman.conf "$mnt/etc/pacman.conf"
# By UUID, as the installer writes it. (genfstab, in a container, sees the computer's swap and the loop device's
# names, which the installed system won't have.)
esp_uuid="$(blkid -s UUID -o value "${loop}p2")"
{
    echo "# RBI OS: Btrfs subvolumes on UUID=$root_uuid, the EFI system partition at /boot"
    for pair in /:@ /home:@home /root:@root /srv:@srv /var/cache:@cache /var/tmp:@tmp /var/log:@log; do
        printf 'UUID=%s  %-11s btrfs  subvol=/%s,%s  0 0\n' "$root_uuid" "${pair%%:*}" "${pair##*:}" "$opts"
    done
    printf 'UUID=%s  /boot       vfat   umask=0077  0 2\n' "$esp_uuid"
} >> "$mnt/etc/fstab"
grep -v '^#' "$mnt/etc/fstab" | grep .

say "3. Settings and a person"
echo rbi-os > "$mnt/etc/hostname"
echo 'LANG=en_GB.UTF-8' > "$mnt/etc/locale.conf"
sed -i 's/^#\(en_GB.UTF-8\)/\1/' "$mnt/etc/locale.gen"
arch-chroot "$mnt" locale-gen >/dev/null
ln -sf /usr/share/zoneinfo/Europe/London "$mnt/etc/localtime"
arch-chroot "$mnt" useradd -m -G wheel -s /bin/bash rbi
arch-chroot "$mnt" passwd -d rbi >/dev/null
mkdir -p "$mnt/etc/sddm.conf.d"
printf '[Autologin]\nUser=rbi\nSession=plasma\n' > "$mnt/etc/sddm.conf.d/zz-install-test.conf"
arch-chroot "$mnt" systemctl enable sddm NetworkManager >/dev/null
# for the boot test: two lines on the serial port
cat > "$mnt/etc/systemd/system/rbi-install-test.service" <<'UNIT'
[Unit]
Description=RBI OS install test: say on the serial port that the system is up
After=multi-user.target
[Service]
Type=oneshot
ExecStart=/bin/sh -c 'printf "RBI OS installed: the system is up\\n" > /dev/ttyS0'
ExecStart=/bin/sh -c 'for i in $(seq 60); do systemctl is-active --quiet display-manager && break; sleep 2; done; sleep 5; systemctl is-active --quiet display-manager && printf "RBI OS installed: the desktop is starting\\n" > /dev/ttyS0 || true'
[Install]
WantedBy=multi-user.target
UNIT
arch-chroot "$mnt" systemctl enable rbi-install-test >/dev/null
# the image is made in a container: let the initramfs carry every disk and graphics driver, not only the
# ones this computer has
sed -i 's/^\(HOOKS=.*\) autodetect /\1 /' "$mnt/etc/mkinitcpio.conf"

say "4. Limine, as CachyOS's installer sets it up"
cat > "$mnt/etc/default/limine" <<CONF
ESP_PATH="/boot"
KERNEL_CMDLINE[default]+="root=UUID=$root_uuid rw rootflags=subvol=/@ nowatchdog console=tty0 console=ttyS0,115200"
BOOT_ORDER="*, *lts, *fallback, Snapshots"
CONF
arch-chroot "$mnt" limine-install --skip-uefi --fallback
arch-chroot "$mnt" mkinitcpio -P > "$img.mkinitcpio.log" 2>&1 || { tail -30 "$img.mkinitcpio.log"; exit 1; }
if arch-chroot "$mnt" sh -c 'command -v limine-update' >/dev/null; then arch-chroot "$mnt" limine-update; fi
install -D -m 0644 "$mnt/usr/share/limine/limine-bios.sys" "$mnt/boot/limine-bios.sys"
arch-chroot "$mnt" limine bios-install "$loop"
test -f "$mnt/boot/EFI/BOOT/BOOTX64.EFI" || { echo "no UEFI loader in the ESP" >&2; exit 1; }

say "5. RBI OS's own step"
install -D -m 0644 "${RBI_KERNEL_ELF:?set RBI_KERNEL_ELF to the RBI Kernel image}" "$mnt/usr/share/rbi-os/rbi-kernel.elf"
install -D -m 0755 "$here/cachyos/configure-limine" "$mnt/usr/local/bin/rbi-configure-limine"
arch-chroot "$mnt" /usr/local/bin/rbi-configure-limine

say "A kernel update after install (limine-update, as the kernel's pacman hook runs it)"
entries_before="$(grep -c '^ *//' "$mnt/boot/limine.conf")"
if arch-chroot "$mnt" sh -c 'command -v limine-update' >/dev/null; then
    arch-chroot "$mnt" limine-update > "$img.limine-update.log" 2>&1 || { tail -20 "$img.limine-update.log"; exit 1; }
fi
grep -q '^/+CachyOS' "$mnt/boot/limine.conf" && { echo "limine-update put the CachyOS name back" >&2; exit 1; }
[ "$(grep -c '^ *//' "$mnt/boot/limine.conf")" = "$entries_before" ] || { echo "limine-update changed the kernel entries ($entries_before before)" >&2; exit 1; }
grep -q '^/RBI Kernel' "$mnt/boot/limine.conf" || { echo "limine-update dropped the RBI Kernel" >&2; exit 1; }
echo "ok   after an update the menu still says RBI OS, with the same kernels and the RBI Kernel"

say "The boot menu"
cat "$mnt/boot/limine.conf"
grep -q '^interface_branding: RBI OS' "$mnt/boot/limine.conf"
grep -q '^/RBI Kernel' "$mnt/boot/limine.conf"
grep -q 'kernel-id=linux-cachyos' "$mnt/boot/limine.conf"
echo "ok   Limine boots linux-cachyos and the RBI Kernel, under the RBI OS name"
arch-chroot "$mnt" pacman -Q rbi-desktop rbi-os-settings rbiplanede rb-files rb-term sddm limine linux-cachyos
echo "os-release: $(grep '^PRETTY_NAME=' "$mnt/etc/os-release") (from $(arch-chroot "$mnt" pacman -Qqo /usr/lib/os-release 2>/dev/null || echo '?'))"
grep -m1 '^/' "$mnt/boot/limine.conf" | sed 's/^/first menu entry: /'
grep -q '^/+RBI OS$' "$mnt/boot/limine.conf"
df -h "$mnt" | tail -1
sync
