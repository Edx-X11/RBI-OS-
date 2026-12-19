#!/usr/bin/env python3
"""Prints the packages RBI OS's installer puts on top of CachyOS's base: the KDE-Desktop group from CachyOS's
package list (less Plasma Login and CachyOS's package installer, as rbi-calamares-setup does) and RBI OS's group.
CI asks pacman to resolve them against Arch, CachyOS and the RBI packages, so a renamed or missing package
fails the build instead of an install.

    python3 tests/install_packages.py PATH/TO/cachyos-calamares/src/modules/netinstall/netinstall.yaml
"""
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
wanted = {"KDE-Desktop"}
text = open(sys.argv[1], encoding="utf-8").read() + "\n" + open(os.path.join(here, "../iso/cachyos/rbi-group.yaml")).read()
group, in_packages, out = None, False, []
for line in text.split("\n"):
    m = re.match(r'^- name:\s*"?([^"]*)"?\s*$', line)
    if m:
        group, in_packages = m.group(1), False
        continue
    if re.match(r"^\s+packages:\s*$", line):
        in_packages = True
        continue
    if in_packages:
        p = re.match(r"^\s+- (\S+)\s*$", line)
        if p and (group in wanted or group == "RBI OS desktop"):
            if p.group(1) not in ("plasma-login-manager", "cachyos-packageinstaller"):
                out.append(p.group(1))
        elif not p and line.strip():
            in_packages = False
if "rbi-desktop" not in out or "plasma-desktop" not in out:
    sys.exit("couldn't find the KDE-Desktop and RBI OS desktop groups")
print(" ".join(dict.fromkeys(out)))
