#!/usr/bin/env python3
"""Boots the RBI Kernel in QEMU and uses it like a person would: types into the rbi> shell through QEMU's monitor
(sendkey presses real PS/2 keys), reads the answers from the serial port, and saves screenshots of the screen. Then it
types into the shell over the serial port, as RB-Term or any terminal would, and checks the colour codes the kernel
sends there.

usage: qemu_test.py KERNEL.iso bios|uefi OUT_DIR

Every check prints [PASS] or [FAIL]; the exit code is 1 if any failed.
"""
import os, re, socket, subprocess, sys, threading, time, zlib, struct

iso, firmware, out = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
serial = os.path.join(out, "serial.log")
monitor = os.path.join(out, "monitor.sock")
serial_sock = os.path.join(out, "serial.sock")
for f in (serial, monitor, serial_sock):
    if os.path.exists(f):
        os.remove(f)

cmd = ["qemu-system-x86_64", "-M", "q35", "-m", "256M", "-cdrom", iso, "-boot", "d",
       "-chardev", f"socket,id=com1,path={serial_sock},server=on,wait=on", "-serial", "chardev:com1",
       "-display", "none", "-no-reboot",
       "-monitor", f"unix:{monitor},server,nowait"]
if firmware == "uefi":
    # The UEFI run uses the fullest CPU QEMU can emulate (with AVX), the BIOS run QEMU's plain default (SSE only),
    # so both ways the kernel keeps floating point registers are booted: xsave and fxsave.
    cmd += ["-cpu", "max"]
    for fw in ("/usr/share/ovmf/OVMF.fd", "/usr/share/OVMF/OVMF.fd", "/usr/share/qemu/OVMF.fd"):
        if os.path.exists(fw):
            cmd += ["-bios", fw]
            break
    else:
        sys.exit("no OVMF firmware found")
qemu = subprocess.Popen(cmd)
failures = 0

# The serial port is a socket, like a terminal plugged into COM1. QEMU waits for us to connect before it starts, so
# nothing is missed; a thread copies everything the kernel sends into serial.log.
com1 = None
for _ in range(200):
    try:
        com1 = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        com1.connect(serial_sock)
        break
    except OSError:
        com1 = None
        time.sleep(0.05)
if com1 is None:
    qemu.kill()
    sys.exit("couldn't connect to the serial port")


def copy_serial():
    with open(serial, "ab", buffering=0) as f:
        while True:
            try:
                data = com1.recv(4096)
            except OSError:
                return
            if not data:
                return
            f.write(data)


threading.Thread(target=copy_serial, daemon=True).start()
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def raw_text():
    try:
        with open(serial, "rb") as f:
            return f.read().decode("utf-8", "replace").replace("\r", "")
    except FileNotFoundError:
        return ""


def log_text():
    """What the serial port showed, without the colour codes."""
    return ANSI.sub("", raw_text())


def wait_for(text, after=0, timeout=150):
    """Waits until `text` (a string or regex) shows up in the serial log after position `after`."""
    end = time.time() + timeout
    while time.time() < end:
        log = log_text()
        found = re.search(text, log[after:]) if isinstance(text, re.Pattern) else (text in log[after:])
        if found:
            return log
        if qemu.poll() is not None:
            break
        time.sleep(0.2)
    return None


def check(ok, what):
    global failures
    print(("[PASS] " if ok else "[FAIL] ") + what, flush=True)
    if not ok:
        failures += 1


# QEMU's monitor, over a unix socket
mon = None
for _ in range(100):
    try:
        mon = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        mon.connect(monitor)
        break
    except OSError:
        time.sleep(0.1)


def hmp(line):
    mon.sendall((line + "\n").encode())
    data = b""
    mon.settimeout(10)
    while not data.endswith(b"(qemu) "):
        chunk = mon.recv(4096)
        if not chunk:
            break
        data += chunk
    return data.decode("utf-8", "replace")


hmp("info version")  # reads the banner and first prompt

KEYS = {" ": "spc", "\n": "ret", "-": "minus", "=": "equal", ".": "dot", ",": "comma", "/": "slash",
        ";": "semicolon", "'": "apostrophe", "[": "bracket_left", "]": "bracket_right", "\\": "backslash",
        "`": "grave_accent", "\b": "backspace",
        "|": "shift-less", ">": "shift-dot", "<": "shift-comma"}       # UK layout: | is shift + the key by left shift


def press(key):
    hmp("sendkey " + key)
    time.sleep(0.06)


def type_text(text):
    for ch in text:
        if ch.isalpha() and ch.isupper():
            press("shift-" + ch.lower())
        elif ch.isalnum():
            press(ch)
        else:
            press(KEYS[ch])


def run(command, expect, what, timeout=30):
    start = len(log_text())
    type_text(command + "\n")
    log = wait_for(expect, start, timeout)
    check(log is not None, what)
    return log[start:] if log else log_text()[start:]


def png_bytes(pixels, width, height):
    rows = b"".join(b"\x00" + pixels[y * width * 3:(y + 1) * width * 3] for y in range(height))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def print_small(pixels, width, height, name):
    """Prints a half-size copy as base64, so the screen can be seen from the CI log alone."""
    import base64
    w2, h2 = width // 2, height // 2
    small = bytearray()
    for y in range(h2):
        row = pixels[(y * 2) * width * 3:(y * 2 + 1) * width * 3]
        for x in range(w2):
            small += row[x * 6:x * 6 + 3]
    print(f"SCREENSHOT {name} {w2}x{h2} " + base64.b64encode(png_bytes(bytes(small), w2, h2)).decode(), flush=True)


def screenshot(name):
    """Saves the screen as PNG (QEMU writes PPM; this converts it with nothing but the standard library)."""
    ppm = os.path.join(out, name + ".ppm")
    hmp("screendump " + ppm)
    time.sleep(0.5)
    with open(ppm, "rb") as f:
        data = f.read()
    parts = data.split(b"\n", 3)
    width, height = map(int, parts[1].split())
    pixels = parts[3]
    with open(os.path.join(out, name + ".png"), "wb") as f:
        f.write(png_bytes(pixels, width, height))
    os.remove(ppm)
    return pixels, width, height


try:
    boot = wait_for("rbi> ")
    check(boot is not None, f"booted to the rbi> prompt on {firmware.upper()}")
    if boot is None:
        print(log_text())
        sys.exit(1)
    for line in ("Serial COM1 and the E_DX Rose screen are up", "MiB free, in 4 KiB pages",
                 "Kernel heap: kmalloc and kfree passed their self-test", "Interrupt table loaded", "Timer at 100 Hz"):
        check(line in boot, "boot log: " + line)
    check("The timer isn't ticking" not in boot, "the timer ticks")
    check("Mouse: a PS/2 mouse answered." in boot, "boot log: the PS/2 mouse answered")

    pixels, w, h = screenshot(f"{firmware}-boot")
    rose = bytes([0xF4, 0x72, 0xB6])
    check(pixels[0:3] == rose, "the E_DX Rose accent bar is at the top of the screen")
    bg = bytes([0x18, 0x13, 0x1D])
    check(pixels[(h - 2) * w * 3:(h - 2) * w * 3 + 3] == bg, "the background is E_DX Rose")

    run("help", "reboot       restart the machine", "help lists the commands")
    run("about", "Part of RBI OS", "about")
    out_mem = run("mem", re.compile(r"Kernel heap: +\d+ blocks"), "mem reports memory and the kernel heap")
    m = re.search(r"(\d+) MiB free of (\d+) MiB", out_mem)
    check(m is not None and 200 <= int(m.group(2)) <= 260 and 0 < int(m.group(1)) <= int(m.group(2)),
          f"mem matches QEMU's 256 MiB ({m.group(0) if m else 'nothing'})")
    run("cpuinfo", re.compile(r"Vendor:  \w+"), "cpuinfo reads the CPU's maker")

    first = run("uptime", re.compile(r"\((\d+) ticks"), "uptime")
    time.sleep(1.5)
    second = run("uptime", re.compile(r"\((\d+) ticks"), "uptime again")
    t1 = int(re.search(r"\((\d+) ticks", first).group(1))
    t2 = int(re.search(r"\((\d+) ticks", second).group(1))
    check(t2 - t1 >= 100, f"the timer runs at about 100 Hz ({t2 - t1} ticks over 1.5 s or more)")

    run("echo Hello from RBIScript", "\nHello from RBIScript\n", "echo, with capitals through shift")

    # files, typed on the real keyboard (the slash, dot and minus keys; > is shift+dot)
    check("Filesystem: / is ready" in boot, "boot log: the filesystem is up")
    run("ls", re.compile(r"etc/\s+home/\s+tmp/"), "ls shows the first folders")
    run("cat /etc/motd", "Welcome to the RBI Kernel. Files live in memory", "cat shows /etc/motd")
    run("cd /home", "rbi /home> ", "cd changes the prompt")
    run("mkdir matta", "rbi /home> ", "mkdir")
    run("cd matta", "rbi /home/matta> ", "cd into the new folder")
    start = len(log_text())
    type_text("echo baa ")
    press("shift-dot")
    type_text(" sheep.txt")
    press("ret")
    check(wait_for("rbi /home/matta> ", start, 20) is not None, "echo TEXT > FILE")
    run("cat sheep.txt", "\nbaa\n", "the file holds what was written")
    run("ls", re.compile(r"sheep\.txt +4 bytes"), "ls shows the file and its size")
    run("rm sheep.txt", "rbi /home/matta> ", "rm")
    run("ls", "(empty)", "the folder is empty again")
    run("rm /home", "that folder is in use", "the folder you are in can't be removed")
    run("cd", "rbi> ", "cd alone goes back to /")
    out_files = run("mem", re.compile(r"Files: +\d+ folders and files"), "mem counts the files")

    # The real date and time, read from the (virtual) PC's clock, which QEMU sets to the host's UTC time.
    import calendar
    check("Clock: 20" in boot, "boot log: the PC's clock was read")
    out_d = run("date", re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC"), "date shows the date and time")
    m = re.search(r"(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d) UTC", out_d)
    off = abs(calendar.timegm(tuple(int(x) for x in m.groups())) - time.time()) if m else None
    check(off is not None and off < 120, f"date is the real time (within {off:.0f} s of this machine's clock)" if off is not None else "date is the real time")

    # The boot disk: an archive Limine loads with the kernel, unpacked into / at boot. /bin comes from it.
    m = re.search(r"Boot disk: (\d+) files unpacked into / \((\d+) KiB\)\.", boot)
    check(m is not None and int(m.group(1)) >= 13, f"bootdisk: the kernel unpacked its boot disk ({m.group(0) if m else 'no such line'})")
    check("No boot disk archive" not in boot and "left out or damaged" not in boot, "bootdisk: nothing in it was left out or damaged")
    run("cat /etc/welcome", "This file came from the boot disk", "bootdisk: a file from the disk's own folder is in /etc")
    run("cat /home/readme.txt", "/home is yours", "bootdisk: and one in /home")

    # Programs: outside the kernel, in Ring 3, each in its own address space, asking through system calls.
    check("Programs run in Ring 3" in boot, "boot log: Ring 3 is set up and the programs are in /bin")
    run("ls /bin", re.compile(r"chello +\d+ bytes\s+(cl\w+ +\d+ bytes\s+)*crash +\d+ bytes\s+echo +\d+ bytes\s+env +\d+ bytes\s+hello +\d+ bytes"), "/bin holds the programs")
    out_hello = run("hello", "fib(20) = 6765 with its own stack, in its own address space.\nrbi> ",
                    "usermode: a program runs in Ring 3, prints through a system call, and exits back to the shell")
    check("Hello from Ring 3!" in out_hello and "KERNEL PANIC" not in log_text(), "usermode: its output is whole and the kernel is fine")
    out_c = run("chello one two", "[chello ended with exit code 7]",
                "linux_hello: a static Linux program built by gcc runs unchanged, and its exit code comes back")
    check("Arguments: [chello] [one] [two]" in out_c, "linux_hello: it got its arguments")
    m = re.search(r"(\d+) of (\d+) checks passed", out_c)
    check(m is not None and m.group(1) == m.group(2) and "WRONG" not in out_c,
          f"linux_hello: all its own checks passed ({m.group(0) if m else 'no count'}): data, bss, SSE, brk, mmap, files, bad pointers")
    check(re.search(r"system RBI [\d.]+ on x86_64", out_c) is not None, "linux_hello: uname names the RBI Kernel")
    run("cat /tmp/from-c.txt", "\nwritten by a C program\n", "the file the C program wrote is in the filesystem")
    run("crash", "crash was stopped: it touched memory it hasn't got, at address 0x10. The kernel is fine.",
        "a program that writes to memory it hasn't got is stopped")
    run("echo still here", "\nstill here\n", "the shell carries on after a program crashes")
    start = len(log_text())
    type_text("chello ask\n")
    check(wait_for("What's your name? ", start, 20) is not None, "a program waits for the keyboard (read)")
    type_text("mattx\ba\n")
    check(wait_for("Hello, matta! Nice to meet you.", start, 20) is not None, "it reads a typed line, with Backspace")
    start = len(log_text())
    type_text("chello spin\n")
    check(wait_for("Press Ctrl+C to stop me.", start, 20) is not None, "a program that never ends starts")
    time.sleep(0.5)
    press("ctrl-c")
    check(wait_for("chello was stopped by Ctrl+C.", start, 20) is not None, "Ctrl+C stops a program that never ends")
    run("run /etc/motd", "it isn't a program", "run refuses a file that isn't a program")

    # Several tasks at once: fork, wait, pipes, exec, sleeping, and the timer sharing the CPU out.
    out_t = run("tasks", re.compile(r"\d+ of \d+ checks passed\.\nrbi> "), "sched: the tasks program runs to the end", timeout=90)
    m = re.search(r"(\d+) of (\d+) checks passed", out_t)
    check(m is not None and m.group(1) == m.group(2) and int(m.group(2)) >= 13 and "WRONG" not in out_t,
          f"sched: all its checks passed ({m.group(0) if m else 'no count'}): fork, wait, pipes, exec, sleep, a spinning child, a full task table")
    for line in ("fork makes a child, and wait gets its exit code", "100,000 bytes through a 4 KiB pipe, in order",
                 "a child that spins for ever doesn't stop me", "three children sleep 200 ms each at the same time",
                 "a child becomes /bin/hello (exec) and I read what it printed through a pipe"):
        check("  ok    " + line in out_t, "sched: " + line)
    check("KERNEL PANIC" not in log_text(), "sched: the kernel is fine")
    run("echo after tasks", "\nafter tasks\n", "the shell carries on after tasks")

    # A program that tries to break the kernel: all the memory, files, descriptors; faults of every kind; nonsense calls.
    out_s = run("stress", re.compile(r"\d+ of \d+ checks passed\.\n(\[stress ended.*\]\n)?rbi> "), "stress: runs to the end", timeout=300)
    if "checks passed." not in out_s:       # stuck: stop everything, so the checks after this one still mean something
        press("ctrl-c")
        press("ctrl-c")
        time.sleep(1.5)
    m = re.search(r"(\d+) of (\d+) checks passed", out_s)
    check(m is not None and m.group(1) == m.group(2) and int(m.group(2)) >= 14 and "WRONG" not in out_s,
          f"stress: the kernel held ({m.group(0) if m else 'no count'}): memory, a file and descriptors used up; six kinds of fault; every system call number with nonsense")
    check("KERNEL PANIC" not in log_text(), "stress: no kernel panic")
    took = re.search(r"took (\d+) MiB", out_s)
    check(took is not None and 150 <= int(took.group(1)) <= 256, f"stress: it really took nearly all the memory ({took.group(1) if took else '?'} MiB of 256)")
    run("hello", "in its own address space.\nrbi> ", "stress: programs still run afterwards")

    # A shell and tools that are programs themselves: sh, ls, cat, wc, echo, all in Ring 3.
    run("sh", "rbi$ ", "userland: sh starts, a shell running in Ring 3")
    run("echo one two | wc", "\n1 2 8\nrbi$ ", "userland: echo one two | wc, two programs joined by a pipe")
    run("hello | wc", re.compile(r"\n2 \d+ \d+\nrbi\$ "), "userland: hello | wc counts hello's two lines")
    out_ls = run("ls /bin", re.compile(r"cat\n(.|\n)*sh\n(.|\n)*wc\nrbi\$ "), "userland: ls lists /bin")
    check(all("\n" + name + "\n" in out_ls for name in ("cat", "chello", "clock", "crash", "echo", "env", "hello", "ls", "paint", "sh", "stress", "tasks", "wc")),
          "userland: every program is in /bin")
    run("echo saved by sh > /tmp/s.txt", "rbi$ ", "userland: > sends output to a file")
    run("cat /tmp/s.txt", "\nsaved by sh\nrbi$ ", "userland: cat shows it")
    run("echo more >> /tmp/s.txt", "rbi$ ", "userland: >> adds to the end")
    run("cat < /tmp/s.txt | cat | wc", "\n2 4 17\nrbi$ ", "userland: < reads from a file, through two pipes")
    out_env = run("env", "rbi$ ", "userland: env runs")
    check("\nPATH=/bin\n" in out_env and "\nHOME=/home\n" in out_env, "userland: programs get an environment (PATH and HOME), passed on by sh")
    run("cd /tmp", "rbi$ ", "userland: cd")
    run("pwd", "\n/tmp\nrbi$ ", "userland: pwd")
    run("ls", re.compile(r"from-c\.txt\ns\.txt\nrbi\$ "), "userland: ls of the folder the shell is in")
    run("nosuch", "sh: nosuch: there's no program with that name.", "userland: an unknown program is named")
    run("crash", "rbi$ ", "userland: a program that crashes doesn't take the shell with it")
    run("echo a |", "a | needs a program on each side", "userland: a broken line is explained")
    print_small(*screenshot(f"{firmware}-userland"), f"{firmware}-userland")
    start = len(log_text())
    type_text("chello spin\n")
    check(wait_for("Press Ctrl+C to stop me.", start, 20) is not None, "userland: a program that never ends, started from sh")
    time.sleep(0.5)
    press("ctrl-c")
    check(wait_for("^C\nrbi$ ", start, 20) is not None, "userland: Ctrl+C stops the program sh is running, and sh is still there")
    time.sleep(1.2)             # a second Ctrl+C within a second would stop sh as well
    run("echo still in sh", "\nstill in sh\nrbi$ ", "userland: sh carries on after Ctrl+C")

    # Programs linked against a real C library (musl), when the image was built with musl-gcc around.
    has_avx = "Floating point: SSE and AVX" in boot
    check(("Floating point: SSE and AVX" in boot) == (firmware == "uefi"),
          "boot log: AVX is on exactly where the virtual CPU has it (the UEFI run), SSE alone on the other")
    if "clib\n" in out_ls:
        for prog, kind in (("clib", "fixed addresses"), ("clibpie", "a static position-independent program")):
            start = len(log_text())
            type_text(prog + " one\n")
            log = wait_for(re.compile(r"(\d+ of \d+ checks passed\.|was stopped: invalid opcode.*\])\nrbi\$ "), start, 90)
            out_libc = (log or log_text())[start:]
            vex = re.search(r"invalid opcode at \S+, bytes (c4|c5) ", out_libc)
            if vex and not has_avx:
                # The musl this image was linked with was built for newer CPUs (x86-64-v3: AVX2 and BMI), as some
                # distributions now build everything; this virtual CPU is a plain x86-64 one.
                print(f"[SKIP] libc: {prog} needs a newer CPU than this one (the musl it was linked with is built for x86-64-v3). The kernel stopped it cleanly.", flush=True)
                continue
            check("checks passed." in out_libc, f"libc: {prog} ({kind}) runs to the end")
            m = re.search(r"(\d+) of (\d+) checks passed", out_libc)
            check(m is not None and m.group(1) == m.group(2) and int(m.group(2)) >= 11 and "WRONG" not in out_libc,
                  f"libc: {prog}: all its checks passed ({m.group(0) if m else 'no count'}): printf, malloc, stdio files, qsort, readdir, fork, pipes, usleep, execlp")
            check("hasn't got yet" not in out_libc, f"libc: {prog} asked for no system call the kernel lacks")
            check(f'I was started as "{prog}" with 1 argument.' in out_libc, f"libc: {prog} got its arguments")
    else:
        print("[SKIP] libc: no musl-gcc when the image was built, so clib isn't in /bin", flush=True)
    run("exit 0", "\nrbi> ", "userland: exit goes back to the kernel's shell, which is still in /")
    before = run("mem", re.compile(r"Pages \(4 KiB\): +(\d+) free"), "mem")
    for _ in range(3):
        run("run /bin/hello", "in its own address space.\nrbi> ", "run PATH runs a program by its path")
    run("crash", "The kernel is fine.", "crash, once more")
    after = run("mem", re.compile(r"Pages \(4 KiB\): +(\d+) free"), "mem again")
    free1 = re.search(r"Pages \(4 KiB\): +(\d+) free", before).group(1)
    free2 = re.search(r"Pages \(4 KiB\): +(\d+) free", after).group(1)
    check(free1 == free2, f"a program's memory is all given back when it ends ({free1} pages free before four runs, {free2} after)")
    print_small(*screenshot(f"{firmware}-programs"), f"{firmware}-programs")
    # The desktop: windows, a Start menu, a terminal running sh, a file browser; driven with the keyboard and
    # with QEMU's PS/2 mouse, and checked on the serial port (the desktop notes what it does there) and in screenshots.
    def rgb(pixels, w, x, y):
        at = (y * w + x) * 3
        return (pixels[at] << 16) | (pixels[at + 1] << 8) | pixels[at + 2]

    def count_colour(pixels, w, x0, y0, x1, y1, colour):
        want = bytes([(colour >> 16) & 255, (colour >> 8) & 255, colour & 255])
        return sum(1 for y in range(y0, y1) for x in range(x0, x1, 2) if pixels[(y * w + x) * 3:(y * w + x) * 3 + 3] == want)

    start = len(log_text())
    type_text("desktop\n")
    log = wait_for(re.compile(r"\[desktop\] started \d+x\d+, terminal \d+x\d+ at \d+,\d+, mouse \d"), start, 40)
    m = re.search(r"\[desktop\] started (\d+)x(\d+), terminal (\d+)x(\d+) at (\d+),(\d+), mouse (\d)", (log or "")[start:])
    check(m is not None, "desktop: it starts (" + (m.group(0) if m else "no note on the serial port") + ")")
    if m:
        dw, dh, cols, rows, tx, ty, has_mouse = (int(v) for v in m.groups())
        check(has_mouse == 1, "desktop: the PS/2 mouse answered")
        check(wait_for("rbi$ ", start, 30) is not None, "desktop: sh, the Ring 3 shell, is running in the terminal window")
        time.sleep(1.0)
        shot, sw, sh_ = screenshot(f"{firmware}-desktop-start")
        check((sw, sh_) == (dw, dh), f"desktop: it fills the screen ({dw}x{dh})")
        check(rgb(shot, sw, sw - 1, 0) == 0x3B1F47, "desktop: the wallpaper is drawn (its top is plum)")
        check(rgb(shot, sw, sw // 2, sh_ - 1) == 0x261E2E, "desktop: the taskbar runs along the bottom")
        check(rgb(shot, sw, tx + 300, ty + 300) == 0x18131D, "desktop: the terminal window's body is where the desktop says it is")
        before_text = count_colour(shot, sw, tx, ty + 28, tx + cols * 16, ty + 28 + rows * 18, 0xFDF7FA)
        check(before_text > 40, f"desktop: the shell's greeting is drawn in the window ({before_text} text pixels sampled)")
        run("hello", "in its own address space.\nrbi$ ", "desktop: typing reaches sh, and a program runs in the terminal window")
        time.sleep(0.6)
        shot, sw, sh_ = screenshot(f"{firmware}-desktop-hello")
        after_text = count_colour(shot, sw, tx, ty + 28, tx + cols * 16, ty + 28 + rows * 18, 0xFDF7FA)
        check(after_text > before_text + 200, f"desktop: the program's output is drawn too ({before_text} then {after_text} text pixels)")

        pointer = [dw // 2, dh // 2]          # where the pointer is: the kernel starts it in the middle
        mouse_parts = has_mouse == 1
        if not mouse_parts:                   # no pointer: leave by the keyboard, so the checks after this still mean something
            press("ctrl-alt-backspace")
            wait_for("[desktop] left", start, 20)

        if mouse_parts:
            def move_to(x, y):
                while pointer[0] != x or pointer[1] != y:
                    dx = max(-100, min(100, x - pointer[0]))
                    dy = max(-100, min(100, y - pointer[1]))
                    hmp(f"mouse_move {dx} {dy}")
                    pointer[0] = max(0, min(dw - 1, pointer[0] + dx))
                    pointer[1] = max(0, min(dh - 1, pointer[1] + dy))
                    time.sleep(0.04)

            def click_at(x, y, expect, what):
                begin = len(log_text())
                move_to(x, y)
                time.sleep(0.15)
                hmp("mouse_button 1")
                time.sleep(0.15)
                hmp("mouse_button 0")
                got = wait_for(expect, begin, 20)
                check(got is not None, what)
                return (got or log_text())[begin:]

            menu_top = dh - 40 - (7 * 34 + 44)

            # A program with a window of its own: paint, started from the terminal, drawn in with the mouse.
            begin = len(log_text())
            type_text("paint\n")
            log = wait_for(re.compile(r"\[desktop\] window opened: Paint, 480 by 340, at \d+,\d+, by task \d+"), begin, 30)
            m2 = re.search(r"window opened: Paint, 480 by 340, at (\d+),(\d+)", (log or "")[begin:])
            check(m2 is not None, "windows: paint, typed in the terminal, opens a window of its own")
            if m2:
                cx, cy = int(m2.group(1)) + 1, int(m2.group(2)) + 28          # the top-left of its picture on the screen
                time.sleep(0.8)
                shot, sw, sh_ = screenshot(f"{firmware}-paint-empty")
                check(rgb(shot, sw, cx + 240, cy + 200) == 0xFDF7FA, "windows: the program's picture is on the screen (white paper)")
                check(rgb(shot, sw, cx + 17, cy + 15) == 0x18131D, "windows: and its toolbar's first colour")
                move_to(cx + 100, cy + 100)
                time.sleep(0.15)
                hmp("mouse_button 1")
                time.sleep(0.15)
                move_to(cx + 300, cy + 200)
                time.sleep(0.15)
                hmp("mouse_button 0")
                time.sleep(0.8)
                shot, sw, sh_ = screenshot(f"{firmware}-paint-line")
                # The test moves the mouse 100 at a time each way, so the stroke goes (100,100) to (200,200) to (300,200).
                check(all(rgb(shot, sw, cx + px, cy + py) == 0xF472B6 for px, py in ((100, 100), (150, 150), (200, 200), (250, 200), (298, 198))),   # the pointer itself covers (300,200)
                      "windows: dragging the mouse in it draws a pink line, start to end with no gaps between")
                check(rgb(shot, sw, cx + 400, cy + 100) == 0xFDF7FA, "windows: and nothing where the mouse didn't go")
                click_at(cx + 6 + 4 * 30 + 10, cy + 15, "[desktop] click at", "windows: a click on a colour in its toolbar")
                click_at(cx + 400, cy + 300, "[desktop] click at", "windows: a click on the paper")
                time.sleep(0.8)
                shot, sw, sh_ = screenshot(f"{firmware}-paint")
                check(rgb(shot, sw, cx + 398, cy + 298) == 0x86EFAC,   # beside the pointer, inside the brush
                      "windows: the click drew a dot in the colour picked (green)")
                print_small(shot, sw, sh_, f"{firmware}-paint")
                begin = len(log_text())
                press("q")
                check(wait_for("[desktop] window closed: Paint", begin, 20) is not None, "windows: the key q went to paint, which left, and its window closed")
                check(wait_for("paint: 2 strokes.", begin, 20) is not None and wait_for("rbi$ ", begin, 20) is not None, "windows: back in the terminal, paint reported its two strokes and sh has its prompt")

            # One from the Start menu: the clock.
            click_at(20, dh - 10, "[desktop] start menu opened", "windows: the Start menu")
            out_clock = click_at(60, menu_top + 42 + 4 * 34 + 10, re.compile(r"\[desktop\] window opened: Clock, 300 by 150, at \d+,\d+"), "windows: Clock in the Start menu starts the clock in a window")
            m3 = re.search(r"window opened: Clock, 300 by 150, at (\d+),(\d+)", out_clock)
            if m3:
                kx, ky = int(m3.group(1)), int(m3.group(2))
                time.sleep(1.5)
                shot, sw, sh_ = screenshot(f"{firmware}-clock")
                pink = count_colour(shot, sw, kx + 1, ky + 28, kx + 301, ky + 178, 0xF472B6)
                check(pink > 100, f"windows: the clock shows the time ({pink} pink pixels sampled)")
                click_at(kx + 302 - 10, ky + 10, "[desktop] window closed: Clock", "windows: its close button asks it to leave, and it does")
            run("echo sh is still here", "\nsh is still here\nrbi$ ", "windows: the terminal's shell carried on throughout")
            out_click = click_at(20, dh - 10, "[desktop] start menu opened", "desktop: a click on the Start button opens the Start menu")
            check(f"[desktop] click at 20,{dh - 10}" in out_click, "desktop: the pointer was exactly where the mouse was moved to")
            time.sleep(0.5)
            shot, sw, sh_ = screenshot(f"{firmware}-desktop-menu")
            check(rgb(shot, sw, 200, menu_top + 100) == 0x261E2E, "desktop: the Start menu is drawn above the Start button")
            click_at(60, menu_top + 42 + 34 + 10, "[desktop] menu: Files", "desktop: picking Files in the Start menu opens the file browser")
            fx, fy = dw - 420 - 40, 70
            click_at(fx + 30, fy + 28 + 34 + 5, "[desktop] files: opened /bin", "desktop: a click on bin/ in the file browser opens /bin")
            click_at(fx + 30, fy + 28 + 34 + 22 + 5, re.compile(r"\[desktop\] files: picked cat, \d+ bytes"), "desktop: a click on a file picks it")
            begin = len(log_text())
            move_to(fx + 100, fy + 10)
            time.sleep(0.15)
            hmp("mouse_button 1")
            time.sleep(0.15)
            move_to(fx + 100 - 230, fy + 10 + 140)
            time.sleep(0.15)
            hmp("mouse_button 0")
            check(wait_for(f"[desktop] moved Files to {fx - 230},{fy + 140}", begin, 20) is not None,
                  f"desktop: dragging the file browser by its title bar moves it, to exactly {fx - 230},{fy + 140}")
            time.sleep(0.6)
            shot, sw, sh_ = screenshot(f"{firmware}-desktop")
            check(rgb(shot, sw, fx - 230 + 200, fy + 140 + 200) in (0x18131D, 0x261E2E, 0x4A3757, 0xFDF7FA, 0xF472B6, 0x948999),
                  "desktop: the file browser is drawn at its new place, over the terminal")
            print_small(shot, sw, sh_, f"{firmware}-desktop")
            click_at(20, dh - 10, "[desktop] start menu opened", "desktop: the Start menu opens again")
            click_at(60, menu_top + 42 + 5 * 34 + 10, "[desktop] left", "desktop: Leave the desktop goes back to the kernel's shell")
        time.sleep(0.5)
        run("echo back from the desktop", "\nback from the desktop\n", "desktop: and it takes commands")
        # In again, and out by the keyboard alone: Ctrl+Alt+Backspace.
        begin = len(log_text())
        type_text("desktop\n")
        check(wait_for("[desktop] started", begin, 40) is not None and wait_for("rbi$ ", begin, 30) is not None, "desktop: it starts a second time")
        time.sleep(0.5)
        press("ctrl-alt-backspace")
        check(wait_for("[desktop] left", begin, 20) is not None, "desktop: Ctrl+Alt+Backspace leaves it without the mouse")
        time.sleep(0.5)
        run("echo and back again", "\nand back again\n", "desktop: and the kernel's shell is there again")
        check("KERNEL PANIC" not in log_text(), "desktop: no kernel panic")

    # UK layout: shift+2 is ", shift+3 is £, shift+' is @, the key by enter is #
    start = len(log_text())
    type_text("echo ")
    for key in ("shift-2", "h", "i", "shift-2", "spc", "shift-3", "5", "spc", "shift-apostrophe", "spc", "backslash"):
        press(key)
    press("ret")
    check(wait_for('\n"hi" £5 @ #\n', start, 20) is not None, 'UK keys: shift+2 is ", shift+3 is £, shift+\' is @')
    run("layout us", "Keyboard layout: US", "switch to the US layout")
    start = len(log_text())
    type_text("echo ")
    for key in ("shift-2", "shift-3", "spc", "shift-apostrophe"):
        press(key)
    press("ret")
    check(wait_for('\n@# "\n', start, 20) is not None, "US keys: shift+2 is @, shift+3 is #")
    run("layout uk", "Keyboard layout: UK", "back to UK")
    start = len(log_text())
    type_text("echo abcX\b\bd\n")
    check(wait_for("\nabd\n", start, 20) is not None, "backspace")
    run("dance", "Unknown command: dance", "unknown commands are named")
    print_small(*screenshot(f"{firmware}-shell"), f"{firmware}-shell")
    run("clear", "rbi> ", "clear")
    screenshot(f"{firmware}-clear")

    # Colours on the serial port, as RB-Term sees them: ESC [ 38;2;r;g;b m
    raw = raw_text()
    green = "\x1b[38;2;134;239;172m[ ok ] "
    check(green in raw, "the boot log's [ ok ] tags are E_DX Rose green on the serial port")
    check("\x1b[38;2;244;114;182mrbi> " in raw, "the prompt is E_DX Rose pink on the serial port")
    check("\x1b[2J\x1b[H" in raw, "clear clears a terminal on the serial port too")

    # Typing over the serial port, as RB-Term does: Return is CR, Backspace is DEL, arrows are ignored
    start = len(log_text())
    com1.sendall(b"echo over serial\r")
    check(wait_for("\nover serial\n", start, 20) is not None, "the shell takes commands typed on the serial port")
    start = len(log_text())
    com1.sendall(b"echo typo\x7f\x7fo\x1b[A!\r\n")
    check(wait_for("\ntyo!\n", start, 20) is not None, "serial Backspace (DEL) works, arrows are skipped, LF after CR too")
    start = len(log_text())
    com1.sendall(b"hello\r")
    check(wait_for("Hello from Ring 3!", start, 20) is not None, "programs run from the serial port too")
    start = len(log_text())
    com1.sendall(b"chello spin\r")
    check(wait_for("Press Ctrl+C to stop me.", start, 20) is not None, "a program that never ends, started from the serial port")
    time.sleep(0.3)
    com1.sendall(b"\x03")
    check(wait_for("chello was stopped by Ctrl+C.", start, 20) is not None, "Ctrl+C from a serial terminal stops it")
    start = len(log_text())
    com1.sendall(b"chello ask\r")
    check(wait_for("What's your name? ", start, 20) is not None, "a program asks for input over the serial port")
    com1.sendall(b"Maddie\r")
    check(wait_for("Hello, Maddie! Nice to meet you.", start, 20) is not None, "and reads the line typed there")
    start = len(log_text())
    com1.sendall(b"about\r")
    check(wait_for("Part of RBI OS", start, 20) is not None, "about, over the serial port")
    print_small(*screenshot(f"{firmware}-serial"), f"{firmware}-serial")
finally:
    qemu.kill()
    qemu.wait()
    with open(os.path.join(out, "serial.txt"), "w") as f:
        f.write(log_text())
    with open(os.path.join(out, "serial-ansi.txt"), "w") as f:
        f.write(raw_text())
    print(f"--- the serial port, {firmware.upper()} ---")
    print(log_text())
    print("--- end of the serial port ---")

print(f"{'All checks passed' if failures == 0 else str(failures) + ' check(s) failed'} on {firmware.upper()}.")
sys.exit(1 if failures else 0)
