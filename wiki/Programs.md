# Programs

Since 0.3 the RBI Kernel runs **programs**: code that lives outside the kernel, in its own memory, and has to ask
the kernel for everything.

```text
rbi> hello
Hello from Ring 3! This program runs outside the kernel.
It worked out fib(20) = 6765 with its own stack, in its own address space.
rbi> chello one two
Hello from C! A static Linux program, running on the RBI Kernel.
Arguments: [chello] [one] [two]
  ok    uname answers
  ...
13 of 13 checks passed.
[chello ended with exit code 7]
rbi> crash
About to write to address 16, which isn't mine...
crash was stopped: it touched memory it hasn't got, at address 0x10. The kernel is fine.
```

When the CPU stops a program for another reason, the shell names it and shows where the program was and the bytes
of the instruction there, for example `invalid opcode, at its instruction 0x401422 (bytes c5 dd 76 e4 ...)`.

## Running one

| Type | What happens |
|---|---|
| `hello` | runs `/bin/hello`: any program in `/bin` runs by its name |
| `run /bin/hello` | runs a program by its path |
| `chello one two` | words after the name are the program's arguments |
| `ls /bin` | the programs on board |
| Ctrl+C | stops a running program (on the PS/2 keyboard) |

Three programs are built into the kernel image and put in `/bin` when it starts:

| Program | Written in | What it shows |
|---|---|---|
| `hello` | RBIScript (`user/hello.rbis`) | printing through a system call, its own stack |
| `chello` | C (`user/chello.c`), built by gcc | a Linux program running unchanged: arguments, data, floating point, `brk`, `mmap`, files, and the kernel refusing bad pointers. `chello ask` reads a line you type; `chello spin` loops for ever so you can try Ctrl+C |
| `crash` | RBIScript (`user/crash.rbis`) | a program breaking the rules is stopped and the kernel carries on |

## What "outside the kernel" means

An x86-64 CPU runs code in **rings**. The kernel runs in Ring 0 and may do anything. A program runs in **Ring 3**:

- It sees only **its own memory**. Each program gets its own set of page tables (an *address space*), so the
  same address in two programs is two different pieces of memory, and the kernel's memory is out of reach.
- It can't touch hardware. To print, read a key or open a file it executes the `syscall` instruction, which
  jumps into the kernel at one fixed place; the kernel does the job and returns.
- If it breaks a rule (touches memory it hasn't got, runs a kernel-only instruction), the CPU stops it and tells
  the kernel. The kernel ends the program, frees its memory, and goes back to the shell.

The pieces, each one a short file you can read:

| File | What it does |
|---|---|
| `kernel/gdt.rbis` | the segment table with Ring 3's segments, and the TSS that names the kernel's stack for interrupts that arrive while a program runs |
| `kernel/vm.rbis` | 4-level page tables: making an address space, giving a program pages, reaching its memory safely |
| `kernel/elf.rbis` | reads a program file (ELF64) and puts its segments in memory |
| `kernel/proc.rbis` | the `syscall` entry point, stepping into Ring 3 and back out, the program's first stack |
| `kernel/syscall.rbis` | every system call |

## System calls

The numbers, arguments and error codes are **Linux's** (for x86-64). They are a documented interface that every
static Linux program is written against, so matching them means a program built for Linux can run here unchanged,
as far as the calls it makes are in the table below. FreeBSD does the same thing in its Linux compatibility layer.
The code behind them is the RBI Kernel's own; nothing is copied from Linux.

| Number | Call | Here |
|---|---|---|
| 0, 1, 20 | `read`, `write`, `writev` | the terminal (0 is the keyboard, a line at a time; 1 and 2 are the screen) and files |
| 2, 257, 3 | `open`, `openat`, `close` | files in the in-memory filesystem; create, truncate and append; 16 open at once |
| 4, 5, 6 | `stat`, `fstat`, `lstat` | kind and size |
| 8 | `lseek` | |
| 9, 11 | `mmap`, `munmap` | fresh zeroed memory (anonymous and private only: what `malloc` asks for) |
| 12 | `brk` | the heap, up to 64 MiB |
| 16 | `ioctl` | "is this a terminal?" and its size |
| 35, 228 | `nanosleep`, `clock_gettime` | time since boot, in 10 ms steps |
| 39, 186, 102... | `getpid`, `gettid`, `getuid`... | 1, and user 0: one program, one user so far |
| 60, 231 | `exit`, `exit_group` | |
| 63 | `uname` | `RBI`, the kernel's version, `x86_64` |
| 79, 80, 83, 84, 87 | `getcwd`, `chdir`, `mkdir`, `rmdir`, `unlink` | |
| 158 | `arch_prctl` | setting FS, where C libraries keep per-thread data |
| 318 | `getrandom` | **not** good enough for keys or passwords yet (see below) |
| 10, 13, 14, 28, 131, 218 | `mprotect`, signals, `madvise`, `set_tid_address` | accepted and ignored for now |

Anything else answers `ENOSYS` ("not implemented"), and the first few are named on the screen, so it's plain what
a program is missing.

A program's pointers are never trusted. The kernel reaches a program's memory only by looking the address up in
that program's page tables, so a pointer into the kernel, or to memory the program hasn't got, gets `EFAULT`
instead of doing harm. The unit tests and `chello` both try it.

## Writing your own

In RBIScript, any program that builds with `--target linux` runs:

```sh
rbis build user/hello.rbis --target linux -o hello     # runs on Linux as it is...
```

Put the source in `user/` and build the kernel: `tools/embed-programs.py` builds everything in `user/` (`.rbis`
with rbis, `.c` with gcc as a static program with no C library) and the kernel puts them in `/bin` at boot.

C programs can't use a C library yet; `user/chello.c` shows how to make system calls directly. The same file
builds and runs on Linux, which is a handy way to check a program before booting it.

## Limits, for now

- **One program at a time**, and the shell waits for it. Tasks and a scheduler are the next step on the
  [[Roadmap]].
- **Static, fixed-address programs only.** No shared libraries, no position-independent programs. A program built
  against glibc or musl needs more calls than are here.
- **Programs come from the kernel image.** There is no disk driver yet, and files (including what programs
  write) live in memory until the machine restarts.
- **Random numbers are weak.** `getrandom` mixes the CPU's cycle counter into a small generator. It's fine for
  hash seeds; don't make keys with it.
- **SSE2, not AVX.** The kernel switches on the floating point and SSE every x86-64 CPU has. AVX isn't on yet, so
  a program built for a newer CPU level (`-march=x86-64-v3`, `-march=native`) is stopped with "invalid opcode"
  at its first AVX instruction. Build C programs with `-march=x86-64`, as `tools/embed-programs.py` does.
- **No signals, no `fork`, no pipes, no threads.**
- Ctrl+C is read from the PS/2 keyboard only. A program that never ends, started from a serial terminal, needs
  the keyboard (or a restart) to stop it.
- A file can hold 1 MiB, so that's the largest program.
