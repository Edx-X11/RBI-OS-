#!/usr/bin/env python3
"""Prints the packages RBI OS's installer installs from CachyOS's package list: every group that's ticked by
default on a desktop PC, Plasma (KDE-Desktop), and RBI OS's own group, less Plasma Login and CachyOS's package
installer (as rbi-calamares-setup does). With --base PACSTRAP_CONF, CachyOS's base packages come first.

CI asks pacman to resolve them against Arch, CachyOS and the RBI packages, so a renamed or missing package
fails the build instead of someone's install, and iso/install_test.sh installs exactly these.

    python3 tests/install_packages.py NETINSTALL_YAML [--base PACSTRAP_CONF]

Needs PyYAML (python-yaml on Arch, python3-yaml on Ubuntu).
"""
import argparse
import os
import sys

import yaml

ap = argparse.ArgumentParser()
ap.add_argument("netinstall")
ap.add_argument("--base")
args = ap.parse_args()
here = os.path.dirname(os.path.abspath(__file__))
SKIP = {"plasma-login-manager", "cachyos-packageinstaller", "cachyos-hello"}
LOCALE = "en-gb"

groups = yaml.safe_load(open(args.netinstall, encoding="utf-8"))
groups += yaml.safe_load(open(os.path.join(here, "../iso/cachyos/rbi-group.yaml"), encoding="utf-8"))
out = []
if args.base:
    out += yaml.safe_load(open(args.base, encoding="utf-8")).get("basePackages", [])


def walk(gs):
    for g in gs or []:
        if g.get("platform", "desktop") != "desktop":
            continue
        if g.get("selected", False) or g.get("name") == "KDE-Desktop":
            for p in g.get("packages") or []:
                name = p if isinstance(p, str) else p.get("name")
                # Calamares fills in $LOCALE from the language chosen (en-GB here: RBI OS is made in Glasgow)
                name = name.replace("$LOCALE", LOCALE) if name else name
                if name and name not in SKIP:
                    out.append(name)
            walk(g.get("subgroups"))


walk(groups)
names = list(dict.fromkeys(out))
for must in ("rbi-desktop", "plasma-desktop", "linux-cachyos", "sddm", "limine"):
    if must not in names:
        sys.exit(f"install_packages: {must} isn't in the list; has CachyOS's package list changed?")
print(" ".join(names))
