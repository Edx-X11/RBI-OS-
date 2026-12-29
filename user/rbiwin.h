/* user/rbiwin.h: windows for programs on the RBI Kernel's desktop. (BSD-2-Clause)
 *
 * A program asks for a window and gets a picture to draw in: width * height pixels of 32 bits (0xRRGGBB), in its
 * own memory. It draws, calls win_show(), and reads events (keys, the mouse, "please close") with win_event().
 * One window per program for now. These calls are the RBI Kernel's own: on Linux, or on the kernel's text screen,
 * win_open() gives a null pointer and says why in win_error.
 */
#ifndef RBIWIN_H
#define RBIWIN_H

#include "rbi.h"
#include "rbifont.h"

enum { EVENT_MOVE = 1, EVENT_PRESS = 2, EVENT_RELEASE = 3, EVENT_KEY = 4, EVENT_CLOSE = 5 };

struct event {
    int type;       /* one of the EVENT_ kinds */
    int x, y;       /* where in the window, for the mouse kinds */
    int value;      /* the character, for EVENT_KEY; the buttons held, for the mouse kinds */
};

static unsigned int *win_pixels;
static int win_w, win_h;
static const char *win_error = "";

/* Opens the program's window. Returns its pixels (also kept in win_pixels), or 0 with win_error set. */
static inline unsigned int *win_open(int width, int height, const char *title) {
    i64 r = sys(21000, width, height, (i64)title, 0);
    if (r < 0) {
        win_error = r == -19 ? "there's no desktop to put a window on (type desktop at the rbi> prompt first)"
                  : r == -38 ? "this isn't the RBI Kernel"
                  : r == -12 ? "there isn't enough memory"
                  : r == -24 ? "too many windows are open"
                  : "that size doesn't fit the screen";
        return 0;
    }
    win_pixels = (unsigned int *)r;
    win_w = width;
    win_h = height;
    return win_pixels;
}

/* Shows what has been drawn since last time. */
static inline void win_show(void) { sys(21001, 0, 0, 0, 0); }

/* The next event: 1 with *e filled in, 0 if there is none (only when wait is 0). */
static inline int win_event(struct event *e, int wait) { return (int)sys(21002, (i64)e, wait, 0, 0); }

static inline void win_fill(int x, int y, int w, int h, unsigned int colour) {
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x + w > win_w) w = win_w - x;
    if (y + h > win_h) h = win_h - y;
    for (int j = 0; j < h; j++)
        for (int i = 0; i < w; i++) win_pixels[(y + j) * win_w + x + i] = colour;
}

/* Text in the kernel's 8x8 font, `scale` pixels per dot. Returns how wide it came out. */
static inline int win_text(const char *s, int x, int y, unsigned int colour, int scale) {
    int n = 0;
    for (; s[n]; n++) {
        unsigned char c = (unsigned char)s[n];
        if (c < 32 || c > 126) continue;
        unsigned long bits = rbi_font[c - 32];
        for (int row = 0; row < 8; row++)
            for (int col = 0; col < 8; col++)
                if ((bits >> ((7 - row) * 8 + (7 - col))) & 1)
                    win_fill(x + (n * 8 + col) * scale, y + row * scale, scale, scale, colour);
    }
    return n * 8 * scale;
}

#endif
