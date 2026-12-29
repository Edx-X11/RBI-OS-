/* user/echo.c: prints its arguments. (BSD-2-Clause) */
#include "rbi.h"

int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) {
        if (i > 1) put(1, " ");
        put(1, argv[i]);
    }
    put(1, "\n");
    return 0;
}
