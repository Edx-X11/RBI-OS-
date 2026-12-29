/* user/chello.c: a C program for Linux, with no C library, run unchanged by the RBI Kernel. (BSD-2-Clause)
 *
 * Built by gcc as a static x86-64 Linux program. Everything it asks the kernel for goes through the `syscall`
 * instruction with Linux's numbers, so it also runs on Linux itself:
 *   gcc -static -nostdlib -ffreestanding -fno-pie -no-pie -O2 -march=x86-64 -o chello user/chello.c && ./chello
 *
 *   chello            say hello, then try the kernel's services one by one
 *   chello ask        ask for your name and greet you (reads a line from the keyboard)
 *   chello spin       loop for ever, to try Ctrl+C
 */
typedef unsigned long u64;
typedef long i64;

static i64 sys(i64 n, i64 a, i64 b, i64 c, i64 d, i64 e, i64 f) {
    register i64 r10 __asm__("r10") = d;
    register i64 r8 __asm__("r8") = e;
    register i64 r9 __asm__("r9") = f;
    i64 ret;
    __asm__ volatile("syscall" : "=a"(ret) : "a"(n), "D"(a), "S"(b), "d"(c), "r"(r10), "r"(r8), "r"(r9) : "rcx", "r11", "memory");
    return ret;
}

__asm__(".globl _start\n_start:\n  mov %rsp, %rdi\n  and $-16, %rsp\n  call cmain\n  mov %eax, %edi\n  mov $60, %eax\n  syscall\n");

static u64 len(const char *s) { u64 n = 0; while (s[n]) n++; return n; }
static void out(const char *s) { sys(1, 1, (i64)s, (i64)len(s), 0, 0, 0); }
static int same(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }

static void num(i64 v) {
    char b[24];
    int i = 23;
    int neg = v < 0;
    u64 u = neg ? (u64)(-v) : (u64)v;
    b[i] = 0;
    do { b[--i] = (char)('0' + u % 10); u /= 10; } while (u);
    if (neg) b[--i] = '-';
    out(b + i);
}

static int checks, passed;
static void check(const char *what, int ok) {
    checks++;
    passed += ok;
    out(ok ? "  ok    " : "  WRONG ");
    out(what);
    out("\n");
}

int counter = 41;               /* .data: comes from the file */
char scratch[8192];             /* .bss: the kernel must hand it over zeroed */
double half = 0.5;

struct utsname { char sysname[65], nodename[65], release[65], version[65], machine[65], domain[65]; };

int cmain(u64 *sp) {
    int argc = (int)sp[0];
    char **argv = (char **)(sp + 1);

    if (argc > 1 && same(argv[1], "spin")) {
        out("Spinning. Press Ctrl+C to stop me.\n");
        for (;;) { }
    }
    if (argc > 1 && same(argv[1], "ask")) {
        char name[64];
        out("What's your name? ");
        i64 n = sys(0, 0, (i64)name, 63, 0, 0, 0);
        if (n <= 0) { out("\nNobody there.\n"); return 1; }
        if (name[n - 1] == '\n') n--;
        name[n] = 0;
        out("Hello, ");
        out(name);
        out("! Nice to meet you.\n");
        return 0;
    }

    out("Hello from C! A static Linux program, running on the RBI Kernel.\n");
    out("Arguments:");
    for (int i = 0; i < argc; i++) { out(" ["); out(argv[i]); out("]"); }
    out("\n");

    struct utsname u;
    check("uname answers", sys(63, (i64)&u, 0, 0, 0, 0, 0) == 0);
    out("        system "); out(u.sysname); out(" "); out(u.release); out(" on "); out(u.machine); out("\n");

    counter++;
    check("initialised data arrived (41 + 1 = 42)", counter == 42);
    int zero = 1;
    for (int i = 0; i < 8192; i++) if (scratch[i]) zero = 0;
    check("uninitialised data starts as zeros", zero);
    volatile double d = half;
    d = d * 8.0 + 0.25;
    check("floating point works (SSE is on)", d == 4.25);

    i64 heap = sys(12, 0, 0, 0, 0, 0, 0);
    i64 grown = sys(12, heap + 3 * 4096 + 100, 0, 0, 0, 0, 0);
    char *h = (char *)heap;
    for (int i = 0; i < 3 * 4096 + 100; i++) h[i] = (char)i;
    check("brk grows the heap, and it holds what's written", grown == heap + 3 * 4096 + 100 && h[4097] == 1 && h[12387] == (char)12387);
    check("brk shrinks it again", sys(12, heap, 0, 0, 0, 0, 0) == heap);

    char *m = (char *)sys(9, 0, 65536, 3, 0x22, -1, 0);
    int mapped = (i64)m > 0;
    if (mapped) { for (int i = 0; i < 65536; i += 4096) mapped = mapped && m[i] == 0; m[65535] = 7; }
    check("mmap gives 64 KiB of zeroed memory", mapped && m[65535] == 7);
    check("munmap takes it back", sys(11, (i64)m, 65536, 0, 0, 0, 0) == 0);

    const char *path = "/tmp/from-c.txt";
    const char *text = "written by a C program\n";
    i64 fd = sys(2, (i64)path, 0x241, 0644, 0, 0, 0);          /* O_WRONLY | O_CREAT | O_TRUNC */
    i64 wrote = sys(1, fd, (i64)text, (i64)len(text), 0, 0, 0);
    sys(3, fd, 0, 0, 0, 0, 0);
    char back[64];
    fd = sys(2, (i64)path, 0, 0, 0, 0, 0);
    i64 got = sys(0, fd, (i64)back, 63, 0, 0, 0);
    sys(3, fd, 0, 0, 0, 0, 0);
    if (got >= 0) back[got] = 0;
    check("a file written, closed, opened and read back", fd >= 3 && wrote == (i64)len(text) && got == wrote && same(back, text));

    check("a missing file says ENOENT", sys(2, (i64)"/no/such/file", 0, 0, 0, 0, 0) == -2);
    check("a pointer into the kernel is refused (EFAULT)", sys(1, 1, (i64)0xffffffff80000000UL, 8, 0, 0, 0) == -14);
    check("an unknown system call says ENOSYS", sys(9999, 0, 0, 0, 0, 0, 0) == -38);
    check("getpid answers", sys(39, 0, 0, 0, 0, 0, 0) > 0);

    num(passed); out(" of "); num(checks); out(" checks passed.\n");
    return passed == checks ? 7 : 1;       /* 7, so the shell can show an exit code that isn't 0 */
}
