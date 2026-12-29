#!/usr/bin/env python3
"""Builds the programs in user/ and writes them into kernel/programs.rbis as byte tables, so the kernel can put
them in /bin when it starts. (Until the kernel reads a disk, this is how programs get on board.)

  user/NAME.rbis   built with `rbis build --target linux`: a static Linux program
  user/NAME.c      built with gcc as a static Linux program with no C library (skipped, with a note, without gcc)
  user/libc/NAME.c built with musl-gcc against the musl C library, twice: NAME (fixed addresses) and NAMEpie
                   (a static position-independent program). Skipped, with a note, without musl-gcc
                   (Debian and Ubuntu: apt install musl-tools; Arch: pacman -S musl).

usage: embed-programs.py "RBIS COMMAND" [OUT.rbis]      e.g. embed-programs.py "java -jar /tmp/rbis.jar"
"""
import glob, os, shlex, shutil, subprocess, sys, tempfile

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rbis = shlex.split(sys.argv[1] if len(sys.argv) > 1 else "rbis")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(root, "kernel", "programs.rbis")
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
print("embed-programs: " + ", ".join(f"{n} ({len(d):,} bytes)" for n, d in programs) + f" -> {os.path.relpath(out, root)}")
