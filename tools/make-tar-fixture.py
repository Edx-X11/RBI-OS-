#!/usr/bin/env python3
"""Writes tests/unit/tar_fixture.rbis: a small tar archive as a byte table, for tar_test. It holds the awkward
cases on purpose: a folder entry, files in folders that have no entry of their own, an empty file, a file over
three blocks, a path long enough to need the header's prefix field, a "./" name, a file that replaces one already
there, and four entries that must be left out (a link, a name that climbs out with "..", a name too long for the
filesystem, a device). The same input always gives the same bytes; rerun it only when the cases change."""
import io, os, tarfile

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests", "unit", "tar_fixture.rbis")
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tar:
    def entry(name, data=b"", kind=tarfile.REGTYPE, link=""):
        info = tarfile.TarInfo(name)
        info.size = len(data)
        info.type = kind
        info.linkname = link
        info.mtime = 0
        info.mode = 0o755 if kind == tarfile.DIRTYPE else 0o644
        tar.addfile(info, io.BytesIO(data))

    entry("etc/", kind=tarfile.DIRTYPE)
    entry("etc/hello.txt", b"hello from the archive\n")
    entry("bin/tool", bytes(i % 251 for i in range(1500)))
    entry("deep/a/b/c.txt", b"no folder entries came before me\n")
    entry("empty")
    entry("./dot/file", b"dot\n")
    entry("link", kind=tarfile.SYMTYPE, link="etc/hello.txt")
    entry("../escape", b"out\n")
    entry("a-name-that-is-far-too-long-for-this-filesystem.txt", b"long\n")
    entry("dev", kind=tarfile.CHRTYPE)
    entry("/".join(f"folder-number-{i}" for i in range(8)) + "/far.txt", b"a long way down\n")
    entry("etc/motd", b"a new message of the day\n")
data = buf.getvalue()
lines = ["// tests/unit/tar_fixture.rbis: made by tools/make-tar-fixture.py. A tar archive for tar_test, as bytes.", "",
         "const TAR_FIXTURE: list<u8> = ["]
for at in range(0, len(data), 32):
    lines.append("    " + ", ".join(str(b) for b in data[at:at + 32]) + ",")
lines[-1] = lines[-1].rstrip(",")
lines.append("]")
open(out, "w").write("\n".join(lines) + "\n")
print(f"{len(data)} bytes -> {os.path.relpath(out)}")
