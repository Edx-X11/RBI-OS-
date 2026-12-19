#!/usr/bin/env bash
# Build an RBI OS live image on the upstream CachyOS desktop profile.
# Run as root on Arch or CachyOS, after installing archiso, git, squashfs-tools, and grub:
#
#   sudo bash iso/build-cachyos.sh [OUT_DIR]
#
# CACHYOS_REF pins the upstream profile. Update the default deliberately when validating a new revision.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mode=build
out_arg=""
for arg in "$@"; do
    case "$arg" in
        --validate) mode=validate ;;
        --dry-run) mode=dry-run ;;
        --*) echo "Unknown option: $arg" >&2; exit 2 ;;
        *) if [ -n "$out_arg" ]; then echo "Only one output directory may be given." >&2; exit 2; fi; out_arg="$arg" ;;
    esac
done
out="$(realpath -m "${out_arg:-$here/out-cachyos}")"
ref="${CACHYOS_REF:-03b8f5ea37907f2cd9b1752d83e1d26b5358684f}"
calamares_ref="${CACHYOS_CALAMARES_REF:-2462d7a6124a1989d0d9747f67a0e97376e18f3d}"
version="${ISO_VERSION:-$(date -u +%Y.%m.%d)}"

validate() {
    local scripts=("$here/build-cachyos.sh" "$here/cachyos/configure-limine" "$here/cachyos/install-rbi-os" "$here/../software-hub/build.sh")
    bash -n "${scripts[@]}"
    if command -v shellcheck >/dev/null; then shellcheck "${scripts[@]}"; else echo "shellcheck not installed; bash syntax checks passed." >&2; fi
    for file in "$here/cachyos/branding/rbi-os/branding.desc" "$here/cachyos/branding/rbi-os/stylesheet.qss" \
    "$here/cachyos/limine.conf" "$here/cachyos/packages.x86_64" "$here/cachyos/configure-limine" \
        "$here/cachyos/partition.conf" "$here/cachyos/mount.conf" "$here/cachyos/bootloader.conf" \
        "$here/cachyos/install-rbi-os" "$here/cachyos/install-rbi-os.desktop"; do
        [ -s "$file" ] || { echo "Missing required CachyOS profile file: $file" >&2; exit 1; }
    done
    for package in rbi-desktop rbi-kernel sddm jre-openjdk shelly flatpak snapd limine snapper limine-snapper-sync btrfs-progs snap-pac; do
        grep -Eq "^[[:space:]]*$package([[:space:]]|$)" "$here/cachyos/packages.x86_64" || { echo "Missing package in RBI profile list: $package" >&2; exit 1; }
    done
    grep -q '^/RBI OS (linux-cachyos)$' "$here/cachyos/limine.conf"
    grep -q '^/RBI Kernel 0.1.5 (Bare-Metal RBIScript Shell)$' "$here/cachyos/limine.conf"
    grep -q 'protocol: limine' "$here/cachyos/limine.conf"
    javac --release 21 -encoding UTF-8 -d "${TMPDIR:-/tmp}/rbi-hub-validate-$$" "$here/../software-hub"/src/*.java
    rm -rf -- "${TMPDIR:-/tmp}/rbi-hub-validate-$$"
    echo "CachyOS profile validation passed (no root, network, or mkarchiso required)."
}

if [ "$mode" = validate ]; then validate; exit 0; fi
if [ "$mode" = dry-run ]; then
    validate
    printf 'Would build CachyOS ref %s with Calamares ref %s into %s\n' "$ref" "$calamares_ref" "$out"
    exit 0
fi

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this script as root (archiso needs root)." >&2
    exit 1
fi
for tool in git realpath mkarchiso javac jar; do
    command -v "$tool" >/dev/null || { echo "Missing build tool: $tool" >&2; exit 1; }
done

work="$(mktemp -d "${TMPDIR:-/tmp}/rbi-os-cachyos.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT
source_dir="$work/CachyOS-Live-ISO"
git clone -q --no-checkout https://github.com/CachyOS/CachyOS-Live-ISO.git "$source_dir"
git -C "$source_dir" checkout -q --detach "$ref"
profile="$source_dir/archiso"

# CachyOS's build script points the display manager at Plasma Login; RBI OS logs the live user in with SDDM
# (its RBI autologin config is in /etc/sddm.conf.d), so point it there instead, and say RBI OS in the welcome text.
sed -i 's|/usr/lib/systemd/system/plasmalogin.service|/usr/lib/systemd/system/sddm.service|' "$source_dir/util-iso.sh"
grep -q 'system/sddm.service' "$source_dir/util-iso.sh" || { echo "CachyOS's util-iso.sh changed: the display manager link wasn't found" >&2; exit 1; }
python3 - "$source_dir/util-iso.sh" <<'MOTD'
import re, sys
p = sys.argv[1]
s = open(p).read()
motd = """This is the RBI OS live system: KDE Plasma with RBiPlaneDE and the RBI apps, built on CachyOS
(https://cachyos.org) and Arch Linux.

Install RBI OS from the icon on the desktop. The installer is CachyOS's Calamares, in E_DX Rose.

RBI OS: https://os.etworks.xyz    Sources: https://github.com/Edx-X11/RBI-OS-
"""
s, n = re.subn(r"(cat << 'EOF' > \$\{src_dir\}/archiso/airootfs/etc/motd\n).*?(\nEOF)", lambda m: m.group(1) + motd.rstrip("\n") + m.group(2), s, count=1, flags=re.S)
if n != 1:
    sys.exit("CachyOS's util-iso.sh changed: the motd wasn't found")
open(p, "w").write(s)
MOTD

# Keep CachyOS's supported online installation sequence, with RBI OS branding and the Rose visual theme.
calamares_source="$work/cachyos-calamares"
git clone -q --no-checkout https://github.com/CachyOS/cachyos-calamares.git "$calamares_source"
git -C "$calamares_source" checkout -q --detach "$calamares_ref"
mkdir -p "$profile/airootfs/etc/rbi-os/calamares/modules" \
    "$profile/airootfs/etc/calamares/modules" \
    "$profile/airootfs/etc" \
    "$profile/airootfs/usr/share/calamares/branding/rbi-os" \
    "$profile/airootfs/usr/share/pixmaps" \
    "$profile/airootfs/usr/share/rbi-os/software-hub" \
    "$profile/airootfs/usr/share/rbi-os" \
    "$profile/airootfs/usr/share/applications" \
    "$profile/airootfs/home/liveuser/Desktop"
sed 's/branding: cachyos$/branding: rbi-os/' "$calamares_source/settings_online.conf" \
    > "$profile/airootfs/etc/rbi-os/calamares/settings_online.conf"
# Install Limine as the default boot manager and place the boot-entry post-step immediately after it.
settings="$profile/airootfs/etc/rbi-os/calamares/settings_online.conf"
sed -i '/^sequence:/i\- id: rbi-boot-entries\n  module: shellprocess\n  config: shellprocess-rbi-boot-entries.conf\n' "$settings"
sed -i '/^[[:space:]]*- packagechooser@bootloader$/d' "$settings"
sed -i '/^[[:space:]]*- umount$/i\  - shellprocess@rbi-boot-entries' "$settings"
grep -q 'shellprocess@rbi-boot-entries' "$settings" || { echo "Could not configure the RBI Limine post-step" >&2; exit 1; }
for module in partition/partition.conf mount/mount.conf bootloader/bootloader.conf; do
    cp "$calamares_source/src/modules/$module" "$profile/airootfs/etc/calamares/modules/$(basename "$module")"
done
sed -i 's/^defaultFileSystemType:.*/defaultFileSystemType: "btrfs"/' "$profile/airootfs/etc/calamares/modules/partition.conf"
sed -i 's/^efiBootLoaderVar:.*/efiBootLoaderVar: ""/; s/^efiBootLoader:.*/efiBootLoader: "limine"/' "$profile/airootfs/etc/calamares/modules/bootloader.conf"
grep -q 'efiBootLoader: "limine"' "$profile/airootfs/etc/calamares/modules/bootloader.conf" || { echo "Limine is not configured as Calamares default" >&2; exit 1; }
# Use a pinned local package-selection manifest so the installed desktop is RBI OS,
# while retaining CachyOS kernel, hardware, and driver selections.
netinstall_source="$calamares_source/src/modules/netinstall/netinstall.yaml"
netinstall_target="$profile/airootfs/etc/calamares/modules/netinstall.yaml"
netinstall_conf="$profile/airootfs/etc/calamares/modules/netinstall.conf"
shellprocess_source="$calamares_source/src/modules/shellprocess/shellprocess-before-online.conf"
shellprocess_conf="$profile/airootfs/etc/calamares/modules/shellprocess-before-online.conf"
test -f "$netinstall_source" || { echo "Missing CachyOS netinstall package list: $netinstall_source" >&2; exit 1; }
cp "$netinstall_source" "$netinstall_target"
sed -i \
    -e '/^[[:space:]]*- cachyos-packageinstaller$/d' \
    -e '/^[[:space:]]*- plasma-login-manager$/d' \
    "$netinstall_target"
cat >> "$netinstall_target" <<'GROUPS'
- name: "RBI OS desktop"
  description: "RBiPlaneDE, RB-Term, RB-Files, RBIScript and RBI applications"
  hidden: false
  selected: true
  critical: true
  packages:
     - rbi-desktop
     - rbi-kernel
     - sddm
     - jre-openjdk
     - shelly
     - flatpak
     - snapd
     - limine
     - snapper
     - limine-snapper-sync
     - limine-mkinitcpio-hook
     - cachyos-snapper-support
     - btrfs-progs
     - snap-pac
GROUPS
if [ -f "$calamares_source/src/modules/netinstall/netinstall.conf" ]; then
    cp "$calamares_source/src/modules/netinstall/netinstall.conf" "$netinstall_conf"
fi
if [ ! -f "$netinstall_conf" ] || ! grep -q '^groupsUrl:' "$netinstall_conf"; then
    echo "CachyOS Calamares netinstall.conf has no groupsUrl setting; update the RBI overlay." >&2
    exit 1
fi
sed -i 's|^groupsUrl:.*|groupsUrl: file:///etc/calamares/modules/netinstall.yaml|' "$netinstall_conf"
cp "$netinstall_target" "$profile/airootfs/etc/rbi-os/calamares/modules/netinstall.yaml"
cp "$netinstall_conf" "$profile/airootfs/etc/rbi-os/calamares/modules/netinstall.conf"
test -f "$shellprocess_source" || { echo "Missing CachyOS before-online shellprocess config: $shellprocess_source" >&2; exit 1; }
cp "$shellprocess_source" "$shellprocess_conf"
cat >> "$shellprocess_conf" <<'RBI_HUB'
    - command: "install -D -m 644 /usr/share/rbi-os/software-hub/software-hub.jar ${ROOT}/usr/share/rbi-os/software-hub/software-hub.jar"
    - command: "install -D -m 755 /usr/local/bin/rbi-software-hub ${ROOT}/usr/local/bin/rbi-software-hub"
    - command: "install -D -m 644 /usr/share/applications/rbi-software-hub.desktop ${ROOT}/usr/share/applications/rbi-software-hub.desktop"
    - command: "install -D -m 644 /usr/share/pixmaps/rbi-os.png ${ROOT}/usr/share/pixmaps/rbi-os.png"
RBI_HUB
cp "$shellprocess_conf" "$profile/airootfs/etc/rbi-os/calamares/modules/shellprocess-before-online.conf"
cat > "$profile/airootfs/etc/calamares/modules/shellprocess-rbi-boot-entries.conf" <<'RBI_BOOT'
---
dontChroot: true
timeout: 120
script:
    - command: "install -D -m 0644 /usr/share/rbi-os/limine.conf ${ROOT}/usr/share/rbi-os/limine.conf"
    - command: "install -D -m 0644 /usr/share/rbi-os/rbi-kernel-v0.1.5.elf ${ROOT}/boot/rbi-kernel-v0.1.5.elf"
    - command: "install -D -m 0755 /usr/local/bin/rbi-configure-limine ${ROOT}/usr/local/bin/rbi-configure-limine"
    - command: "chroot ${ROOT} /usr/local/bin/rbi-configure-limine"
RBI_BOOT
cp "$profile/airootfs/etc/calamares/modules/shellprocess-rbi-boot-entries.conf" \
    "$profile/airootfs/etc/rbi-os/calamares/modules/shellprocess-rbi-boot-entries.conf"
cp "$here/cachyos/partition.conf" "$profile/airootfs/etc/calamares/modules/partition.conf"
cp "$here/cachyos/mount.conf" "$profile/airootfs/etc/calamares/modules/mount.conf"
cp "$here/cachyos/bootloader.conf" "$profile/airootfs/etc/calamares/modules/bootloader.conf"
cp "$here/cachyos/partition.conf" "$profile/airootfs/etc/rbi-os/calamares/modules/partition.conf"
cp "$here/cachyos/mount.conf" "$profile/airootfs/etc/rbi-os/calamares/modules/mount.conf"
cp "$here/cachyos/bootloader.conf" "$profile/airootfs/etc/rbi-os/calamares/modules/bootloader.conf"
cp "$here/cachyos/limine.conf" "$profile/airootfs/usr/share/rbi-os/limine.conf"
cp "$here/cachyos/configure-limine" "$profile/airootfs/usr/local/bin/rbi-configure-limine"
chmod 755 "$profile/airootfs/usr/local/bin/rbi-configure-limine"
kernel_version="${RBI_KERNEL_VERSION:-v0.1.5}"
curl -fL "https://github.com/Edx-X11/RBI-OS-/releases/download/${kernel_version}/rbi-kernel.elf" \
    -o "$profile/airootfs/usr/share/rbi-os/rbi-kernel-v0.1.5.elf"

# CachyOS copies this file into the target pacman.conf before online package installation.
cat >> "$profile/airootfs/etc/pacman-more.conf" <<'RBI_REPO'

[rbi]
SigLevel = Optional TrustAll
Server = https://github.com/Edx-X11/rbi-packages/releases/download/repo
RBI_REPO
cp "$here/cachyos/branding/rbi-os/branding.desc" \
    "$here/cachyos/branding/rbi-os/stylesheet.qss" \
    "$profile/airootfs/usr/share/calamares/branding/rbi-os/"
cp "$here/../site/static/edx-logo.png" "$profile/airootfs/usr/share/calamares/branding/rbi-os/logo.png"
cp "$here/../site/static/edx-logo.png" "$profile/airootfs/usr/share/calamares/branding/rbi-os/icon.png"
cp "$here/../docs/screenshot-live.png" "$profile/airootfs/usr/share/calamares/branding/rbi-os/welcome.png"
cp "$here/../site/static/edx-logo.png" "$profile/airootfs/usr/share/pixmaps/rbi-os.png"
bash "$here/../software-hub/build.sh" "$work/software-hub/software-hub.jar"
cp "$work/software-hub/software-hub.jar" "$profile/airootfs/usr/share/rbi-os/software-hub/software-hub.jar"
cp "$here/../software-hub/rbi-software-hub" "$profile/airootfs/usr/local/bin/rbi-software-hub"
cp "$here/../software-hub/rbi-software-hub.desktop" \
    "$profile/airootfs/usr/share/applications/rbi-software-hub.desktop"
cp "$here/../software-hub/rbi-software-hub.desktop" \
    "$profile/airootfs/home/liveuser/Desktop/rbi-software-hub.desktop"
cp "$here/cachyos/install-rbi-os" "$profile/airootfs/usr/local/bin/install-rbi-os"
cp "$here/cachyos/install-rbi-os.desktop" \
    "$profile/airootfs/usr/share/applications/install-rbi-os.desktop"
cp "$here/cachyos/install-rbi-os.desktop" \
    "$profile/airootfs/home/liveuser/Desktop/install-rbi-os.desktop"

# Keep CachyOS's package and boot setup, with the RBI desktop packages added to its desktop image.
sed -i '/^plasma-login-manager$/d' "$profile/packages_desktop.x86_64"
# Keep the live image under 2 GiB (GitHub's limit for a release file): no ZFS kernels, Clonezilla or OCCT.
# The installed system gets its kernels from the installer's package choices, not from this list.
sed -i -E '/^(linux-cachyos-zfs|linux-cachyos-lts-zfs|zfs-utils|clonezilla|occt|cachyos-hello)$/d' "$profile/packages_desktop.x86_64"
rm -f "$profile/airootfs/etc/modules-load.d/zfs.conf"
# RBI OS in the boot menus, and the kernel's messages on the serial port too (the boot test reads them there).
for f in "$profile"/grub/*.cfg "$profile"/syslinux/*.cfg "$profile"/efiboot/loader/entries/*.conf; do
    [ -f "$f" ] || continue
    sed -i -e 's/CachyOS/RBI OS/g' \
           -e 's/\(archisobasedir=%INSTALL_DIR%\)/\1 console=ttyS0,115200 console=tty0/' "$f"
done
grep -Ev '^[[:space:]]*(#|$)' "$here/cachyos/packages.x86_64" >> "$profile/packages_desktop.x86_64"
sort -u -o "$profile/packages_desktop.x86_64" "$profile/packages_desktop.x86_64"

# The RBI repository currently publishes unsigned packages; follow its documented pacman configuration.
rbi_repo='
[rbi]
SigLevel = Optional TrustAll
Server = https://github.com/Edx-X11/rbi-packages/releases/download/repo
'
printf '%s\n' "$rbi_repo" >> "$profile/pacman.conf"
printf '%s\n' "$rbi_repo" >> "$profile/airootfs/etc/pacman.conf"

# RBI identity and first-login styling. Keep the upstream liveuser account and its hardware setup intact.
copy_overlay() {
    local path="$1"
    mkdir -p "$(dirname "$profile/airootfs/$path")"
    cp -a "$here/airootfs/$path" "$profile/airootfs/$path"
}
for path in \
    etc/os-release \
    etc/hostname \
    etc/sudoers.d/rbi-live \
    etc/sddm.conf.d/rbi-live.conf \
    etc/systemd/system/rbi-live.service \
    etc/systemd/system/rbi-live-ready.service \
    usr/local/bin/rbi-live-setup; do
    copy_overlay "$path"
done

# CachyOS's live account is named liveuser; configure the RBI live-session privilege rule for it.
sed -i 's/^rbi ALL=/liveuser ALL=/' "$profile/airootfs/etc/sudoers.d/rbi-live"
sed -i 's/^User=rbi$/User=liveuser/' "$profile/airootfs/etc/sddm.conf.d/rbi-live.conf"
mkdir -p "$profile/airootfs/home/liveuser/.config/autostart"
cp "$here/airootfs/home/rbi/.config/autostart/rbi-live-setup.desktop" \
    "$profile/airootfs/home/liveuser/.config/autostart/rbi-live-setup.desktop"

mkdir -p "$profile/airootfs/etc/systemd/system/multi-user.target.wants" \
    "$profile/airootfs/etc/systemd/system/graphical.target.wants"
ln -sfn /etc/systemd/system/rbi-live.service \
    "$profile/airootfs/etc/systemd/system/multi-user.target.wants/rbi-live.service"
ln -sfn /etc/systemd/system/rbi-live-ready.service \
    "$profile/airootfs/etc/systemd/system/graphical.target.wants/rbi-live-ready.service"
ln -sfn /usr/lib/systemd/system/sddm.service \
    "$profile/airootfs/etc/systemd/system/display-manager.service"
ln -sfn /usr/lib/systemd/system/graphical.target \
    "$profile/airootfs/etc/systemd/system/default.target"

# Give the ISO RBI OS names while retaining CachyOS's BIOS and UEFI boot entries.
sed -i \
    -e 's/^iso_name=.*/iso_name="rbi-os-cachyos"/' \
    -e "s/^iso_label=.*/iso_label=\"RBIOS_$(date -u +%Y%m)\"/" \
    -e 's|^iso_publisher=.*|iso_publisher="RBIndustries <https://os.etworks.xyz>"|' \
    -e 's/^iso_application=.*/iso_application="RBI OS live (CachyOS base)"/' \
    -e "s/^iso_version=.*/iso_version=\"$version\"/" \
    "$profile/profiledef.sh"
cat >> "$profile/profiledef.sh" <<'PERMS'
file_permissions+=(
  ["/etc/sudoers.d/rbi-live"]="0:0:440"
  ["/usr/local/bin/install-rbi-os"]="0:0:755"
  ["/usr/local/bin/rbi-software-hub"]="0:0:755"
  ["/usr/local/bin/rbi-live-setup"]="0:0:755"
  ["/usr/local/bin/rbi-configure-limine"]="0:0:755"
  ["/usr/share/applications/install-rbi-os.desktop"]="0:0:644"
  ["/usr/share/applications/rbi-software-hub.desktop"]="0:0:644"
  ["/home/liveuser/Desktop/rbi-software-hub.desktop"]="1000:1000:644"
  ["/usr/share/rbi-os/software-hub/software-hub.jar"]="0:0:644"
  ["/usr/share/rbi-os/limine.conf"]="0:0:644"
  ["/usr/share/rbi-os/rbi-kernel-v0.1.5.elf"]="0:0:644"
  ["/home/liveuser/Desktop/install-rbi-os.desktop"]="1000:1000:644"
  ["/etc/rbi-os/calamares/modules/netinstall.yaml"]="0:0:644"
  ["/etc/rbi-os/calamares/modules/netinstall.conf"]="0:0:644"
  ["/etc/rbi-os/calamares/modules/shellprocess-before-online.conf"]="0:0:644"
  ["/etc/rbi-os/calamares/modules/shellprocess-rbi-boot-entries.conf"]="0:0:644"
  ["/etc/calamares/modules/shellprocess-rbi-boot-entries.conf"]="0:0:644"
)
PERMS

cd "$source_dir"
./buildiso.sh -p desktop -v -w
mkdir -p "$out"
# buildiso.sh writes to out/<profile>/
find "$source_dir/out" -name '*.iso' -exec cp -a {} "$out/" \;
ls "$out"/*.iso >/dev/null
(cd "$out" && sha256sum ./*.iso > SHA256SUMS)
ls -lh "$out"
