/* user/libc/clib.c: an ordinary C program, using the C library the ordinary way. (BSD-2-Clause)
 *
 * printf, malloc, files through stdio, qsort, folders, fork and pipes: nothing here knows about the RBI Kernel.
 * It is linked against musl (a real C library, MIT licensed) as a static Linux program, and the kernel runs it
 * because it answers the system calls musl makes. On Linux:  musl-gcc -static -O2 -o clib user/libc/clib.c && ./clib
 */
#include <dirent.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static int checks, passed;

static void check(const char *what, int ok) {
    checks++;
    passed += ok;
    printf("  %s %s\n", ok ? "ok   " : "WRONG", what);
}

static int by_value(const void *a, const void *b) { return *(const int *)a - *(const int *)b; }

int main(int argc, char **argv) {
    char text[128];
    printf("Hello from a C program linked against a real C library (musl), on the RBI Kernel.\n");
    printf("I was started as \"%s\" with %d argument%s.\n", argv[0], argc - 1, argc == 2 ? "" : "s");

    snprintf(text, sizeof text, "%d %s %5.2f %x %c", 42, "str", 3.14159, 255, 'z');
    check("printf formats numbers, text and floating point", strcmp(text, "42 str  3.14 ff z") == 0);
    check("strtol and strerror", strtol("  -1234xyz", 0, 10) == -1234 && strlen(strerror(ENOENT)) > 0);

    /* malloc: many small blocks, then one big one */
    enum { BLOCKS = 500 };
    char *blocks[BLOCKS];
    int good = 1;
    for (int i = 0; i < BLOCKS; i++) {
        blocks[i] = malloc(16 + i * 7);
        if (!blocks[i]) { good = 0; break; }
        memset(blocks[i], i & 0xff, 16 + i * 7);
    }
    for (int i = 0; good && i < BLOCKS; i++) {
        if ((unsigned char)blocks[i][0] != (i & 0xff) || (unsigned char)blocks[i][15 + i * 7] != (i & 0xff)) good = 0;
        free(blocks[i]);
    }
    check("malloc and free, 500 blocks of different sizes", good);
    char *big = malloc(2 * 1024 * 1024);
    if (big) { memset(big, 7, 2 * 1024 * 1024); big = realloc(big, 3 * 1024 * 1024); }
    check("a 2 MiB block, grown to 3 MiB, keeps its contents", big && big[0] == 7 && big[2 * 1024 * 1024 - 1] == 7);
    free(big);

    int numbers[1000];
    unsigned seed = 12345;
    for (int i = 0; i < 1000; i++) { seed = seed * 1103515245 + 12345; numbers[i] = (int)(seed >> 8) % 100000; }
    qsort(numbers, 1000, sizeof numbers[0], by_value);
    int sorted = 1;
    for (int i = 1; i < 1000; i++) if (numbers[i - 1] > numbers[i]) sorted = 0;
    check("qsort puts 1000 numbers in order", sorted);

    /* files through stdio */
    FILE *f = fopen("/tmp/libc.txt", "w");
    int wrote = f != 0;
    if (f) {
        for (int i = 1; i <= 3; i++) fprintf(f, "line %d of three\n", i);
        wrote = fclose(f) == 0;
    }
    int lines = 0, last_ok = 0;
    f = fopen("/tmp/libc.txt", "r");
    if (f) {
        while (fgets(text, sizeof text, f)) { lines++; last_ok = strcmp(text, "line 3 of three\n") == 0; }
        fclose(f);
    }
    check("fopen, fprintf, fclose, then fgets reads the three lines back", wrote && lines == 3 && last_ok);
    check("opening a missing file sets errno to ENOENT", fopen("/no/such/file", "r") == 0 && errno == ENOENT);

    /* a folder */
    int entries = 0, has_sh = 0;
    DIR *d = opendir("/bin");
    if (d) {
        struct dirent *e;
        while ((e = readdir(d))) { entries++; if (strcmp(e->d_name, "sh") == 0) has_sh = 1; }
        closedir(d);
    }
    check("opendir and readdir list /bin", d != 0 && entries >= 5 && has_sh);

    /* another task, and a pipe from it */
    int p[2];
    int piped = pipe(p) == 0;
    fflush(stdout);
    pid_t child = fork();
    if (child == 0) {
        close(p[0]);
        dprintf(p[1], "from the child, pid %d", (int)getpid());
        _exit(9);
    }
    close(p[1]);
    ssize_t n = read(p[0], text, sizeof text - 1);
    text[n > 0 ? n : 0] = 0;
    close(p[0]);
    int status = 0;
    pid_t got = waitpid(child, &status, 0);
    check("fork, a pipe from the child, and waitpid", piped && child > 0 && got == child && WIFEXITED(status) && WEXITSTATUS(status) == 9
          && strncmp(text, "from the child, pid ", 20) == 0 && atoi(text + 20) == (int)child);

    struct timespec a, b;
    clock_gettime(CLOCK_MONOTONIC, &a);
    usleep(50000);
    clock_gettime(CLOCK_MONOTONIC, &b);
    long ms = (b.tv_sec - a.tv_sec) * 1000 + (b.tv_nsec - a.tv_nsec) / 1000000;
    check("usleep(50 ms) sleeps about that long", ms >= 40 && ms < 1000);

    time_t now = time(0);
    struct tm *utc = gmtime(&now);
    strftime(text, sizeof text, "%Y-%m-%d %H:%M", utc);
    printf("        the date here is %s UTC\n", text);
    check("time() gives a date after 2024, and getenv finds PATH", now > 1704067200 && getenv("PATH") != 0);

    /* become another program, found by name */
    fflush(stdout);
    child = fork();
    if (child == 0) {
        execlp("echo", "echo", "  (echo, started with execlp, says hello)", (char *)0);
        _exit(127);
    }
    waitpid(child, &status, 0);
    check("execlp finds echo in /bin and runs it", WIFEXITED(status) && WEXITSTATUS(status) == 0);

    printf("%d of %d checks passed.\n", passed, checks);
    return passed == checks ? 0 : 1;
}
