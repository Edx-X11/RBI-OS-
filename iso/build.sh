#!/bin/bash
# Builds the RBI OS live ISO with archiso. Run as root on Arch Linux (CI runs it in a privileged
# archlinux container):
#
#   bash iso/build.sh [OUT_DIR]        default out/
#
# It starts from archiso's own "releng" profile (what the official Arch ISO is made from), so it
# keeps up with archiso, then lays RBI OS over it: the [rbi] package repository, KDE Plasma with
# RBiPlaneDE, RB-Term and RB-Files, a live user who logs straight in, RBI branding, and an
# "Install RBI OS" launcher.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
out="$(realpath -m "${1:-out}")"
work="${WORK_DIR:-/tmp/rbi-os-iso-work}"
profile="${PROFILE_DIR:-/tmp/rbi-os-iso-profile}"
version="${ISO_VERSION:-$(date -u +%Y.%m.%d)}"

pacman -Sy --noconfirm --needed archiso git >/dev/null

rm -rf "$profile" "$work"
cp -r /usr/share/archiso/configs/releng "$profile"

# --- packages: releng's live tools, plus the RBI OS desktop -------------------------------------
grep -v '^\s*#' "$here/packages.x86_64" | sed '/^\s*$/d' >> "$profile/packages.x86_64"
sort -u -o "$profile/packages.x86_64" "$profile/packages.x86_64"

# --- the [rbi] repository, for building and inside the live system ------------------------------
rbi_repo='
[rbi]
SigLevel = Optional TrustAll
Server = https://github.com/Edx-X11/rbi-packages/releases/download/repo
'
printf '%s' "$rbi_repo" >> "$profile/pacman.conf"
mkdir -p "$profile/airootfs/etc"
cp /etc/pacman.conf "$profile/airootfs/etc/pacman.conf"
grep -q '^\[rbi\]' "$profile/airootfs/etc/pacman.conf" || printf '%s' "$rbi_repo" >> "$profile/airootfs/etc/pacman.conf"

# --- releng's console-only setup goes: no root autologin on tty1, NetworkManager instead of networkd and iwd
rm -rf "$profile/airootfs/etc/systemd/system/getty@tty1.service.d"
rm -f "$profile/airootfs/etc/systemd/system/multi-user.target.wants/"{systemd-networkd.service,systemd-resolved.service,iwd.service}
rm -f "$profile/airootfs/etc/systemd/system/sockets.target.wants/systemd-networkd.socket"
rm -f "$profile/airootfs/etc/systemd/system/network-online.target.wants/systemd-networkd-wait-online.service"
rm -f "$profile/airootfs/etc/systemd/system/systemd-networkd-wait-online.service.d/"*.conf 2>/dev/null || true
rm -rf "$profile/airootfs/etc/systemd/network"

# --- RBI OS on top -------------------------------------------------------------------------------
cp -a "$here/airootfs/." "$profile/airootfs/"
# E_DX's install script, as it is today, for "Install RBI OS"
git clone -q --depth 1 https://github.com/Edx-X11/E_DX-s-Arch-install-Script "$profile/airootfs/opt/edx-install"
rm -rf "$profile/airootfs/opt/edx-install/.git"

ln -sf /usr/lib/systemd/system/sddm.service "$profile/airootfs/etc/systemd/system/display-manager.service"
ln -sf /usr/lib/systemd/system/graphical.target "$profile/airootfs/etc/systemd/system/default.target"
ln -sf /usr/lib/systemd/system/NetworkManager.service "$profile/airootfs/etc/systemd/system/multi-user.target.wants/NetworkManager.service"
ln -sf /etc/systemd/system/rbi-live.service "$profile/airootfs/etc/systemd/system/multi-user.target.wants/rbi-live.service"
mkdir -p "$profile/airootfs/etc/systemd/system/graphical.target.wants"
ln -sf /etc/systemd/system/rbi-live-ready.service "$profile/airootfs/etc/systemd/system/graphical.target.wants/rbi-live-ready.service"

# --- the ISO's name, and RBI OS in the boot menus ------------------------------------------------
sed -i \
  -e "s/^iso_name=.*/iso_name=\"rbi-os\"/" \
  -e "s/^iso_label=.*/iso_label=\"RBI_OS_$(date -u +%Y%m)\"/" \
  -e "s/^iso_publisher=.*/iso_publisher=\"RBIndustries <https:\/\/os.etworks.xyz>\"/" \
  -e "s/^iso_application=.*/iso_application=\"RBI OS live\"/" \
  -e "s/^iso_version=.*/iso_version=\"$version\"/" \
  "$profile/profiledef.sh"
cat >> "$profile/profiledef.sh" <<'PERMS'
file_permissions+=(
  ["/etc/sudoers.d/rbi-live"]="0:0:440"
  ["/usr/local/bin/install-rbi-os"]="0:0:755"
  ["/usr/local/bin/rbi-live-setup"]="0:0:755"
  ["/etc/shadow"]="0:0:400"
  ["/etc/gshadow"]="0:0:400"
)
PERMS
# Boot entries: the name, and the kernel's messages on the serial port too (the boot test reads them)
for d in "$profile/syslinux" "$profile/efiboot" "$profile/grub"; do
  [ -d "$d" ] || continue
  grep -rlI . "$d" | while read -r f; do
    sed -i -e 's/Arch Linux install medium/RBI OS live/g' -e 's/Arch Linux/RBI OS/g' \
           -e 's/\(archisosearchuuid=%ARCHISO_UUID%\)/\1 console=ttyS0,115200 console=tty0/' "$f"
  done
done

mkdir -p "$out"
mkarchiso -v -r -w "$work" -o "$out" "$profile"
ls -la "$out"
