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
version="${ISO_VERSION:-$(date -u +%Y.%m.%d)}"

validate() {
    local scripts=("$here/build-cachyos.sh" "$here/cachyos/configure-limine" "$here/cachyos/install-rbi-os" "$here/../software-hub/build.sh"
                   "$here/../tests/configure_limine_test.sh" "$here/install_test.sh" "$here/../tests/cachyos-host-repos.sh" "$here/../tests/install_launcher_test.sh")
    bash -n "${scripts[@]}"
    if command -v shellcheck >/dev/null; then shellcheck "${scripts[@]}"; else echo "shellcheck not installed; bash syntax checks passed." >&2; fi
    for file in "$here/cachyos/branding/rbi-os/branding.desc" "$here/cachyos/branding/rbi-os/stylesheet.qss" \
        "$here/cachyos/packages.x86_64" "$here/cachyos/configure-limine" "$here/cachyos/rbi-calamares-setup" \
        "$here/cachyos/rbi-group.yaml" "$here/cachyos/shellprocess-rbi-boot-entries.conf" \
        "$here/cachyos/install-rbi-os" "$here/cachyos/install-rbi-os.desktop"; do
        [ -s "$file" ] || { echo "Missing required CachyOS profile file: $file" >&2; exit 1; }
    done
    for package in rbi-desktop rbi-kernel sddm jre-openjdk shelly flatpak; do
        grep -Eq "^[[:space:]]*$package([[:space:]]|$)" "$here/cachyos/packages.x86_64" || { echo "Missing package in RBI profile list: $package" >&2; exit 1; }
    done
    for package in rbi-desktop sddm limine limine-snapper-sync snapper; do
        grep -Eq "^[[:space:]]+- $package$" "$here/cachyos/rbi-group.yaml" || { echo "Missing package in the installer's RBI group: $package" >&2; exit 1; }
    done
    python3 -m py_compile "$here/cachyos/rbi-calamares-setup"
    grep -q 'protocol: limine' "$here/cachyos/configure-limine"
    bash "$here/../tests/configure_limine_test.sh"
    bash "$here/../tests/install_launcher_test.sh"
    grep -q '^Terminal=true$' "$here/cachyos/install-rbi-os.desktop" || { echo "The installer's icon must open a terminal, so there is something to see" >&2; exit 1; }
    javac --release 21 -encoding UTF-8 -d "${TMPDIR:-/tmp}/rbi-hub-validate-$$" "$here/../software-hub"/src/*.java
    rm -rf -- "${TMPDIR:-/tmp}/rbi-hub-validate-$$"
    echo "CachyOS profile validation passed (no root, network, or mkarchiso required)."
}

if [ "$mode" = validate ]; then validate; exit 0; fi
if [ "$mode" = dry-run ]; then
    validate
    printf 'Would build CachyOS ref %s into %s\n' "$ref" "$out"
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

# The installer: CachyOS's own Calamares, which install-rbi-os updates and then sets up for RBI OS with
# rbi-calamares-setup (branding, Plasma with SDDM, the RBI OS desktop group, and one step of our own).
mkdir -p "$profile/airootfs/etc/rbi-os/calamares" \
    "$profile/airootfs/usr/share/calamares/branding/rbi-os" \
    "$profile/airootfs/usr/share/pixmaps" \
    "$profile/airootfs/usr/share/rbi-os/software-hub" \
    "$profile/airootfs/usr/share/applications" \
    "$profile/airootfs/usr/local/bin" \
    "$profile/airootfs/home/liveuser/Desktop"
cp "$here/cachyos/rbi-group.yaml" "$here/cachyos/shellprocess-rbi-boot-entries.conf" "$profile/airootfs/etc/rbi-os/calamares/"
cp "$here/cachyos/rbi-calamares-setup" "$profile/airootfs/usr/local/bin/rbi-calamares-setup"
cp "$here/cachyos/configure-limine" "$profile/airootfs/usr/local/bin/rbi-configure-limine"
# The RBI Kernel: the newest release, or RBI_KERNEL_VERSION (a tag such as v0.1.5).
if [ -n "${RBI_KERNEL_VERSION:-}" ]; then
    kernel_url="https://github.com/Edx-X11/RBI-OS-/releases/download/${RBI_KERNEL_VERSION}/rbi-kernel.elf"
else
    kernel_url="https://github.com/Edx-X11/RBI-OS-/releases/latest/download/rbi-kernel.elf"
fi
curl -fsSL "$kernel_url" -o "$profile/airootfs/usr/share/rbi-os/rbi-kernel.elf"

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

# RBI OS's names inside the ISO (its file name is set at the end: CachyOS's script expects its own iso_name).
sed -i \
    -e "s/^iso_label=.*/iso_label=\"RBIOS_$(date -u +%Y%m)\"/" \
    -e 's|^iso_publisher=.*|iso_publisher="RBIndustries <https://os.etworks.xyz>"|' \
    -e 's/^iso_application=.*/iso_application="RBI OS live (CachyOS base)"/' \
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
  ["/home/liveuser/Desktop/rbi-software-hub.desktop"]="1000:1000:755"
  ["/usr/share/rbi-os/software-hub/software-hub.jar"]="0:0:644"
  ["/usr/share/rbi-os/rbi-kernel.elf"]="0:0:644"
  ["/home/liveuser/Desktop/install-rbi-os.desktop"]="1000:1000:755"
  ["/etc/rbi-os/calamares/rbi-group.yaml"]="0:0:644"
  ["/etc/rbi-os/calamares/shellprocess-rbi-boot-entries.conf"]="0:0:644"
  ["/usr/local/bin/rbi-calamares-setup"]="0:0:755"
)
PERMS

cd "$source_dir"
./buildiso.sh -p desktop -v -w
mkdir -p "$out"
# buildiso.sh writes to out/<profile>/
# CachyOS's script names the ISO its own way (and renames it after mkarchiso), so name it here
built="$(find "$source_dir/out" -name '*.iso' | head -1)"
[ -n "$built" ] || { echo "no ISO was built" >&2; exit 1; }
cp -a "$built" "$out/rbi-os-cachyos-$version-x86_64.iso"
(cd "$out" && sha256sum ./*.iso > SHA256SUMS)
ls -lh "$out"
