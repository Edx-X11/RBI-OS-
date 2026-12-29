# The Desktop

Type `desktop` at the `rbi>` prompt and the RBI Kernel leaves its text screen for a desktop: windows you can drag,
a taskbar along the bottom with a Start button and a clock, a terminal, and a file browser. It is laid out the way
early-2000s desktops were, and drawn in E_DX Rose with artwork of its own.

```text
rbi> desktop
```

## What's there

| Part | What it does |
|---|---|
| **Terminal** window | runs `sh`, the shell that is itself a program. Everything on the [[Programs]] page works here: `hello | wc`, `tasks`, `ls /bin`. Keys always go to the terminal |
| **Files** window | shows a folder: click a folder to open it, `..` to go back up, a file to see its size and how it begins. It looks; it doesn't change anything |
| **About RBI Kernel** window | the version, free memory, how many programs are running |
| **Taskbar** | the **RBI** Start button, a button for each open window (click to bring it to the front), the time (UTC) |
| **Start menu** | Terminal, Files, About RBI Kernel; then Leave the desktop (back to `rbi>`) and Restart |

Drag a window by its title bar. The `x` at the right of a title bar closes it; the Start menu opens it again.
Ctrl+C stops the program running in the terminal, as on the text screen; if the shell itself ends, a new one starts.

## What you need

- **A PS/2 mouse.** QEMU, VirtualBox and VMware provide one, and so do most PCs for a USB mouse while "legacy USB
  support" is on in the firmware. Without one the desktop still starts, and says so, but nothing can be clicked.
- **Memory for one picture of the screen** (about 4 MiB at 1280 by 800).

## How it works

The screen is never drawn on directly. `kernel/gfx.rbis` keeps a picture of the whole screen in memory (the *back
buffer*), every window is drawn into that, back to front, and the finished picture is copied to the screen in one
go, so nothing is seen half-drawn. Only the pointer is drawn straight onto the screen, and the piece of picture
under it is put back when it moves.

The terminal can't simply draw characters as they arrive, the way the text screen does, because its window may
have to be drawn again at any moment. `kernel/term.rbis` keeps a grid of characters with a colour each, and the
window is drawn from the grid.

`kernel/mouse.rbis` is the mouse: three bytes at a time from the same controller chip as the keyboard, on its own
interrupt (IRQ 12).

`kernel/wm.rbis` is the rest: where each window is and which is in front, what a click means, and the loop that
ties it together. Each turn of the loop takes in keys and mouse movement, gives the next program its turn on the
CPU (`sched_step`), and draws again if anything changed, at most fifty times a second.

## Limits, for now

- **The windows are the kernel's own.** There are three, and programs can't open windows: they talk through the
  terminal. Giving programs windows needs a way to share memory between a program and the screen, and a way to
  send it mouse and key events; that is the next big step here.
- **One terminal.**
- **PS/2 mouse only**, no wheel. No USB drivers yet.
- **No resizing, minimising or maximising**, and no keyboard shortcuts for windows.
- **The screen's size is whatever the firmware set**; it can't be changed.
- The clock shows UTC.
