#!/usr/bin/env python3
"""
Builds the RBI OS website, os.etworks.xyz (GitHub Pages), into _site/.

  python3 site/build.py [--release release.json] [--boot boot.png] [--shell shell.png] [--serial serial.txt] [--out _site]

--release  GitHub's JSON for the latest release (optional; without it the page says the first release is coming)
--boot, --shell, --serial
           screenshots and the serial session from tests/qemu_test.py, run by the build that makes the site, so the
           home page shows the RBI Kernel as it really is (optional)

The guide pages come from wiki/*.md, so the site and the wiki never disagree. Kernel code is highlighted the way
script.etworks.xyz highlights RBIScript. Needs Python 3.10+ and the `markdown` package.
"""
import argparse
import html
import json
import re
import shutil
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
REPO = "Edx-X11/RBI-OS-"
SITE_URL = "https://os.etworks.xyz/"
RELEASES = f"https://github.com/{REPO}/releases"

GUIDE = [  # (wiki file, page, nav title, description, group)
    ("Getting-Started.md", "getting-started.html", "Get started",
     "Boot the RBI Kernel in QEMU, VirtualBox or VMware, try it on a PC, or build it yourself.", "Learn"),
    ("Using-the-Shell.md", "shell.html", "Using the shell",
     "The rbi> shell's commands, typing, the UK and US keyboard layouts, the serial port and kernel panics.", "Learn"),
    ("Programs.md", "programs.html", "Programs",
     "Programs run outside the RBI Kernel, in Ring 3, with Linux's system call numbers: what runs, how, and the limits.", "Learn"),
    ("Desktop.md", "desktop.html", "The desktop",
     "The RBI Kernel's desktop: windows you can drag, a taskbar with a Start menu, a terminal and a file browser.", "Learn"),
    ("How-It-Works.md", "how-it-works.html", "How it works",
     "From power-on to the prompt: Limine, the screen, interrupts, the timer, the keyboard, memory and the shell.", "The RBI Kernel"),
    ("Writing-Kernel-Code.md", "writing-code.html", "Writing kernel code",
     "Add a shell command or a driver to the RBI Kernel, try it as a Linux program, then boot it.", "The RBI Kernel"),
    ("Testing.md", "testing.html", "Testing",
     "Unit tests that run the kernel's logic on Linux, and QEMU tests that type into the shell on BIOS and UEFI.", "The RBI Kernel"),
    ("Secure-Boot.md", "secure-boot.html", "Secure Boot",
     "Sign the RBI Kernel image for PCs with Secure Boot on: hash-pinned kernel and config, a signed Limine.", "The RBI Kernel"),
    ("RBI-OS-Distribution.md", "distribution.html", "RBI OS distribution",
     "RBI OS on CachyOS: what you get, how the installer is set up, how CI tests it, and where to download it.", "Project"),
    ("Live-ISO.md", "live.html", "RBI OS live",
     "The Arch-based live preview, how its installer works, and how it differs from the CachyOS profile.", "Project"),
    ("Roadmap.md", "roadmap.html", "Roadmap",
     "What's done and what's next for the RBI Kernel and RBI OS, one tested step at a time.", "Project"),
    ("FAQ.md", "faq.html", "FAQ",
     "Answers about RBI OS and the RBI Kernel: what it is, real hardware, Linux code, and fixes for common problems.", "Project"),
]
WIKI_LINKS = {Path(f).stem.replace("-", " "): page for f, page, _, _, _ in GUIDE}
WIKI_LINKS["Home"] = "index.html"

# ============================================================================================== highlighting
# The same highlighter as script.etworks.xyz: kernel code is RBIScript.

KEYWORDS = set("""if else unless match for in while loop break continue return try catch finally throw defer using
after spawn await expect on send rule when with""".split())
# select ... from ... where ...: only keywords when they aren't a method name (.where, .select)
QUERY = set("""select distinct from where group by into having order desc asc limit offset""".split())
DECL = set("""let var const fn class struct enum interface impl type behavior view state script supervisor service fuzz grain dialect platform app uses extern layout packed peg init body import as is
implements extends static pub priv readonly mut unsafe coroutine chan test bench new and or not timeout""".split())
TYPES = set("""Int Float String Bool List Map Table Any Void Symbol Path Fn Tuple Range Dec int float string str bool
list map table any void dec u8 u16 u32 u64 i8 i16 i32 i64 f32 f64""".split())
CONSTS = {"true", "false", "null"}
SELFS = {"self", "this", "super", "it", "wrapped"}

TOKEN = re.compile(r"""
  (?P<comment>//[^\n]*|/\*.*?\*/)
| (?P<shell>^[ \t]*\$[ \t][^\n]*)
| (?P<string>\$?p?"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
| (?P<cmd>`[^`\n]*`)
| (?P<deco>@[A-Za-z_]\w*)
| (?P<num>\b0x[0-9A-Fa-f_]+\b|\b\d[\d_]*(?:\.\d[\d_]*)?d?(?:<[A-Za-z_]\w*>)?)
| (?P<symbol>(?<![\w)\]]):[A-Za-z_]\w*)
| (?P<env>\$[A-Za-z_]\w*)
| (?P<word>[A-Za-z_]\w*!?)
| (?P<op>\|>|=>|->|<-|\?\?|\?\.|\.\.<?|==|!=|<=|>=|&&|\|\||[-+*/%=<>!&|^~?])
""", re.X | re.S | re.M)


def highlight(code: str) -> str:
    out = []
    pos = 0
    for m in TOKEN.finditer(code):
        out.append(html.escape(code[pos:m.start()]))
        kind = m.lastgroup
        text = m.group()
        cls = None
        if kind == "word":
            after = code[m.end():m.end() + 1]
            before = code[m.start() - 1:m.start()] if m.start() else ""
            if text in KEYWORDS or (text in QUERY and before != "." and after != "("):
                cls = "k"
            elif text in DECL:
                cls = "d"
            elif text in TYPES:
                cls = "t"
            elif text in CONSTS:
                cls = "c"
            elif text in SELFS:
                cls = "s"
            elif after == "(" or text.endswith("!"):
                cls = "f"
            elif text[0].isupper():
                cls = "t"
        else:
            cls = {"comment": "cm", "shell": "sh", "string": "str", "cmd": "sh", "deco": "dec", "num": "n",
                   "symbol": "sym", "env": "env", "op": "o"}[kind]
        if kind == "string":
            body = html.escape(text)
            body = re.sub(r"(\{[^{}]+\})", r'<span class="ip">\1</span>', body) if not text.startswith("'") else body
            out.append(f'<span class="str">{body}</span>')
        elif cls:
            out.append(f'<span class="{cls}">{html.escape(text)}</span>')
        else:
            out.append(html.escape(text))
        pos = m.end()
    out.append(html.escape(code[pos:]))
    return "".join(out)


def code_block(code: str, lang: str = "rbis") -> str:
    inner = highlight(code) if lang in ("rbis", "rbiscript", "") else html.escape(code)
    label = {"rbis": "rbis", "sh": "shell", "powershell": "PowerShell", "": "rbis", "text": "output"}.get(lang, lang)
    return f'<div class="code"><span class="code-lang">{html.escape(label)}</span><pre><code>{inner}</code></pre></div>'


FENCE = re.compile(r"^```([\w-]*)\n(.*?)^```\s*$", re.M | re.S)


def render_markdown(text: str) -> str:
    blocks = {}

    def stash(m):
        key = f"CODEBLOCK{len(blocks)}X"
        blocks[key] = code_block(m.group(2).rstrip("\n"), m.group(1).replace("-fragment", "").replace("-bare", ""))  # rbis-fragment: not checked; rbis-bare: built
        return f"\n{key}\n"

    text = FENCE.sub(stash, text)
    # GitHub wiki style: [[Link text|Page-Name]]
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]",
                  lambda m: f"[{m.group(1)}]({WIKI_LINKS.get(m.group(2).replace('-', ' '), '#')})", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", lambda m: f"[{m.group(1)}]({WIKI_LINKS.get(m.group(1), '#')})", text)
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists", "toc"],
                             extension_configs={"toc": {"permalink": False}})
    for key, value in blocks.items():
        body = body.replace(f"<p>{key}</p>", value).replace(key, value)
    # inline code in tables and text gets the mono font from CSS; external links open normally
    return body



# ============================================================================================== pages

def esc(s: str) -> str:
    return html.escape(s, quote=True)


def jsonld(rel: dict | None) -> str:
    data = {
        "@context": "https://schema.org", "@type": "SoftwareApplication", "@id": SITE_URL + "#app",
        "name": "RBI Kernel", "alternateName": ["RBI OS kernel", "RBI Kernel shell"],
        "description": "A kernel written in RBIScript and booted by Limine on UEFI and BIOS: an E_DX Rose screen, "
                       "interrupts, a timer, a UK keyboard, a page allocator, a kernel heap and the rbi> shell.",
        "url": SITE_URL, "applicationCategory": "OperatingSystem", "operatingSystem": "x86-64 PCs and virtual machines (UEFI or BIOS)",
        "isAccessibleForFree": True, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "GBP"},
        "license": "https://opensource.org/licenses/MIT", "downloadUrl": RELEASES,
        "author": {"@type": "Person", "@id": "https://maddie.etworks.xyz/#me", "name": "Maddie/Matta",
                   "alternateName": ["E_DX", "Edx-X11"], "url": "https://maddie.etworks.xyz/",
                   "sameAs": ["https://github.com/Edx-X11", "https://etworks.xyz/"]},
        "sameAs": [f"https://github.com/{REPO}"],
        "isPartOf": {"@type": "CreativeWork", "name": "RBI OS", "url": SITE_URL},
    }
    if rel and rel.get("tag_name"):
        data["softwareVersion"] = rel["tag_name"].lstrip("v")
    return '\n<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def page(title: str, body: str, current: str, description: str, extra_head: str = "", robots: str = "index, follow") -> str:
    nav = [("index.html", "Home"), ("getting-started.html", "Get started"), ("shell.html", "Shell"),
           ("docs.html", "Docs"), ("source.html", "Source"), (f"https://github.com/{REPO}", "GitHub")]
    links = "".join(f'<a href="{href}"{" aria-current=\"page\"" if href == current else ""}>{label}</a>' for href, label in nav)
    full_title = "RBI OS: the RBI Kernel, written in RBIScript" if current == "index.html" else f"{title} · RBI OS"
    canonical = SITE_URL + ("" if current == "index.html" else current)
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="{robots}">
<meta name="theme-color" content="#160c12" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#fbf4f5" media="(prefers-color-scheme: light)">
<script>try{{var t=localStorage.getItem('edx-theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="RBI OS">
<meta property="og:image" content="{SITE_URL}edx-logo.png">
<meta name="author" content="Maddie/Matta (E_DX)">{extra_head}
<link rel="icon" href="edx-logo.png">
<link rel="preload" href="fonts/SourceSans3.woff" as="font" type="font/woff" crossorigin>
<link rel="preload" href="fonts/AnonymousPro.woff" as="font" type="font/woff" crossorigin>
<link rel="stylesheet" href="edx-load.css">
<script src="edx-load.js"></script>
<link rel="stylesheet" href="site.css">
</head>
<body>
<div class="edx-load follow-scheme" aria-hidden="true"><img src="edx-logo.png" width="112" height="112" alt=""><p>RBI OS<span>os.etworks.xyz</span></p><b><i></i></b></div>
<a class="skip" href="#main">Skip to content</a>
<header class="top">
  <a class="brand" href="index.html"><span class="brand-mark">rbi&gt;</span> RBI OS</a>
  <nav aria-label="Site">{links}</nav>
  <div class="search" role="search">
    <input type="search" id="q" placeholder="Search the docs  /" aria-label="Search the docs" autocomplete="off">
    <div class="results" id="results" hidden></div>
  </div>
  <button class="theme" type="button" aria-label="Switch between dark and light" title="Dark / light">◐</button>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <p>The RBI Kernel is BSD 2-Clause, the rest of RBI OS is MIT · made by <a href="https://maddie.etworks.xyz/">Maddie/Matta (E_DX)</a> for RBIndustries ·
  written in <a href="https://script.etworks.xyz/">RBIScript</a> · part of <a href="https://etworks.xyz/">etworks.xyz</a></p>
  <p><a href="https://github.com/{REPO}">Source</a> · <a href="{RELEASES}">Releases</a> ·
  <a href="https://github.com/{REPO}/wiki">Wiki</a> · <a href="https://github.com/{REPO}/issues">Report a problem</a></p>
</footer>
<script src="site.js"></script>
</body>
</html>
"""


FEATURES = [
    ("Written in RBIScript", "Every line of the kernel is <a href=\"https://script.etworks.xyz/\">RBIScript</a>, compiled "
     "to x86-64 machine code by <code>rbis build</code>. No C, and no runtime underneath."),
    ("Boots on UEFI and BIOS", "Through the Limine bootloader, from one hybrid image. Secure Boot signing pins the kernel "
     "and its config by hash."),
    ("E_DX Rose on screen", "The banner, an 8x8 font with £ and ¬, and a console that scrolls, all copied to the serial "
     "port as well."),
    ("A UK keyboard first", "PS/2 keys read in their interrupt into a ring buffer. UK layout by default, US with "
     "<code>layout us</code>."),
    ("Interrupts and a timer", "A 256-entry interrupt table, kernel panics that name the fault and its address, and a "
     "timer ticking 100 times a second."),
    ("Its own memory", "A page allocator built from Limine's memory map, and a kernel heap on top: kmalloc and kfree for any size, checked at every boot."),
    ("Tested by typing", "CI boots it on BIOS and UEFI, presses real keys in the <code>rbi&gt;</code> shell and checks "
     "every answer. The screenshot on this page comes from that run."),
    ("BSD 2-Clause, like FreeBSD", "BSD-licensed code may be ported with its notice; from Linux, ideas and interfaces only. GPL code is never copied in."),
    ("Honest about the rest", "No disks, files or user programs yet, and so far it's tested in virtual machines. "
     "The <a href=\"roadmap.html\">roadmap</a> says what comes next."),
]


def function_source(file: str, name: str) -> str:
    """One function from the kernel's source, so the snippets on the home page are always the real code."""
    text = (ROOT / "kernel" / file).read_text(encoding="utf-8")
    m = re.search(r"^(?:// [^\n]*\n)*(?:@\w+\n)?fn " + re.escape(name) + r"\b.*?^\}", text, re.S | re.M)
    return m.group(0) if m else ""


def release_box(rel: dict | None) -> tuple[str, str]:
    if not rel or not rel.get("tag_name"):
        return (f'<a class="btn ghost" href="{RELEASES}">Releases</a>',
                '<p class="small">The first release appears here as soon as it\'s built.</p>')
    version = rel["tag_name"].lstrip("v")
    iso = next((a for a in rel.get("assets", []) if a.get("name", "").endswith(".iso")), None)
    href = iso["browser_download_url"] if iso else rel.get("html_url", RELEASES)
    size = f" ({iso['size'] / 1048576:.1f} MiB)" if iso and iso.get("size") else ""
    return (f'<a class="btn ghost" href="{esc(href)}">Download {esc(version)}</a>',
            f'<p class="small">Latest release: <a href="{esc(rel.get("html_url", RELEASES))}">{esc(version)}</a>'
            f', <code>rbi-kernel.iso</code>{size}.</p>')


def home(rel: dict | None, shots: dict, serial: str | None) -> str:
    download, latest = release_box(rel)
    features = "".join(f'<article class="card"><h3>{t}</h3><p>{d}</p></article>' for t, d in FEATURES)
    if shots.get("shell"):
        visual = ('<img class="shot" src="shell.png" width="640" alt="The RBI Kernel\'s screen in QEMU: the pink RBI Kernel '
                  'banner on a dark E_DX Rose background, and the rbi&gt; shell showing the answers to help, about, mem, '
                  'cpuinfo, uptime and echo.">')
    else:
        visual = code_block(function_source("main.rbis", "kmain"))
    snippets = [("The keyboard's interrupt", "keyboard.rbis", "keyboard_irq"),
                ("Every interrupt lands here", "interrupts.rbis", "on_interrupt"),
                ("A page of memory", "pmm.rbis", "pmm_alloc_page"),
                ("The shell's commands", "shell.rbis", "shell_run")]
    tastes = "".join(f'<figure class="taste"><figcaption>{esc(t)} <span class="small">kernel/{f}</span></figcaption>'
                     f'{code_block(function_source(f, n))}</figure>' for t, f, n in snippets if function_source(f, n))
    session = ""
    if serial:
        text = serial.replace("\r", "")
        start = text.find("[ ok ]")
        text = text[start if start >= 0 else 0:]
        lines = text.split("\n")
        session = f"""
<section class="band" aria-labelledby="real">
  <h2 id="real">A real session</h2>
  <p class="lede">The serial port of the RBI Kernel, booted in QEMU by the build that made this page, while a script
  typed into its shell.</p>
  <div class="term"><div class="term-bar"><i></i><i></i><i></i><span>qemu-system-x86_64 -cdrom rbi-kernel.iso -serial stdio</span></div><pre>{esc(chr(10).join(lines[:60]).strip())}</pre></div>
</section>"""
    boot_shot = ""
    if shots.get("boot"):
        boot_shot = """
<section aria-labelledby="boot">
  <h2 id="boot">Just after boot</h2>
  <img class="shot" src="boot.png" width="640" alt="The RBI Kernel's screen straight after starting: the RBI Kernel banner, four [ ok ] lines for the screen, memory, interrupts and the keyboard, and the welcome message with the rbi&gt; prompt.">
</section>"""
    return f"""
<section class="hero">
  <div class="hero-text">
    <p class="eyebrow">RBIndustries · RBI OS</p>
    <h1>A kernel written in RBIScript.</h1>
    <p class="lede">The RBI Kernel boots on UEFI and BIOS PCs through Limine, draws an E_DX Rose screen, takes keys
    from a UK keyboard and runs the <code>rbi&gt;</code> shell. Every line is RBIScript, compiled to machine code by
    <code>rbis build</code>. It's the first part of RBI OS.</p>
    <div class="actions"><a class="btn" href="getting-started.html">Try it</a>{download}
    <a class="btn ghost" href="how-it-works.html">How it works</a></div>
    {latest}
  </div>
  <div class="hero-code">{visual}</div>
</section>

<section class="install" aria-labelledby="try">
  <h2 id="try">Boot it in a virtual machine</h2>
  {code_block("qemu-system-x86_64 -M q35 -m 256M -cdrom rbi-kernel.iso -serial stdio", "sh")}
  <p class="small">Add <code>-bios /usr/share/ovmf/OVMF.fd</code> for UEFI. <a href="getting-started.html">More ways to run it</a>,
  including VirtualBox, VMware and building it yourself.</p>
</section>

<section aria-labelledby="what">
  <h2 id="what">What's in it</h2>
  <div class="cards">{features}</div>
</section>
{boot_shot}
{session}
<section aria-labelledby="taste">
  <h2 id="taste">The real code</h2>
  <p class="lede">Taken from the kernel's source when this page was built. <a href="source.html">All of it</a>.</p>
  <div class="tastes">{tastes}</div>
</section>

<section class="band" aria-labelledby="os">
  <h2 id="os">And RBI OS</h2>
  <p class="lede">RBI OS is the desktop operating system this kernel belongs to: CachyOS and Arch underneath,
  the RBiPlaneDE desktop, E_DX's apps, and a Rose-themed Software Hub, installed with CachyOS's Calamares. CI builds
  the live ISO and boots an installed RBI OS from its own disk on UEFI and BIOS, to the desktop, on every change.
  <a href="distribution.html">RBI OS distribution</a> · <a href="live.html">the older Arch live preview</a>.</p>
</section>

<section class="band end" aria-labelledby="next">
  <h2 id="next">Where next</h2>
  <ul class="next">
    <li><a href="getting-started.html">Get started</a>: boot it, or build it yourself</li>
    <li><a href="shell.html">Using the shell</a>: the commands and the keyboard layouts</li>
    <li><a href="how-it-works.html">How it works</a>: from power-on to the prompt</li>
    <li><a href="writing-code.html">Writing kernel code</a>: add a command or a driver</li>
    <li><a href="roadmap.html">Roadmap</a>: user mode, a heap, tasks, files and hardware</li>
    <li><a href="https://script.etworks.xyz/bare-metal.html">Bare metal in RBIScript</a>: the language behind it</li>
  </ul>
</section>
"""


def side_nav(current: str) -> str:
    out, group = [], None
    for _, p, t, _, g in GUIDE:
        if g != group:
            out.append(f'<p class="side-group">{g}</p>')
            group = g
        out.append(f'<a href="{p}"{" aria-current=\"page\"" if p == current else ""}>{t}</a>')
    out.append('<p class="side-group">More</p><a href="docs.html">All docs</a>'
               f'<a href="source.html"{" aria-current=\"page\"" if current == "source.html" else ""}>Source</a>')
    return "".join(out)


def guide_page(md_file: str, page_name: str, title: str) -> str:
    text = (ROOT / "wiki" / md_file).read_text(encoding="utf-8")
    body = render_markdown(text)
    toc_items = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
    toc = ""
    if len(toc_items) > 2:
        toc = '<nav class="toc" aria-label="On this page"><p>On this page</p>' + "".join(
            f'<a href="#{i}">{re.sub("<[^>]+>", "", t)}</a>' for i, t in toc_items) + "</nav>"
    pages = [(p, t) for _, p, t, _, _ in GUIDE]
    i = [p for p, _ in pages].index(page_name)
    prev_link = f'<a class="prev" href="{pages[i - 1][0]}"><span>Previous</span>{pages[i - 1][1]}</a>' if i > 0 else "<span></span>"
    next_link = f'<a class="next" href="{pages[i + 1][0]}"><span>Next</span>{pages[i + 1][1]}</a>' if i + 1 < len(pages) else ""
    edit = f'https://github.com/{REPO}/edit/main/wiki/{md_file}'
    return f"""<div class="doc-layout">
<aside class="side"><nav aria-label="Guide">{side_nav(page_name)}</nav></aside>
<article class="doc">{body}
<nav class="pager" aria-label="Pages">{prev_link}{next_link}</nav>
<p class="edit"><a href="{edit}">Suggest a change to this page</a> · the same page is in the <a href="https://github.com/{REPO}/wiki/{md_file[:-3]}">wiki</a></p>
</article>
{toc}
</div>"""


def docs_hub() -> str:
    groups = {}
    for _, p, t, d, g in GUIDE:
        groups.setdefault(g, []).append(f'<a class="doc-card" href="{p}"><h3>{esc(t)}</h3><p>{esc(d)}</p></a>')
    groups.setdefault("More", []).append('<a class="doc-card" href="source.html"><h3>Source</h3>'
                                         '<p>Every file of the RBI Kernel, highlighted, with what each one does.</p></a>')
    intro = {"Learn": "Start here: boot it and use it.",
             "The RBI Kernel": "How the kernel works, how to change it, and how it's tested.",
             "Project": "RBI OS as a whole, and what's next.",
             "More": "The code itself."}
    sections = "".join(f'<section><h2>{g}</h2><p class="small">{intro.get(g, "")}</p><div class="doc-cards">{"".join(c)}</div></section>'
                       for g, c in groups.items())
    return f"""<div class="doc-layout">
<aside class="side"><nav aria-label="Guide">{side_nav("docs.html")}</nav></aside>
<article class="doc wide"><h1>Documentation</h1>
<p class="lede">Everything about RBI OS and the RBI Kernel. The same pages are in the
<a href="https://github.com/{REPO}/wiki">GitHub wiki</a>. Press <kbd>/</kbd> to search.</p>
{sections}
</article>
<span></span>
</div>"""


def source_page() -> str:
    order = ["main.rbis", "os.rbis", "console.rbis", "ansi.rbis", "serial.rbis", "font8x8.rbis", "interrupts.rbis", "pic.rbis", "pit.rbis",
             "keyboard.rbis", "keymap.rbis", "pmm.rbis", "shell.rbis"]
    files = sorted((ROOT / "kernel").glob("*.rbis"), key=lambda f: order.index(f.name) if f.name in order else 99)
    items, nav = [], []
    for f in files:
        code = f.read_text(encoding="utf-8")
        first = code.split("\n", 1)[0]
        about = re.sub(r"^// kernel/[\w.]+: ", "", first).replace(" (MIT)", "").replace(" (BSD-2-Clause)", "") if first.startswith("//") else ""
        anchor = f.stem
        nav.append(f'<a href="#{anchor}">{esc(f.name)}</a>')
        lines = code.count("\n")
        items.append(f'<section><h2 id="{anchor}">{esc(f.name)}</h2><p>{esc(about[:1].upper() + about[1:])}</p>'
                     f'<p class="small">{lines} lines · <a href="https://github.com/{REPO}/blob/main/kernel/{f.name}">on GitHub</a></p>'
                     f'{code_block(code.rstrip(), "rbis")}</section>')
    return f"""<div class="doc-layout">
<aside class="side"><nav aria-label="Guide">{side_nav("source.html")}</nav></aside>
<article class="doc"><h1>Source</h1>
<p class="lede">The whole RBI Kernel, from the <a href="https://github.com/{REPO}/tree/main/kernel">kernel folder</a>,
as it was when this page was built. <a href="how-it-works.html">How it works</a> explains how the parts fit together.</p>
{"".join(items)}
</article>
<nav class="toc" aria-label="On this page"><p>Files</p>{"".join(nav)}</nav>
</div>"""


def search_index() -> list:
    """Every section of every guide page, and every kernel file, for the search box."""
    out = []
    for md_file, page_name, title, _, _ in GUIDE:
        body = render_markdown((ROOT / "wiki" / md_file).read_text(encoding="utf-8"))
        parts = re.split(r'(<h[23] id="[^"]+">.*?</h[23]>)', body)
        anchor, heading = "", title
        for part in parts:
            m = re.match(r'<h[23] id="([^"]+)">(.*?)</h[23]>', part)
            if m:
                anchor, heading = m.group(1), html.unescape(re.sub("<[^>]+>", "", m.group(2)))
                continue
            text = html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", part))).strip()
            if text or anchor:
                out.append({"p": page_name, "a": anchor, "t": title, "h": heading, "x": text[:1500]})
    for f in sorted((ROOT / "kernel").glob("*.rbis")):
        out.append({"p": "source.html", "a": f.stem, "t": "Source", "h": f.name,
                    "x": f.read_text(encoding="utf-8")[:1500]})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release")
    ap.add_argument("--boot", help="a screenshot of the kernel just after boot")
    ap.add_argument("--shell", help="a screenshot of the shell after the test typed into it")
    ap.add_argument("--serial", help="the serial port's text from the same run")
    ap.add_argument("--out", default="_site")
    args = ap.parse_args()
    rel = None
    if args.release:
        try:
            rel = json.loads(Path(args.release).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rel = None
    serial = Path(args.serial).read_text(encoding="utf-8", errors="replace") if args.serial and Path(args.serial).exists() else None

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "site" / "static", out)
    (out / "CNAME").write_text("os.etworks.xyz\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    shots = {}
    for name, given in (("boot", args.boot), ("shell", args.shell)):
        if given and Path(given).exists():
            shutil.copy(given, out / f"{name}.png")
            shots[name] = True

    (out / "index.html").write_text(page("Home", home(rel, shots, serial), "index.html",
        "RBI OS: the RBI Kernel is a kernel written in RBIScript. It boots on UEFI and BIOS through Limine, with an E_DX "
        "Rose screen, a UK keyboard and the rbi> shell.", jsonld(rel)), encoding="utf-8")
    for md_file, page_name, title, desc, _ in GUIDE:
        (out / page_name).write_text(page(title, guide_page(md_file, page_name, title), page_name, desc), encoding="utf-8")
    (out / "docs.html").write_text(page("Documentation", docs_hub(), "docs.html",
        "All RBI OS documentation: getting started, the shell, how the RBI Kernel works, writing kernel code, testing, "
        "Secure Boot and the roadmap."), encoding="utf-8")
    (out / "source.html").write_text(page("Source", source_page(), "source.html",
        "The RBI Kernel's source: every file, in RBIScript, highlighted."), encoding="utf-8")
    (out / "search.json").write_text(json.dumps(search_index(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "404.html").write_text(page("Not found", """<section class="hero small-hero"><div class="hero-text">
<h1>Nothing here.</h1><p class="lede">That page doesn't exist (or moved). <a href="index.html">Back home</a>.</p></div></section>""",
        "404.html", "Page not found.", robots="noindex"), encoding="utf-8")
    pages = ["", *[p for _, p, _, _, _ in GUIDE], "docs.html", "source.html"]
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{SITE_URL}{p}</loc></url>\n" for p in pages) + "</urlset>\n", encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n", encoding="utf-8")
    print(f"Built {len(pages)} pages into {out}/")


if __name__ == "__main__":
    main()
