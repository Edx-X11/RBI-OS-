#!/usr/bin/env python3
"""Builds the programs in user/ and gets them to the kernel two ways:

  * the boot disk (--disk OUT.tar): a tar archive of /bin with every program, plus the files under disk/. Limine
    loads it into memory with the kernel, and the kernel unpacks it into / when it starts.
  * kernel/programs.rbis: byte tables of a couple of small programs (hello and chello) built into the kernel
    itself, so the unit tests have programs to load and a kernel booted without its disk still has something
    to run.

  user/NAME.rbis   built with `rbis build --target linux`: a static Linux program
  user/NAME.c      built with gcc as a static Linux program with no C library (skipped, with a note, without gcc)
  user/libc/NAME.c built with musl-gcc against the musl C library, twice: NAME (fixed addresses) and NAMEpie
                   (a static position-independent program). Skipped, with a note, without musl-gcc
                   (Debian and Ubuntu: apt install musl-tools; Arch: pacman -S musl).

usage: embed-programs.py "RBIS COMMAND" [--disk OUT.tar] [--out PROGRAMS.rbis]
       e.g. embed-programs.py "java -jar /tmp/rbis.jar" --disk build/disk.tar
"""
import glob, io, os, shlex, shutil, subprocess, sys, tarfile, tempfile

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[1:]
rbis = shlex.split(args[0] if args and not args[0].startswith("--") else "rbis")
out = os.path.join(root, "kernel", "programs.rbis")
disk = None
for i, a in enumerate(args):
    if a == "--disk":
        disk = args[i + 1]
    if a == "--out":
        out = args[i + 1]
BUILT_IN = ("hello", "chello")      # the programs kept inside the kernel image as well
work = tempfile.mkdtemp()
programs = []
for src in sorted(glob.glob(os.path.join(root, "user", "*.rbis")) + glob.glob(os.path.join(root, "user", "*.c"))):
    name, kind = os.path.splitext(os.path.basename(src))
    exe = os.path.join(work, name)
    if kind == ".rbis":
        r = subprocess.run(rbis + ["build", src, "--target", "linux", "-o", exe], capture_output=True, text=True)
    else:
        gcc = shutil.which("gcc") or shutil.which("cc")
        if not gcc:
            print(f"embed-programs: no gcc here, so {name} (C) is left out.")
            continue
        r = subprocess.run([gcc, "-static", "-nostdlib", "-ffreestanding", "-fno-pie", "-no-pie", "-O2",
                            "-march=x86-64", "-mtune=generic",      # plain x86-64 (SSE2); the kernel has no AVX yet
                            "-fno-stack-protector", "-Wl,--build-id=none", "-I", os.path.join(root, "user"),
                            "-o", exe, src], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(exe):
        sys.exit(f"embed-programs: {src} didn't build:\n{r.stdout}{r.stderr}")
    programs.append((name, open(exe, "rb").read()))
musl = shutil.which("musl-gcc")
for src in sorted(glob.glob(os.path.join(root, "user", "libc", "*.c"))):
    name = os.path.splitext(os.path.basename(src))[0]
    if not musl:
        print(f"embed-programs: no musl-gcc here, so {name} (C with the musl library) is left out.")
        continue
    for suffix, flags in (("", ["-static", "-fno-pie", "-no-pie"]), ("pie", ["-static-pie", "-fpie"])):
        exe = os.path.join(work, name + suffix)
        r = subprocess.run([musl, *flags, "-O2", "-march=x86-64", "-mtune=generic", "-s", "-o", exe, src],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(exe):
            sys.exit(f"embed-programs: {src} didn't build with musl-gcc {' '.join(flags)}:\n{r.stdout}{r.stderr}")
        programs.append((name + suffix, open(exe, "rb").read()))
programs.sort()
shutil.rmtree(work)

if disk:
    # The boot disk: /bin with every program, then whatever is under disk/ in the repository, as a plain ustar
    # archive. Names are sorted and times fixed, so the same sources always make the same archive.
    def add(tar, name, data, mode):
        info = tarfile.TarInfo(name)
        info.size = len(data)
        info.mode = mode
        info.mtime = 0
        info.uname = info.gname = "root"
        tar.addfile(info, io.BytesIO(data))

    os.makedirs(os.path.dirname(os.path.abspath(disk)), exist_ok=True)
    extra = 0
    with tarfile.open(disk, "w", format=tarfile.USTAR_FORMAT) as tar:
        for name, data in programs:
            add(tar, "bin/" + name, data, 0o755)
        base = os.path.join(root, "disk")
        for folder, _, files in sorted(os.walk(base)):
            for f in sorted(files):
                path = os.path.join(folder, f)
                add(tar, os.path.relpath(path, base).replace(os.sep, "/"), open(path, "rb").read(), 0o644)
                extra += 1
    print(f"embed-programs: boot disk {os.path.relpath(disk, root)}: {len(programs)} programs in /bin and {extra} other "
          f"file{'' if extra == 1 else 's'}, {os.path.getsize(disk):,} bytes")

everything = programs
programs = [(n, d) for n, d in programs if n in BUILT_IN]

lines = ["// kernel/programs.rbis: made by tools/embed-programs.py from user/. Don't edit; it isn't kept in git.",
         "",
         "const PROGRAM_NAMES: list<string> = [" + ", ".join(f'"{n}"' for n, _ in programs) + "]",
         "const PROGRAM_SIZES: list<u32> = [" + ", ".join(str(len(d)) for _, d in programs) + "]", ""]
for i, (name, data) in enumerate(programs):
    lines.append(f"const PROGRAM_{i}: list<u8> = [")
    for at in range(0, len(data), 32):
        lines.append("    " + ", ".join(str(b) for b in data[at:at + 32]) + ",")
    lines[-1] = lines[-1].rstrip(",")
    lines.append("]")
    lines.append("")
lines.append("// Where program i's bytes are.")
lines.append("fn program_bytes(i) {")
lines.append("    return match i {")
for i in range(len(programs)):
    lines.append(f"        {i} => PROGRAM_{i} as *u8,")
lines.append("        _ => 0 as *u8")
lines.append("    }")
lines.append("}")
open(out, "w").write("\n".join(lines) + "\n")
print("embed-programs: built " + ", ".join(f"{n} ({len(d):,} bytes)" for n, d in everything))
print("embed-programs: " + ", ".join(n for n, _ in programs) + f" built into the kernel -> {os.path.relpath(out, root)}")
