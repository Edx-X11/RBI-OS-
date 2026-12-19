#!/usr/bin/env bash
# Makes an Arch Linux container use the repositories an RBI OS install uses, for CI:
# CachyOS's x86-64-v3 repositories and [cachyos] ahead of Arch's (as CachyOS's installer writes them for a
# PC that can run x86-64-v3 code, which is most PCs since 2015), then Arch's, then the RBI packages.
# Trusts CachyOS's signing key first. Run as root.
set -euo pipefail
pacman-key --init >/dev/null
key=F3B607488DB35A47
pacman-key --recv-keys "$key" --keyserver hkps://keyserver.ubuntu.com \
    || pacman-key --recv-keys "$key" --keyserver hkps://keys.openpgp.org
pacman-key --lsign-key "$key" >/dev/null
conf=/etc/pacman.conf
cp "$conf" "$conf.arch"
# shellcheck disable=SC2016
printf '\n[cachyos]\nServer = https://mirror.cachyos.org/repo/$arch/$repo\n' >> "$conf"
pacman -Sy --noconfirm cachyos-keyring cachyos-mirrorlist cachyos-v3-mirrorlist >/dev/null
pacman-key --populate cachyos >/dev/null
cp "$conf.arch" "$conf"
python3 - "$conf" <<'PY'
import re
import sys
p = sys.argv[1]
s = open(p).read()
cachy = "".join(f"[{r}]\nInclude = /etc/pacman.d/cachyos-v3-mirrorlist\n\n" for r in ("cachyos-v3", "cachyos-core-v3", "cachyos-extra-v3"))
cachy += "[cachyos]\nInclude = /etc/pacman.d/cachyos-mirrorlist\n\n"
# CachyOS's v3 packages are built for x86_64_v3, which Arch's pacman takes only when told
s, n = re.subn(r"(?m)^#?\s*Architecture\s*=.*$", "Architecture = x86_64 x86_64_v3", s, count=1)
if n != 1:
    sys.exit("no Architecture line in pacman.conf")
i = s.index("\n[core]\n")
s = s[:i + 1] + cachy + s[i + 1:]
s += "\n[rbi]\nSigLevel = Optional TrustAll\nServer = https://github.com/Edx-X11/rbi-packages/releases/download/repo\n"
open(p, "w").write(s)
PY
pacman -Syy >/dev/null
grep '^\[' "$conf"
