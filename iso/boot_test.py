#!/usr/bin/env python3
"""Boots the RBI OS live ISO in QEMU and checks it gets to the desktop.

    python3 iso/boot_test.py out/rbi-os-*.iso [--uefi] [--out DIR] [--name NAME]
    python3 iso/boot_test.py rbi-os-installed.img --disk [--uefi] ...   (a disk iso/install_test.sh installed)

It reads the serial port for the live system's own messages ("the live user is ready", "the desktop
is starting"), then takes screenshots until the desktop has drawn, checks they show E_DX Rose, and
prints a small copy into the log. Uses KVM when it can, so it takes a couple of minutes; without
KVM it can take ten. Needs qemu-system-x86_64 and Pillow (and OVMF for --uefi).
"""
import argparse
import base64
import io
import os
import re
import socket
import subprocess
import sys
import time

from PIL import Image, ImageStat

ap = argparse.ArgumentParser()
ap.add_argument("iso")
ap.add_argument("--uefi", action="store_true")
ap.add_argument("--out", default="boot-test")
ap.add_argument("--name", default=None)
ap.add_argument("--disk", action="store_true", help="boot an installed disk image instead of a live ISO")
args = ap.parse_args()
# what the system says on the serial port as it comes up (iso/install_test.sh adds the installed system's)
if args.disk:
    READY, STARTING = "RBI OS installed: the system is up", "RBI OS installed: the desktop is starting"
    WHAT = "the installed system boots from its own disk (Limine, then linux-cachyos)"
else:
    READY, STARTING = "RBI OS live: the live user is ready", "RBI OS live: the desktop is starting"
    WHAT = "the live system boots and sets up the live user"
name = args.name or ("uefi" if args.uefi else "bios")
os.makedirs(args.out, exist_ok=True)
serial = os.path.join(args.out, f"serial-{name}.log")
monitor = os.path.join(args.out, f"monitor-{name}.sock")
for f in (serial, monitor):
    if os.path.exists(f):
        os.remove(f)

kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
media = (["-drive", f"file={args.iso},format=raw,if=virtio"] if args.disk else ["-cdrom", args.iso, "-boot", "d"])
cmd = ["qemu-system-x86_64", "-m", "4096", "-smp", "2", *media,
       "-vga", "virtio", "-display", "none", "-serial", f"file:{serial}",
       "-monitor", f"unix:{monitor},server,nowait", "-no-reboot",
       "-netdev", "user,id=net0", "-device", "virtio-net-pci,netdev=net0"]
if kvm:
    cmd += ["-enable-kvm", "-cpu", "host"]
if args.uefi:
    fw = next((p for p in ("/usr/share/ovmf/OVMF.fd", "/usr/share/OVMF/OVMF_CODE.fd", "/usr/share/edk2/x64/OVMF.4m.fd",
                           "/usr/share/qemu/OVMF.fd") if os.path.exists(p)), None)
    if not fw:
        sys.exit("no OVMF firmware found")
    cmd += ["-bios", fw]
print(("KVM" if kvm else "no KVM, this will be slow") + ": " + " ".join(cmd), flush=True)
qemu = subprocess.Popen(cmd)
failures = 0


def check(ok, what):
    global failures
    print(("[PASS] " if ok else "[FAIL] ") + what, flush=True)
    failures += 0 if ok else 1


def log_text():
    try:
        with open(serial, "rb") as f:
            return f.read().decode("utf-8", "replace")
    except FileNotFoundError:
        return ""


def wait_for(text, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if text in log_text():
            return True
        if qemu.poll() is not None:
            return False
        time.sleep(2)
    return False


def wait_for_re(pattern, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if re.search(pattern, log_text()):
            return True
        if qemu.poll() is not None:
            return False
        time.sleep(2)
    return False


def monitor_cmd(line):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(monitor)
    s.settimeout(10)
    s.recv(4096)
    s.sendall((line + "\n").encode())
    time.sleep(1.5)
    try:
        s.recv(65536)
    except OSError:
        pass
    s.close()


def screenshot(tag):
    ppm = os.path.join(args.out, f"{name}-{tag}.ppm")
    png = os.path.join(args.out, f"{name}-{tag}.png")
    monitor_cmd(f"screendump {ppm}")
    for _ in range(10):
        if os.path.exists(ppm) and os.path.getsize(ppm) > 0:
            break
        time.sleep(1)
    img = Image.open(ppm).convert("RGB")
    img.save(png)
    os.remove(ppm)
    return img, png


def rose_share(img):
    """How much of the picture is rose: reddish-purple and not grey."""
    small = img.resize((160, 90))
    n = 0
    for r, g, b in small.getdata():
        if r > g + 12 and b > g - 4 and r > 40:
            n += 1
    return n / (160 * 90)


try:
    limit = 420 if kvm else 1500
    # any timestamped kernel message: a quiet kernel (CachyOS's live one) prints only a few, later than 0 s
    check(wait_for_re(r"\[\s*\d+\.\d{6}\]", limit // 3), "the kernel starts (its messages reach the serial port)")
    check(wait_for(READY, limit), WHAT)
    started = wait_for(STARTING, limit // 2)
    check(started, "the display manager is running (SDDM, logging the live user in)")
    best = None
    if started:
        # the desktop draws, then RBiPlaneDE switches itself on: look until it's rose, or give up
        for attempt in range(18 if kvm else 30):
            time.sleep(10)
            img, png = screenshot("desktop")
            share = rose_share(img)
            spread = max(ImageStat.Stat(img).stddev)
            print(f"  screenshot {attempt + 1}: {img.width}x{img.height}, rose {share:.0%}, contrast {spread:.1f}", flush=True)
            best = (img, png, share, spread)
            if share > 0.25 and spread > 12:
                break
        img, png, share, spread = best
        check(spread > 12, "the screen shows a picture, not a blank or text console")
        check(share > 0.25, "the desktop is E_DX Rose (RBiPlaneDE's wallpaper and panel)")
        small = img.resize((img.width // 2, img.height // 2))
        buf = io.BytesIO()
        small.save(buf, "PNG", optimize=True)
        data = base64.b64encode(buf.getvalue()).decode()
        print(f"SCREENSHOT live-{name}.png BEGIN")
        for i in range(0, len(data), 4000):
            print(data[i:i + 4000])
        print(f"SCREENSHOT live-{name}.png END")
finally:
    qemu.kill()
    qemu.wait()
    lines = log_text().splitlines()
    trouble = [l for l in lines if any(w in l for w in ("FAILED", "Failed to", "Dependency failed", "Timed out", "emergency", "error:", "ERROR"))]
    if trouble:
        print("--- what went wrong, from the serial log ---")
        print("\n".join(trouble[:40]))
    print("--- last lines of the serial log ---")
    print("\n".join(lines[-25:]))

print(f"{failures} check(s) failed" if failures else "All checks passed")
sys.exit(1 if failures else 0)
