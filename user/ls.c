/* user/ls.c: lists what a folder holds, folders with a / after them. (BSD-2-Clause) */
#include "rbi.h"

static char buf[2048];

int main(int argc, char **argv) {
    const char *path = argc > 1 ? argv[1] : ".";
    i64 fd = sys(SYS_open, (i64)path, O_RDONLY | O_DIRECTORY, 0, 0);
    if (fd < 0) { complain("ls", path, fd); return 1; }
    for (;;) {
        i64 n = sys(SYS_getdents64, fd, (i64)buf, sizeof buf, 0);
        if (n <= 0) break;
        for (i64 at = 0; at < n;) {
            unsigned short size = *(unsigned short *)(buf + at + 16);
            put(1, buf + at + 19);
            put(1, buf[at + 18] == 4 ? "/\n" : "\n");
            at += size;
        }
    }
    sys(SYS_close, fd, 0, 0, 0);
    return 0;
}
