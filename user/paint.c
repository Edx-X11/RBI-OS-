/* user/paint.c: a small paint program, in a window of its own. (BSD-2-Clause)
 *
 * Hold the left button and move to draw. Click a colour along the top to pick it. Keys: c clears, + and - change
 * the brush, q leaves (as does the window's close button).
 */
#include "rbiwin.h"

#define W 480
#define H 340
#define BAR 34
#define PAPER 0xFDF7FA

static const unsigned int colours[8] = { 0x18131D, 0xF472B6, 0xFB7185, 0xFBBF24, 0x86EFAC, 0x60A5FA, 0xA78BFA, 0xFDF7FA };
static int colour = 1, brush = 3, strokes;

static void toolbar(void) {
    win_fill(0, 0, W, BAR, 0x261E2E);
    for (int i = 0; i < 8; i++) {
        win_fill(6 + i * 30, 5, 26, 24, i == colour ? 0xFDF7FA : 0x4A3F52);
        win_fill(8 + i * 30, 7, 22, 20, colours[i]);
    }
    win_text("c clear  +/- brush  q quit", 256, 13, 0x948999, 1);
    win_fill(W - 14, BAR / 2 - brush, brush * 2, brush * 2, colours[colour]);
}

static void dot(int x, int y) {
    if (y - brush < BAR) { if (y + brush <= BAR) return; }
    int top = y - brush < BAR ? BAR : y - brush;
    win_fill(x - brush, top, brush * 2, y + brush - top, colours[colour]);
}

/* A line of dots from one point to the next, so a fast stroke has no gaps. */
static void stroke(int x0, int y0, int x1, int y1) {
    int dx = x1 - x0, dy = y1 - y0;
    int steps = (dx < 0 ? -dx : dx) > (dy < 0 ? -dy : dy) ? (dx < 0 ? -dx : dx) : (dy < 0 ? -dy : dy);
    if (steps == 0) { dot(x0, y0); return; }
    for (int i = 0; i <= steps; i++) dot(x0 + dx * i / steps, y0 + dy * i / steps);
}

int main(int argc, char **argv) {
    (void)argc; (void)argv;
    if (!win_open(W, H, "Paint")) { put(2, "paint: "); put(2, win_error); put(2, ".\n"); return 1; }
    win_fill(0, BAR, W, H - BAR, PAPER);
    toolbar();
    win_show();
    int down = 0, lx = 0, ly = 0;
    struct event e;
    while (win_event(&e, 1) > 0) {
        if (e.type == EVENT_CLOSE) break;
        if (e.type == EVENT_KEY) {
            if (e.value == 'q') break;
            if (e.value == 'c') win_fill(0, BAR, W, H - BAR, PAPER);
            if (e.value == '+' && brush < 12) brush++;
            if (e.value == '-' && brush > 1) brush--;
            toolbar();
        }
        if (e.type == EVENT_PRESS) {
            if (e.y < BAR) {
                if (e.x >= 6 && e.x < 6 + 8 * 30) { colour = (e.x - 6) / 30; toolbar(); }
            } else {
                down = 1; lx = e.x; ly = e.y;
                dot(e.x, e.y);
                strokes++;
            }
        }
        if (e.type == EVENT_MOVE && down) { stroke(lx, ly, e.x, e.y); lx = e.x; ly = e.y; }
        if (e.type == EVENT_RELEASE) down = 0;
        win_show();
    }
    put(1, "paint: "); put_num(1, strokes); put(1, strokes == 1 ? " stroke.\n" : " strokes.\n");
    return 0;
}
