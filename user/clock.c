/* user/clock.c: a clock, in a window of its own. The time is UTC, from the PC's clock. (BSD-2-Clause)
 * It draws itself again every second; q or the close button ends it.
 */
#include "rbiwin.h"

#define W 300
#define H 150

static void two(char *to, long v) { to[0] = (char)('0' + v / 10 % 10); to[1] = (char)('0' + v % 10); }

int main(int argc, char **argv) {
    (void)argc; (void)argv;
    if (!win_open(W, H, "Clock")) { put(2, "clock: "); put(2, win_error); put(2, ".\n"); return 1; }
    long shown = -1;
    for (;;) {
        struct event e;
        while (win_event(&e, 0) > 0)
            if (e.type == EVENT_CLOSE || (e.type == EVENT_KEY && e.value == 'q')) return 0;
        long t[2];
        sys(228, 0, (i64)t, 0, 0);                         /* clock_gettime: seconds since 1970, UTC */
        if (t[0] != shown) {
            shown = t[0];
            long day = shown % 86400;
            char text[9] = "00:00:00";
            two(text, day / 3600); two(text + 3, day / 60 % 60); two(text + 6, day % 60);
            for (int y = 0; y < H; y++)                    /* a plum shade behind the time */
                win_fill(0, y, W, 1, ((0x3B - y * 0x23 / H) << 16) | ((0x1F - y * 0x0C / H) << 8) | (0x47 - y * 0x2A / H));
            win_text(text, (W - 8 * 8 * 4) / 2, 44, 0xF472B6, 4);
            win_text("UTC", (W - 3 * 8 * 2) / 2, 100, 0x948999, 2);
            win_show();
        }
        long nap[2] = { 0, 100000000 };                    /* a tenth of a second */
        sys(35, (i64)nap, 0, 0, 0);
    }
}
