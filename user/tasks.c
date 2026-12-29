/* user/tasks.c: several tasks at once, tried from a program. (BSD-2-Clause)
 *
 * fork, wait, pipes, exec, sleeping, and the timer taking the CPU away from a task that never gives it up. A
 * static Linux program with no C library, so it runs on Linux too and should print the same:
 *   gcc -static -nostdlib -ffreestanding -fno-pie -no-pie -O2 -march=x86-64 -o tasks user/tasks.c && ./tasks
 * (On Linux the exec check needs a /bin/hello that prints "Hello from Ring 3!"; without one that check says WRONG.)
 */
typedef unsigned long u64;
typedef long i64;

static i64 sys(i64 n, i64 a, i64 b, i64 c, i64 d) {
    register i64 r10 __asm__("r10") = d;
    i64 ret;
    __asm__ volatile("syscall" : "=a"(ret) : "a"(n), "D"(a), "S"(b), "d"(c), "r"(r10) : "rcx", "r11", "r8", "r9", "memory");
    return ret;
}

__asm__(".globl _start\n_start:\n  mov %rsp, %rdi\n  and $-16, %rsp\n  call cmain\n  mov %eax, %edi\n  mov $60, %eax\n  syscall\n");

#define READ 0
#define WRITE 1
#define CLOSE 3
#define PIPE 22
#define DUP2 33
#define NANOSLEEP 35
#define GETPID 39
#define FORK 57
#define EXECVE 59
#define EXIT 60
#define WAIT4 61
#define KILL 62
#define GETPPID 110
#define CLOCK_GETTIME 228

static u64 len(const char *s) { u64 n = 0; while (s[n]) n++; return n; }
static void out(const char *s) { sys(WRITE, 1, (i64)s, (i64)len(s), 0); }
static int has(const char *text, const char *part) {
    for (; *text; text++) {
        const char *a = text, *b = part;
        while (*b && *a == *b) { a++; b++; }
        if (!*b) return 1;
    }
    return 0;
}
static void num(i64 v) {
    char b[24];
    int i = 23;
    b[i] = 0;
    do { b[--i] = (char)('0' + v % 10); v /= 10; } while (v);
    out(b + i);
}
static void quit(int code) { sys(EXIT, code, 0, 0, 0); for (;;) { } }
static i64 wait_for(i64 pid, int *status) { return sys(WAIT4, pid, (i64)status, 0, 0); }
static void sleep_ms(i64 ms) { i64 t[2] = { ms / 1000, (ms % 1000) * 1000000 }; sys(NANOSLEEP, (i64)t, 0, 0, 0); }
static i64 now_ms(void) { i64 t[2]; sys(CLOCK_GETTIME, 1, (i64)t, 0, 0); return t[0] * 1000 + t[1] / 1000000; }

/* Writes all n bytes, however few the pipe takes at a time. */
static i64 write_all(int fd, const char *p, i64 n) {
    i64 done = 0;
    while (done < n) {
        i64 w = sys(WRITE, fd, (i64)(p + done), n - done, 0);
        if (w <= 0) return w;
        done += w;
    }
    return done;
}

static int checks, passed;
static void check(const char *what, int ok) {
    checks++;
    passed += ok;
    out(ok ? "  ok    " : "  WRONG ");
    out(what);
    out("\n");
}

int shared = 5;
static char big[20000];

/* A long sum in floating point. The numbers live in the CPU's vector registers while it runs, so if the kernel
   let another task's registers show through when it switches tasks, the answer would come out different. */
static double work(double k) {
    double x = k, step = k * 0.5;
    for (long i = 0; i < 3000000; i++) x = x * 1.0000001 + step;
    return x;
}

int cmain(u64 *sp) {
    (void)sp;
    int status = 0;
    i64 me = sys(GETPID, 0, 0, 0, 0);
    out("tasks: I am task "); num(me); out(".\n");
    /* On Linux a write to a pipe with no reader also sends SIGPIPE, which would end this program; ask for the
       error code alone. (The RBI Kernel has no signals yet and accepts this call.) */
    u64 ignore[4] = { 1, 0, 0, 0 };
    sys(13, 13, (i64)ignore, 0, 8);

    /* fork and wait */
    i64 child = sys(FORK, 0, 0, 0, 0);
    if (child == 0) {
        shared = 99;                                     /* the child's own copy */
        quit(sys(GETPPID, 0, 0, 0, 0) == me ? 42 : 1);
    }
    i64 got = wait_for(child, &status);
    check("fork makes a child, and wait gets its exit code (42)", child > 0 && got == child && (status >> 8) == 42 && (status & 0x7f) == 0);
    check("the child changed its own copy of memory, not mine", shared == 5);
    check("with no children left, wait says so (ECHILD)", wait_for(-1, &status) == -10);

    /* a pipe each way: ping, pong */
    int to_child[2], to_parent[2];
    int piped = sys(PIPE, (i64)to_child, 0, 0, 0) == 0 && sys(PIPE, (i64)to_parent, 0, 0, 0) == 0;
    child = sys(FORK, 0, 0, 0, 0);
    if (child == 0) {
        char b[8];
        sys(CLOSE, to_child[1], 0, 0, 0);
        i64 n = sys(READ, to_child[0], (i64)b, 8, 0);     /* waits until the parent writes */
        if (n == 4 && b[0] == 'p' && b[1] == 'i') write_all(to_parent[1], "pong", 4);
        quit(0);
    }
    sys(CLOSE, to_child[0], 0, 0, 0);
    sys(CLOSE, to_parent[1], 0, 0, 0);
    sleep_ms(30);                                         /* so the child really is waiting on the empty pipe */
    write_all(to_child[1], "ping", 4);
    char reply[8] = { 0 };
    i64 n = sys(READ, to_parent[0], (i64)reply, 8, 0);
    check("ping down one pipe, pong back up another", piped && n == 4 && reply[0] == 'p' && reply[1] == 'o');
    n = sys(READ, to_parent[0], (i64)reply, 8, 0);
    check("when the writer has gone, reading says end of input", n == 0);
    wait_for(child, &status);
    check("writing to a pipe nobody reads fails (EPIPE)", sys(WRITE, to_child[1], (i64)"x", 1, 0) == -32);
    sys(CLOSE, to_child[1], 0, 0, 0);
    sys(CLOSE, to_parent[0], 0, 0, 0);

    /* more than a pipe holds: the writer has to wait for the reader, again and again */
    int p[2];
    sys(PIPE, (i64)p, 0, 0, 0);
    child = sys(FORK, 0, 0, 0, 0);
    if (child == 0) {
        sys(CLOSE, p[0], 0, 0, 0);
        for (int i = 0; i < 20000; i++) big[i] = (char)(i * 7);
        i64 w = 0;
        for (int round = 0; round < 5; round++) w += write_all(p[1], big, 20000);
        quit(w == 100000 ? 0 : 1);
    }
    sys(CLOSE, p[1], 0, 0, 0);
    i64 total = 0, wrong = 0;
    for (;;) {
        n = sys(READ, p[0], (i64)big, 3000, 0);
        if (n <= 0) break;
        for (i64 i = 0; i < n; i++) if (big[i] != (char)(((total + i) % 20000) * 7)) wrong++;
        total += n;
    }
    sys(CLOSE, p[0], 0, 0, 0);
    wait_for(child, &status);
    check("100,000 bytes through a 4 KiB pipe, in order", total == 100000 && wrong == 0 && status == 0);

    /* the timer takes the CPU from a task that never asks for anything */
    child = sys(FORK, 0, 0, 0, 0);
    if (child == 0) { for (;;) { } }
    i64 before = now_ms();
    sleep_ms(100);
    i64 slept = now_ms() - before;
    int killed = sys(KILL, child, 9, 0, 0) == 0;
    got = wait_for(child, &status);
    check("a child that spins for ever doesn't stop me: I slept, then ended it", slept >= 90 && slept < 2000 && killed && got == child && (status & 0x7f) == 9);

    /* two children doing floating point at the same time, interrupted by the timer again and again */
    double want1 = work(1.0), want2 = work(2.0);
    i64 f1 = sys(FORK, 0, 0, 0, 0);
    if (f1 == 0) quit(work(1.0) == want1 ? 0 : 1);
    i64 f2 = sys(FORK, 0, 0, 0, 0);
    if (f2 == 0) quit(work(2.0) == want2 ? 0 : 1);
    int right = work(1.0) == want1;
    int s1 = 1, s2 = 1;
    wait_for(f1, &s1);
    wait_for(f2, &s2);
    check("three tasks do floating point at once and each keeps its own registers", want1 != want2 && right && s1 == 0 && s2 == 0);

    /* three children working at once, each for 200 ms: together about 200 ms, not 600 */
    before = now_ms();
    i64 kids[3];
    for (int k = 0; k < 3; k++) {
        kids[k] = sys(FORK, 0, 0, 0, 0);
        if (kids[k] == 0) { sleep_ms(200); quit(10 + k); }
    }
    int codes = 0;
    for (int k = 0; k < 3; k++) { wait_for(kids[k], &status); codes += status >> 8; }
    i64 took = now_ms() - before;
    check("three children sleep 200 ms each at the same time", codes == 33 && took >= 190 && took < 500);

    /* exec, with its output sent down a pipe: what a shell does for  hello | tasks */
    sys(PIPE, (i64)p, 0, 0, 0);
    child = sys(FORK, 0, 0, 0, 0);
    if (child == 0) {
        char *argv[] = { "hello", 0 };
        sys(DUP2, p[1], 1, 0, 0);
        sys(CLOSE, p[0], 0, 0, 0);
        sys(CLOSE, p[1], 0, 0, 0);
        sys(EXECVE, (i64)"/bin/hello", (i64)argv, 0, 0);
        quit(127);                                         /* only reached if exec failed */
    }
    sys(CLOSE, p[1], 0, 0, 0);
    total = 0;
    for (;;) {
        n = sys(READ, p[0], (i64)(big + total), 4000 - total, 0);
        if (n <= 0) break;
        total += n;
    }
    big[total] = 0;
    sys(CLOSE, p[0], 0, 0, 0);
    wait_for(child, &status);
    check("a child becomes /bin/hello (exec) and I read what it printed through a pipe", status == 0 && has(big, "Hello from Ring 3!") && has(big, "6765"));
    check("exec of a missing program fails (ENOENT) and the task carries on", sys(EXECVE, (i64)"/bin/nothing", 0, 0, 0) == -2);

    /* as many children as there's room for, all waiting on one pipe */
    sys(PIPE, (i64)p, 0, 0, 0);
    int made = 0, refused = 0;
    for (int k = 0; k < 24; k++) {
        child = sys(FORK, 0, 0, 0, 0);
        if (child == 0) {
            char b;
            sys(CLOSE, p[1], 0, 0, 0);
            sys(READ, p[0], (i64)&b, 1, 0);                /* until the parent closes its end */
            quit(0);
        }
        if (child > 0) made++; else if (child == -11) refused++;
    }
    sys(CLOSE, p[1], 0, 0, 0);
    int reaped = 0;
    while (wait_for(-1, &status) > 0) reaped++;
    sys(CLOSE, p[0], 0, 0, 0);
    out("        "); num(made); out(" children at once; "); num(refused); out(" more were refused (EAGAIN).\n");
    check("many children at once, all collected; a full task table refuses politely", made >= 8 && reaped == made && made + refused == 24);

    num(passed); out(" of "); num(checks); out(" checks passed.\n");
    return passed == checks ? 0 : 1;
}
