/* user/cat.c: copies files (or, with none named, what it's given as input) to its output. (BSD-2-Clause) */
#include "rbi.h"

static char buf[4096];

static int copy(int fd) {
    for (;;) {
        i64 n = sys(SYS_read, fd, (i64)buf, sizeof buf, 0);
        if (n <= 0) return n < 0;
        if (put_bytes(1, buf, n) < 0) return 1;
    }
}

int main(int argc, char **argv) {
    if (argc < 2) return copy(0);
    int failed = 0;
    for (int i = 1; i < argc; i++) {
        i64 fd = sys(SYS_open, (i64)argv[i], O_RDONLY, 0, 0);
        if (fd < 0) { complain("cat", argv[i], fd); failed = 1; continue; }
        if (copy((int)fd)) { complain("cat", argv[i], -21); failed = 1; }
        sys(SYS_close, fd, 0, 0, 0);
    }
    return failed;
}
