/* user/rbi.h: what a small C program needs to run on the RBI Kernel with no C library. (BSD-2-Clause)
 *
 * System calls by their Linux numbers, a start-up that calls main(argc, argv), and a few string helpers. Programs
 * that use it also build and run on Linux:
 *   gcc -static -nostdlib -ffreestanding -fno-pie -no-pie -O2 -march=x86-64 -I user -o cat user/cat.c
 */
#ifndef RBI_H
#define RBI_H

typedef unsigned long u64;
typedef long i64;

static inline i64 sys(i64 n, i64 a, i64 b, i64 c, i64 d) {
    register i64 r10 __asm__("r10") = d;
    i64 ret;
    __asm__ volatile("syscall" : "=a"(ret) : "a"(n), "D"(a), "S"(b), "d"(c), "r"(r10) : "rcx", "r11", "r8", "r9", "memory");
    return ret;
}

enum {
    SYS_read = 0, SYS_write = 1, SYS_open = 2, SYS_close = 3, SYS_stat = 4, SYS_pipe = 22, SYS_dup2 = 33,
    SYS_getpid = 39, SYS_fork = 57, SYS_execve = 59, SYS_exit = 60, SYS_wait4 = 61, SYS_getcwd = 79, SYS_chdir = 80,
    SYS_getdents64 = 217
};
enum { O_RDONLY = 0, O_WRONLY = 1, O_CREAT = 0x40, O_TRUNC = 0x200, O_APPEND = 0x400, O_DIRECTORY = 0x10000 };

int main(int argc, char **argv);
char **environ;                 /* NAME=value strings, ended by a null pointer */

/* The kernel leaves argc, argv..., 0, environment..., 0 on the stack. */
__asm__(".globl _start\n_start:\n  mov (%rsp), %rdi\n  lea 8(%rsp), %rsi\n  lea 16(%rsp,%rdi,8), %rax\n  mov %rax, environ(%rip)\n"
        "  and $-16, %rsp\n  call main\n  mov %eax, %edi\n  mov $60, %eax\n  syscall\n");

static inline u64 len(const char *s) { u64 n = 0; while (s[n]) n++; return n; }
static inline int same(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }

/* Writes all of it, however little a pipe takes at a time. */
static inline i64 put_bytes(int fd, const char *p, i64 n) {
    i64 done = 0;
    while (done < n) {
        i64 w = sys(SYS_write, fd, (i64)(p + done), n - done, 0);
        if (w <= 0) return w;
        done += w;
    }
    return done;
}
static inline void put(int fd, const char *s) { put_bytes(fd, s, (i64)len(s)); }
static inline void put_num(int fd, i64 v) {
    char b[24];
    int i = 23;
    b[i] = 0;
    do { b[--i] = (char)('0' + v % 10); v /= 10; } while (v);
    put(fd, b + i);
}
/* "NAME: WHAT: why" on the error output, from a negative error number. */
static inline void complain(const char *name, const char *what, i64 err) {
    put(2, name); put(2, ": "); put(2, what); put(2, ": ");
    put(2, err == -2 ? "there is no such file or folder" : err == -21 ? "that is a folder" : err == -20 ? "that isn't a folder"
        : err == -17 ? "that name is taken" : err == -16 ? "it's in use" : err == -24 ? "too many files are open"
        : err == -8 ? "it isn't a program" : "it didn't work");
    put(2, "\n");
}

#endif
