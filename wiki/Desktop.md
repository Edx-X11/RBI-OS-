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
| **Paint** | a program with a window of its own: hold the left button to draw, click a colour, `c` clears, `+` and `-` change the brush, `q` leaves |
| **Clock** | another: the time, redrawn every second |
| **Start menu** | Terminal, Files, About RBI Kernel; Paint and Clock; then Leave the desktop (back to `rbi>`) and Restart |

Drag a window by its title bar. The `x` at the right of a title bar closes it; the Start menu opens it again.
For a program's window the `x` asks the program to leave; clicked a second time, it ends the program. Keys go to
the program whose window is in front, and to the terminal otherwise. `paint` and `clock` can be typed in the
terminal as well as picked from the Start menu.
Ctrl+C stops the program running in the terminal, as on the text screen; if the shell itself ends, a new one starts.
**Ctrl+Alt+Backspace** leaves the desktop from the keyboard, mouse or no mouse.

## What you need

- **A PS/2 mouse.** QEMU, VirtualBox and VMware provide one, and so do most PCs for a USB mouse while "legacy USB
  support" is on in the firmware. The kernel looks for it when it starts and says in its boot messages whether
  one answered. Without one the desktop still starts, and says so, but nothing can be clicked.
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

## Windows for programs

A program opens a window with three system calls of the RBI Kernel's own (numbers 21000 to 21002; Linux has
nothing like them). `user/rbiwin.h` wraps them for C:

```c
#include "rbiwin.h"

int main(int argc, char **argv) {
    (void)argc; (void)argv;
    if (!win_open(320, 200, "Hello")) { put(2, win_error); return 1; }
    win_fill(0, 0, 320, 200, 0x261E2E);
    win_text("Hello, window!", 40, 90, 0xF472B6, 2);
    win_show();
    struct event e;
    while (win_event(&e, 1) > 0)                 /* wait for the next thing to happen */
        if (e.type == EVENT_CLOSE || e.type == EVENT_KEY) break;
    return 0;
}
```

- `win_open(width, height, title)` gives the program a picture to draw in: `width * height` pixels of 32 bits
  (`0xRRGGBB`), in its own memory (`win_pixels`). The same memory is the desktop's, so nothing is copied to
  show it. One window per program.
- `win_show()` tells the desktop the picture changed.
- `win_event(&e, wait)` hands over what happened: the mouse moving over the window (`EVENT_MOVE`), the left
  button going down and up (`EVENT_PRESS`, `EVENT_RELEASE`, with where), a key (`EVENT_KEY`), and the close
  button (`EVENT_CLOSE`). With `wait` it sleeps until there is one; without, it answers 0 at once, which is
  how `clock` keeps time between events.
- When the program ends, its window goes.

Put the program in `user/` like any other and it's in `/bin` after the next build. `user/paint.c` and
`user/clock.c` are the two to read. Outside the desktop `win_open` fails and says why.

## Limits, for now

- **One window per program**, four programs' windows at once, and a window can't be resized or moved by its
  program. No drawing calls in the kernel: a program draws its own pixels (`rbiwin.h` has fills and text).
- **Left button only** reaches programs; no right button, wheel or double-click.
- **Programs written against a toolkit (GTK, Qt, SDL) don't run**: they expect X11 or Wayland, which this isn't.
- **One terminal.**
- **PS/2 mouse only**. No USB drivers yet.
- **No resizing, minimising or maximising**, and no keyboard shortcuts for windows.
- **The screen's size is whatever the firmware set**; it can't be changed.
- The clock shows UTC.
