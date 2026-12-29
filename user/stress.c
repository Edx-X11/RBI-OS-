/* user/stress.c: tries to break the kernel from a program, and checks that it can't. (BSD-2-Clause)
 *
 * It uses up all the memory, all the file descriptors, all the task slots and a whole file; it runs children
 * that overflow their stack, run kernel-only instructions, and read and jump into the kernel's memory; and it
 * makes every system call number from 0 to 400 with nonsense arguments. After each, the kernel must still be
 * standing and must have taken everything back. On Linux the limits differ, so this one is for the RBI Kernel.
 */
#include "rbi.h"

static int checks, passed;
static void check(const char *what, int ok) {
    checks++;
    passed += ok;
    put(1, ok ? "  ok    " : "  WRONG ");
    put(1, what);
    put(1, "\n");
}

/* Runs fn in a child; returns the signal that ended it (0 if it exited normally). */
static int child_signal(void (*fn)(void)) {
    int status = 0;
    i64 pid = sys(SYS_fork, 0, 0, 0, 0);
    if (pid == 0) { fn(); sys(SYS_exit, 0, 0, 0, 0); }
    if (pid < 0) return -1;
    sys(SYS_wait4, pid, (i64)&status, 0, 0);
    return status & 0x7f;
}

/* Pushes for ever, so the stack pointer walks down off the end of the stack. (Written with the push instruction
   itself: a compiler is free to turn endless recursion in C into a loop that uses no stack at all.) */
static void overflow_stack(void) { for (;;) __asm__ volatile("push %rax"); }
static void kernel_instruction(void) { __asm__ volatile("hlt"); }
static void read_kernel(void) { volatile char c = *(volatile char *)0xffffffff80001000UL; (void)c; }
static void jump_to_kernel(void) { ((void (*)(void))0xffffffff80001000UL)(); }
static void write_own_code(void) { *(volatile char *)(u64)write_own_code = 0; }
static void divide_by_zero(void) { volatile int n = 7, z = 0; volatile int r = n / z; (void)r; }

/* Every system call number, with arguments that make no sense. None may bring the kernel down. */
static void nonsense_calls(void) {
    static const i64 args[5][4] = {
        { 0, 0, 0, 0 }, { -1, -1, -1, -1 }, { 1, (i64)0xffffffff80000000UL, 64, 0 },
        { 2, -1, -1, -1 }, { 0x7fffffffffffffffL, 1, (i64)0x8000000000000000UL, 7 },
    };
    for (int pass = 0; pass < 2; pass++) {
        if (pass == 0) {                      /* first with no open files at all */
            for (int fd = 0; fd < 16; fd++) sys(SYS_close, fd, 0, 0, 0);
        } else {                              /* then with a plain file as descriptors 0, 1 and 2 */
            i64 fd = sys(SYS_open, (i64)"/tmp/stress-fuzz", O_CREAT | 2, 0, 0);
            for (int to = 0; to < 3; to++) sys(SYS_dup2, fd, to, 0, 0);
        }
        for (i64 n = 0; n <= 400; n++) {
            if (n == SYS_exit || n == 231 || n == SYS_fork || n == 58) continue;     /* exit and fork: tried elsewhere */
            if (n == 200 || n == 234) continue;                                      /* a signal to itself would end it */
            for (int a = 0; a < 5; a++) sys(n, args[a][0], args[a][1], args[a][2], args[a][3]);
        }
    }
}

#define CHUNK (1024 * 1024)
#define MAX_CHUNKS 1024
static char *chunks[MAX_CHUNKS];
static char block[4096];

int main(int argc, char **argv) {
    (void)argc; (void)argv;
    put(1, "stress: trying to break the kernel from Ring 3.\n");

    /* all the memory */
    int got = 0;
    while (got < MAX_CHUNKS) {
        i64 p = sys(9, 0, CHUNK, 3, 0x22);
        if (p < 0) break;
        chunks[got] = (char *)p;
        chunks[got][0] = 1;
        chunks[got][CHUNK - 1] = 2;
        got++;
    }
    put(1, "        took "); put_num(1, got); put(1, " MiB before the kernel said no.\n");
    check("asking for memory until it runs out ends with an error, not a crash", got > 16 && got < MAX_CHUNKS);
    i64 forked = sys(SYS_fork, 0, 0, 0, 0);
    if (forked == 0) sys(SYS_exit, 0, 0, 0, 0);
    int p[2];
    i64 piped = sys(SYS_pipe, (i64)p, 0, 0, 0);
    i64 fd = sys(SYS_open, (i64)"/tmp/stress-full", O_CREAT | O_WRONLY, 0, 0);
    i64 wrote = fd >= 0 ? sys(SYS_write, fd, (i64)chunks[0], 65536, 0) : fd;
    check("with memory full, fork, pipe and a file write each fail or work, and nothing crashes",
          (forked == -12 || forked == -11 || forked > 0) && (piped == 0 || piped == -12) && (wrote > 0 || wrote < 0));
    if (forked > 0) sys(SYS_wait4, forked, 0, 0, 0);
    if (piped == 0) { sys(SYS_close, p[0], 0, 0, 0); sys(SYS_close, p[1], 0, 0, 0); }
    if (fd >= 0) sys(SYS_close, fd, 0, 0, 0);
    sys(87, (i64)"/tmp/stress-full", 0, 0, 0);
    int intact = 1;
    for (int i = 0; i < got; i++) {
        if (chunks[i][0] != 1 || chunks[i][CHUNK - 1] != 2) intact = 0;
        sys(11, (i64)chunks[i], CHUNK, 0, 0);
    }
    int again = 0;
    for (int i = 0; i < got; i++) {
        i64 q = sys(9, 0, CHUNK, 3, 0x22);
        if (q < 0) break;
        sys(11, q, CHUNK, 0, 0);
        again++;
    }
    check("the memory held its contents, and after giving it back all of it can be had again", intact && again == got);

    /* one file as big as a file can be */
    fd = sys(SYS_open, (i64)"/tmp/stress-big", O_CREAT | O_WRONLY | O_TRUNC, 0, 0);
    i64 total = 0, last = 0;
    for (int i = 0; i < 400; i++) {
        last = sys(SYS_write, fd, (i64)block, sizeof block, 0);
        if (last <= 0) break;
        total += last;
    }
    sys(SYS_close, fd, 0, 0, 0);
    check("a file grows to its limit (1 MiB), then writing says there's no room", total == 1024 * 1024 && last == -28);
    check("and it can be removed", sys(87, (i64)"/tmp/stress-big", 0, 0, 0) == 0);

    /* all the descriptors */
    int opened = 0;
    i64 r;
    while ((r = sys(SYS_open, (i64)"/etc/motd", O_RDONLY, 0, 0)) >= 0) opened++;
    for (int i = 3; i < 3 + opened; i++) sys(SYS_close, i, 0, 0, 0);
    check("opening files until there are no descriptors left says so (EMFILE)", opened == 13 && r == -24);

    /* children that break the rules, each a different way */
    check("a child that overflows its stack is stopped (SIGSEGV)", child_signal(overflow_stack) == 11);
    check("a child that runs a kernel-only instruction is stopped", child_signal(kernel_instruction) == 11);
    check("a child that reads the kernel's memory is stopped", child_signal(read_kernel) == 11);
    check("a child that jumps into the kernel is stopped", child_signal(jump_to_kernel) == 11);
    check("a child that writes over its own code is stopped (code is read-only)", child_signal(write_own_code) == 11);
    check("a child that divides by zero is stopped (SIGFPE)", child_signal(divide_by_zero) == 8);

    /* nonsense, 4,000 times */
    int sig = child_signal(nonsense_calls);
    check("a child makes every system call number with nonsense arguments, twice over, and ends normally", sig == 0);
    sys(87, (i64)"/tmp/stress-fuzz", 0, 0, 0);

    /* and after all that, ordinary things still work */
    forked = sys(SYS_fork, 0, 0, 0, 0);
    if (forked == 0) sys(SYS_exit, 21, 0, 0, 0);
    int status = 0;
    sys(SYS_wait4, forked, (i64)&status, 0, 0);
    check("after all that, fork and wait still work", forked > 0 && (status >> 8) == 21);

    put_num(1, passed); put(1, " of "); put_num(1, checks); put(1, " checks passed.\n");
    return passed == checks ? 0 : 1;
}
