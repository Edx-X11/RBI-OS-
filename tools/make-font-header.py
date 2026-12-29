#!/usr/bin/env python3
"""Writes user/rbifont.h from kernel/font8x8.rbis, so programs draw text with the kernel's own font.
Run it again if the font changes."""
import os, re

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(root, "kernel", "font8x8.rbis")).read()
vals = re.findall(r"^\s+(0x[0-9A-Fa-f]{16}),?\s*//", src, re.M)
assert len(vals) == 95, f"expected 95 glyphs, found {len(vals)}"
out = ["/* user/rbifont.h: the RBI Kernel's 8x8 font for programs, made from kernel/font8x8.rbis by",
       "   tools/make-font-header.py. Each number is 8 rows of 8 dots, top row in the highest byte. (BSD-2-Clause) */",
       "#ifndef RBIFONT_H", "#define RBIFONT_H", "", "static const unsigned long rbi_font[95] = {"]
for i in range(0, 95, 4):
    out.append("    " + ", ".join(v + "UL" for v in vals[i:i + 4]) + ",")
out[-1] = out[-1].rstrip(",")
out += ["};", "", "#endif", ""]
open(os.path.join(root, "user", "rbifont.h"), "w").write("\n".join(out))
print("user/rbifont.h written")
