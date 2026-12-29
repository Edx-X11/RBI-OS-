/* user/wc.c: counts the lines, words and bytes in its input or in a file. (BSD-2-Clause) */
#include "rbi.h"

static char buf[4096];

int main(int argc, char **argv) {
    i64 fd = 0;
    if (argc > 1) {
        fd = sys(SYS_open, (i64)argv[1], O_RDONLY, 0, 0);
        if (fd < 0) { complain("wc", argv[1], fd); return 1; }
    }
    i64 lines = 0, words = 0, bytes = 0;
    int in_word = 0;
    for (;;) {
        i64 n = sys(SYS_read, fd, (i64)buf, sizeof buf, 0);
        if (n <= 0) break;
        bytes += n;
        for (i64 i = 0; i < n; i++) {
            char c = buf[i];
            if (c == '\n') lines++;
            if (c == ' ' || c == '\n' || c == '\t') in_word = 0;
            else if (!in_word) { in_word = 1; words++; }
        }
    }
    put_num(1, lines); put(1, " "); put_num(1, words); put(1, " "); put_num(1, bytes); put(1, "\n");
    return 0;
}
