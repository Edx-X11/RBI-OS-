#!/usr/bin/env bash
# Build an RBI OS live image on the upstream CachyOS desktop profile.
# Run as root on Arch or CachyOS, after installing archiso, git, squashfs-tools, and grub:
#
#   sudo bash iso/build-cachyos.sh [OUT_DIR]
#
# CACHYOS_REF pins the upstream profile. Update the default deliberately when validating a new revision.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
out="$(realpath -m "${1:-$here/out-cachyos}")"
ref="${CACHYOS_REF:-03b8f5ea37907f2cd9b1752d83e1d26b5358684f}"
calamares_ref="${CACHYOS_CALAMARES_REF:-2462d7a6124a1989d0d9747f67a0e97376e18f3d}"
version="${ISO_VERSION:-$(date -u +%Y.%m.%d)}"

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
    "$profile/airootfs/usr/share/applications" \
    "$profile/airootfs/home/liveuser/Desktop"
sed 's/branding: cachyos$/branding: rbi-os/' "$calamares_source/settings_online.conf" \
    > "$profile/airootfs/etc/rbi-os/calamares/settings_online.conf"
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
cat >> "$profile/packages_desktop.x86_64" <<'PACKAGES'
sddm
qt6-tools
jre-openjdk
shelly
flatpak
rbi-desktop
rbi-kernel
PACKAGES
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
  ["/usr/share/applications/install-rbi-os.desktop"]="0:0:644"
  ["/usr/share/applications/rbi-software-hub.desktop"]="0:0:644"
  ["/home/liveuser/Desktop/rbi-software-hub.desktop"]="1000:1000:644"
  ["/usr/share/rbi-os/software-hub/software-hub.jar"]="0:0:644"
  ["/home/liveuser/Desktop/install-rbi-os.desktop"]="1000:1000:644"
  ["/etc/rbi-os/calamares/modules/netinstall.yaml"]="0:0:644"
  ["/etc/rbi-os/calamares/modules/netinstall.conf"]="0:0:644"
  ["/etc/rbi-os/calamares/modules/shellprocess-before-online.conf"]="0:0:644"
)
PERMS

cd "$source_dir"
./buildiso.sh -p desktop -v -w
mkdir -p "$out"
cp -a "$source_dir/out/"*.iso "$out/"
(cd "$out" && sha256sum ./*.iso > SHA256SUMS)
ls -lh "$out"
