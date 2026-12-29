# Programs

The RBI Kernel runs **programs**: code that lives outside the kernel, in its own memory, and has to ask the kernel
for everything (since 0.3). Several run at once, start each other and talk through pipes (since 0.4). Since 0.5
there is a shell that is itself a program, and C programs linked against a C library run.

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

And there is a shell that is itself a program, with pipes:

```text
rbi> sh
RBI shell, running in Ring 3. Type help, or exit to go back.
rbi$ hello | wc
2 25 132
rbi$ echo saved by sh > /tmp/s.txt
rbi$ cat < /tmp/s.txt | cat | wc
1 3 12
rbi$ exit
rbi>
```

And C programs written the ordinary way, against a real C library, run too (`printf`, `malloc`, `fopen`, `fork`):

```text
rbi$ clib one
Hello from a C program linked against a real C library (musl), on the RBI Kernel.
I was started as "clib" with 1 argument.
  ok    printf formats numbers, text and floating point
  ok    malloc and free, 500 blocks of different sizes
  ...
11 of 11 checks passed.
```

## Running one

| Type | What happens |
|---|---|
| `hello` | runs `/bin/hello`: any program in `/bin` runs by its name |
| `run /bin/hello` | runs a program by its path |
| `chello one two` | words after the name are the program's arguments |
| `ls /bin` | the programs on board |
| Ctrl+C | stops what is running (from the keyboard or a serial terminal). In `sh` it stops the program `sh` is running and leaves you at `rbi$`. Pressed twice within a second, it stops everything, `sh` included |
| Ctrl+D | on an empty line: tells a program reading the keyboard that the input has ended |

These programs are on the **boot disk** and are in `/bin` once the kernel has started (see "Where programs come
from" below):

| Program | Written in | What it shows |
|---|---|---|
| `hello` | RBIScript (`user/hello.rbis`) | printing through a system call, its own stack |
| `chello` | C (`user/chello.c`), built by gcc | a Linux program running unchanged: arguments, data, floating point, `brk`, `mmap`, files, and the kernel refusing bad pointers. `chello ask` reads a line you type; `chello spin` loops for ever so you can try Ctrl+C |
| `crash` | RBIScript (`user/crash.rbis`) | a program breaking the rules is stopped and the kernel carries on |
| `sh` | C (`user/sh.c`) | a shell in Ring 3: runs programs with `fork`, `execve` and `wait4`; `A \| B` pipes, `> FILE`, `>> FILE`, `< FILE`; `cd`, `pwd`, `exit`, `help` |
| `ls`, `cat`, `wc`, `echo`, `env` | C (`user/*.c`) | the usual small tools, each about thirty lines, built on `user/rbi.h` |
| `clib`, `clibpie` | C with the **musl** C library (`user/libc/clib.c`) | an ordinary C program: `printf` with floating point, `malloc` of 500 blocks and of 3 MiB, `qsort`, files through `fopen`/`fgets`, `opendir`, `fork` with a pipe and `waitpid`, `usleep`, `execlp`. `clib` is linked at fixed addresses, `clibpie` as a static position-independent program. Only in images built where `musl-gcc` is installed (the releases are) |
| `stress` | C (`user/stress.c`) | tries to break the kernel from Ring 3: takes all the memory, fills a file to its limit, uses up the file descriptors, runs children that overflow their stack, run a kernel-only instruction, read and jump into the kernel's memory, write over their own code and divide by zero, and makes every system call number from 0 to 400 with nonsense arguments. It passes when the kernel is still standing and has taken everything back |
| `paint`, `clock` | C (`user/paint.c`, `user/clock.c`) | programs with a window of their own on [[The Desktop|Desktop]], on `user/rbiwin.h` |
| `tasks` | C (`user/tasks.c`) | several tasks at once: `fork`, `wait`, pipes both ways, 100,000 bytes through a 4 KiB pipe, `exec` with its output read through a pipe, sleeping, a child that spins for ever being interrupted by the timer, three tasks doing floating point at once, and filling the task table |

## Where programs come from

The kernel can't read a disk yet: it has no disk driver. But the bootloader can. Next to the kernel on the boot
image sits one archive, `disk.tar`, and Limine loads it into memory with the kernel. When the kernel starts it
unpacks the archive into `/` (`kernel/tar.rbis`), and from then on `/bin/sh` is a file like any other.

`sh build.sh` makes the archive: every program in `user/` goes in as `bin/NAME`, and everything under `disk/` in
the repository goes in as it is (`disk/etc/welcome` becomes `/etc/welcome`). To add a file to the system, put it
under `disk/`.

Two small programs, `hello` and `chello`, are also built into the kernel itself, so a kernel started without its
disk still has something to run, and says so in its boot messages.

Nothing is written back: files changed while the kernel runs live in memory and are gone at the next start.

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
| `kernel/task.rbis` | tasks, the scheduler, pipes, and the terminal that collects typed lines |
| `kernel/syscall.rbis` | every system call |

## Several at once

A running program is a **task**. Up to 16 exist at a time. The timer interrupts whichever is running 100 times a
second and the scheduler gives the next ready task its turn, round and round, so a task that never asks the kernel
for anything still can't keep the CPU.

- `fork` makes a second task that is a copy of the first, memory and all. `execve` turns a task into another
  program. `wait4` tells a parent how a child ended. Together they are how one program starts another.
- A **pipe** carries bytes from one task to another: 4 KiB at a time, the writer waiting when it's full and the
  reader when it's empty. `dup2` points a task's output at one, which is how `a | b` will work in a shell.
- A task that has to wait (for a key, a pipe, a child, a time) is set aside and costs nothing until something
  changes. With every task waiting, the CPU sleeps.

The shell waits until the program you ran, and every task it started, has ended.

One design rule keeps this small: a task is never left half-way through the kernel. When it has to wait, the kernel
backs it up onto its `syscall` instruction and sets it aside; when it's woken it simply makes the call again. So
there is one kernel stack rather than one per task, and switching tasks is saving one set of registers and loading
another. Linux and FreeBSD give each task a kernel stack instead, so a task can sleep inside a call; that is a
change for later, when drivers need it.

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
| 22, 293, 32, 33 | `pipe`, `pipe2`, `dup`, `dup2` | pipes between tasks |
| 24 | `sched_yield` | gives up the rest of a turn |
| 35, 228, 201, 96 | `nanosleep`, `clock_gettime`, `time`, `gettimeofday` | the task sleeps; the real date and time (from the PC's clock, taken as UTC) and time since boot, in 10 ms steps |
| 39, 110, 186, 102... | `getpid`, `getppid`, `gettid`, `getuid`... | the task's number, its parent's; user 0 (one user so far) |
| 57, 58 | `fork`, `vfork` | a copy of the task (the memory is copied at once, not shared until written) |
| 59 | `execve` | the task becomes another program, with its arguments and environment (up to 15 of each) |
| 61 | `wait4` | how a child ended, waiting for it unless told not to |
| 62 | `kill` | sends a signal: it ends the task unless the task ignores that signal |
| 60, 231 | `exit`, `exit_group` | |
| 63 | `uname` | `RBI`, the kernel's version, `x86_64` |
| 79, 80, 83, 84, 87 | `getcwd`, `chdir`, `mkdir`, `rmdir`, `unlink` | each task is in a folder of its own. A file that is open, or a folder a task is in, can't be removed (`EBUSY`): Linux would let you, and keep the file until it's closed |
| 217 | `getdents64` | the names in a folder |
| 21000, 21001, 21002 | `win_open`, `win_present`, `win_event` | the RBI Kernel's own, not Linux's: a window on the desktop. See [[The Desktop|Desktop]] |
| 158 | `arch_prctl` | setting FS, where C libraries keep per-thread data |
| 318 | `getrandom` | **not** good enough for keys or passwords yet (see below) |
| 10 | `mprotect` | changes whether pages may be written or run |
| 19 | `readv` | |
| 230 | `clock_nanosleep` | sleeping for a length of time |
| 13 | `rt_sigaction` | a task can ignore a signal (`SIG_IGN`) or take the default again; functions that run when a signal arrives aren't here yet |
| 14, 28, 72, 131, 218 | `rt_sigprocmask`, `madvise`, `fcntl`, `set_tid_address` | accepted and ignored for now |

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
with rbis, `.c` with gcc as a static program with no C library) and puts it on the boot disk as `/bin/NAME`.

In C there are two ways:

- **With a C library**: put the program in `user/libc/`. It is built with `musl-gcc -static` (musl is a small,
  MIT-licensed C library; `apt install musl-tools` or `pacman -S musl`), once at fixed addresses and once as a
  static position-independent program. Use the library as usual. What works is what the system calls above
  cover: `stdio`, `malloc`, strings, `qsort`, files and folders, `fork`/`exec`/`wait`, pipes, sleeping. What
  doesn't yet: signals, threads, sockets, `select`/`poll`, time zones.
- **Without one**: put it in `user/`. `user/rbi.h` stands in for the little a small tool needs: the system
  calls, a start-up that calls `main(argc, argv)`, and a few string helpers; `user/cat.c` is a good one to copy.

Everything in `user/` also builds and runs on Linux, which is a handy way to check a program before booting it.

A C library that your distribution built for newer CPUs (some now build everything for x86-64-v3, with AVX2)
makes programs that need such a CPU. On an older one the kernel stops them with "invalid opcode" and carries on.

## Limits, for now

- **16 tasks at most**, sharing one CPU. There are no threads, and nothing runs in the background: a shell
  waits for everything it started (no `&` yet).
- **`sh` is small**: no quotes, no variables, no `&&`, no wildcards, no scripts, no history.
- **Signals end a task or are ignored**, nothing in between: a program can't run a function of its own when one
  arrives. No job control, no sessions.
- **`fork` copies all of a task's memory** straight away (about 300 KiB for a small program). Copy-on-write
  comes later.
- **There is no `/dev`, `/proc`, `poll` or `select`.** Programs started from the kernel's shell get `PATH=/bin`
  and `HOME=/home`; `sh` passes its environment on but can't change it yet (no `export`).
- **Static programs only.** No shared libraries (no dynamic loader yet). Programs linked against **musl** run;
  glibc's static programs haven't been tried and are close to the 1 MiB a file can hold, which is also the
  largest program.
- **The boot disk is read once, into memory.** There is no disk driver yet, so files (including what programs
  write) live in memory until the machine restarts, and the archive has to fit in memory with room to spare.
  It holds plain files and folders only: links and devices in it are left out, as are names over 27 characters.
- **Random numbers are weak.** `getrandom` mixes the CPU's cycle counter into a small generator. It's fine for
  hash seeds; don't make keys with it.
- **AVX only where the CPU has it.** Each task has its own floating point and vector registers, saved and put
  back as tasks take turns (SSE always; AVX too on a CPU that has it). AVX-512 isn't switched on. A program
  built for a newer CPU than the one it runs on is stopped with "invalid opcode".
- **No sockets and no network.** The date comes from the PC's clock, read as UTC: on a PC that keeps local time
  there (as Windows does) it will be off by your time zone. There are no time zones yet.
