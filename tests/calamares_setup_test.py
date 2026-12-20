#!/usr/bin/env python3
"""Runs iso/cachyos/rbi-calamares-setup on CachyOS's own installer files and checks what it makes.

    python3 tests/calamares_setup_test.py PATH/TO/cachyos-calamares

PATH is a checkout of https://github.com/CachyOS/cachyos-calamares (CI clones the newest). The files are laid
out the way the cachyos-calamares package installs them, then the setup runs with its package list taken from
that checkout instead of the internet.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
repo = os.path.dirname(here)
src = os.path.abspath(sys.argv[1])
failures = 0


def check(ok, what):
    global failures
    print(("✓ " if ok else "✗ ") + what)
    failures += 0 if ok else 1


with tempfile.TemporaryDirectory() as t:
    share, etc, rbi = (os.path.join(t, d) for d in ("share", "etc", "rbi"))
    os.makedirs(os.path.join(share, "modules"))
    shutil.copy(os.path.join(src, "settings_online.conf"), share)
    shutil.copy(os.path.join(src, "src/modules/netinstall/netinstall.conf"), os.path.join(share, "modules"))
    os.makedirs(rbi)
    for f in ("rbi-group.yaml", "shellprocess-rbi-boot-entries.conf"):
        shutil.copy(os.path.join(repo, "iso/cachyos", f), rbi)
    groups = os.path.join(src, "src/modules/netinstall/netinstall.yaml")
    cmd = [sys.executable, os.path.join(repo, "iso/cachyos/rbi-calamares-setup"),
           "--calamares", share, "--etc", etc, "--rbi", rbi, "--groups", groups]
    for run in (1, 2):   # twice: running it again changes nothing
        r = subprocess.run(cmd, capture_output=True, text=True)
        check(r.returncode == 0, f"run {run}: it sets up Calamares" + ("" if r.returncode == 0 else ":\n" + r.stdout + r.stderr))
        if r.returncode:
            sys.exit(1)
        if run == 1:
            first = {n: open(os.path.join(etc, "modules", n)).read() for n in os.listdir(os.path.join(etc, "modules"))}
            first_settings = open(os.path.join(etc, "settings.conf")).read()
    check(first_settings == open(os.path.join(etc, "settings.conf")).read()
          and all(open(os.path.join(etc, "modules", n)).read() == s for n, s in first.items()),
          "running it again gives the same files")

    s = open(os.path.join(etc, "settings.conf")).read()
    orig = open(os.path.join(src, "settings_online.conf")).read()
    check(re.search(r"(?m)^branding: rbi-os$", s) is not None, "the installer is branded RBI OS")
    check(s.count("id:       rbi-boot-entries") == 1, "RBI OS's step is declared once")
    seq = s[s.index("\nsequence:"):]
    steps = [l.strip()[2:] for l in seq.split("\n") if re.match(r"^\s+- \S", l)]
    check(steps.count("shellprocess@rbi-boot-entries") == 1, "RBI OS's step runs once")
    check(steps.index("shellprocess@rbi-boot-entries") + 1 == steps.index("umount"),
          "it runs just before the new system is unmounted")
    check(steps.index("bootloader") < steps.index("shellprocess@rbi-boot-entries"),
          "it runs after the boot loader is installed")
    check("packagechooser@desktop" not in steps, "the desktop question is skipped (RBI OS is Plasma)")
    orig_steps = [l.strip()[2:] for l in orig[orig.index("\nsequence:"):].split("\n") if re.match(r"^\s+- \S", l)]
    kept = [x for x in orig_steps if x != "packagechooser@desktop"]
    check([x for x in steps if x != "shellprocess@rbi-boot-entries"] == kept, "every other CachyOS step is kept, in order")

    g = open(os.path.join(etc, "modules", "netinstall.yaml")).read()
    kde = g[g.index('- name: "KDE-Desktop"'):]
    kde = kde[:kde.index("\n- name:", 1)]
    check(re.search(r"(?m)^\s+selected:\s*true\s*$", kde) is not None, "Plasma is selected")
    check("plasma-login-manager" not in g, "Plasma Login isn't installed (SDDM is the login screen)")
    check("cachyos-packageinstaller" not in g, "the RBI Software Hub stands in for CachyOS's package installer")
    check(re.search(r"(?m)^\s+- cachyos-hello$", g) is None, "no CachyOS welcome app")
    rbi_group = g[g.index('- name: "RBI OS desktop"'):]
    check("critical: true" in rbi_group and "selected: true" in rbi_group, "the RBI OS desktop group can't be unticked")
    for p in ("rbi-desktop", "sddm", "limine", "limine-snapper-sync"):
        check(re.search(rf"(?m)^\s+- {re.escape(p)}$", rbi_group) is not None, f"the RBI group installs {p}")
    check(g.count('- name: "RBI OS desktop"') == 1, "the RBI group is there once")
    conf = open(os.path.join(etc, "modules", "netinstall.conf")).read()
    urls = re.findall(r"(?:https?|file)://\S+", conf)
    check(urls == ["file://" + os.path.join(etc, "modules", "netinstall.yaml")], "Calamares reads the package list from that file")
    check(re.search(r"(?m)^required:\s*true", conf) is not None, "the rest of netinstall.conf is CachyOS's")
    check(os.path.isfile(os.path.join(etc, "modules", "shellprocess-rbi-boot-entries.conf")), "RBI OS's step has its config")

print(f"{failures} check(s) failed" if failures else "All Calamares setup checks passed")
sys.exit(1 if failures else 0)
