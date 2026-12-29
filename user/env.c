/* user/env.c: prints the environment it was started with, one NAME=value a line. (BSD-2-Clause) */
#include "rbi.h"

int main(int argc, char **argv) {
    (void)argc; (void)argv;
    for (char **e = environ; *e; e++) { put(1, *e); put(1, "\n"); }
    return 0;
}
