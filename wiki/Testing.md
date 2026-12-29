# Testing

Every push runs two kinds of test (`.github/workflows/ci.yml`).

## Unit tests: the kernel's logic on Linux

`tests/unit/*_test.rbis` import the whole kernel (`kernel/os.rbis`) and are built with `rbis build --target
linux`, so they run as ordinary programs. Each prints what it does, and `tests/run_unit.sh` compares that with the
`.out` file next to it.

| Test | What it checks |
|---|---|
| `ansi_test` | colour codes the screen understands (16 colours, 256-colour and true colour, reset, clear, titles) and keys from a terminal (CR, CR LF, DEL, arrows skipped) |
| `keymap_test` | scan codes to characters: both layouts, shift, caps lock, £ and ¬, the UK-only keys, arrows |
| `pmm_test` | the page allocator on a made-up 64-page machine: freeing ranges, reserving, allocating, running out |
| `heap_test` | the kernel heap on a made-up 64-page machine: slot sizes, alignment, zeroing, reuse, big blocks, `krealloc`, running out, and freeing twice or the wrong address |
| `vm_test` | page tables on a made-up 256-page machine: address spaces kept apart, read-only and writable pages, copying in and out of a program's memory, running out, everything freed; and the segment table's entries |
| `proc_test` | loading programs and answering system calls on a made-up 1024-page machine: files that aren't programs (text, 32-bit, ARM, segments in the kernel's half), the first stack and arguments, then some sixty system calls through the real dispatcher: files, `brk`, `mmap`, bad pointers, a full file table, and loading with memory nearly full |
| `task_test` | several tasks on a made-up 2048-page machine, with the test playing the timer: `fork` and separate memory, a pipe between parent and child (waiting, waking, end of input, a full pipe, `EPIPE`), `dup2`, `wait4` and exit codes, `execve` with arguments, sleeping until a tick, whose turn is next, `kill`, a full task table, typed lines and Ctrl+D, Ctrl+C, and every page and heap block given back |
| `desktop_test` | the desktop with no screen: mouse packets (signs, overflow, the edges, a lost byte), the terminal's grid (wrapping, scrolling, Backspace, colours, clear), drawing into a picture in memory (clipping, shades, text), and the window manager driven by made-up clicks (the Start menu, opening and closing, the file browser, dragging, which window is in front) |
| `tar_test` | unpacking a tar archive into the filesystem: folders, files over several blocks, an empty file, paths that need the header's prefix field, a file that replaces one already there; links, devices, `..` and over-long names left out; and damaged archives (a changed header, cut off mid-file, a size past the end, not a tar at all) stopped cleanly |
| `rtc_test` | the clock: dates to seconds since 1970 and back (leap days, 30,000 moments there and back), the chip's BCD and binary, 12- and 24-hour formats, and nonsense refused |
| `shell_test` | every command's output, unknown commands, extra spaces, backspace, £ in a line |

```sh
sh tests/run_unit.sh path/to/rbis.jar
```

## QEMU tests: the real thing, booted

`tests/qemu_test.py` boots `build/rbi-kernel.iso` in QEMU, once with BIOS firmware and once with UEFI (OVMF), and
uses the kernel as a person would. It presses real PS/2 keys through QEMU's monitor (`sendkey`) and reads the
answers from the serial port. It checks:

- the boot messages, and that the timer really ticks (about 100 ticks in a second and a half)
- programs: `hello`, `chello`, `crash`, `tasks`, the Ring 3 shell `sh` with pipes and redirection, and `clib`
  (a C program linked against musl), each checking itself and printing how many checks passed
- `stress`, a program that tries to break the kernel (all the memory, a full file, no descriptors left, six
  kinds of fault, 4,000 nonsense system calls), after which ordinary programs must still run
- the desktop: `desktop` is typed, then QEMU's PS/2 mouse is moved and clicked: the Start menu, the file
  browser, dragging a window to an exact place, leaving again. Screenshots are checked for the wallpaper, the
  taskbar, the windows and the terminal's text
- both kinds of CPU: the UEFI run uses the fullest CPU QEMU emulates (with AVX), the BIOS run QEMU's plain
  default (SSE only), so both ways of keeping a task's floating point registers are booted. Where the musl the
  image was built with needs a newer CPU than the plain one, `clib` is reported as `[SKIP]` on that run
- the screen: a screenshot's top row is the E_DX Rose accent colour, and its background is E_DX Rose
- every command: `help`, `about`, `mem` (it should report close to QEMU's 256 MiB), `cpuinfo`, `uptime`, `echo`,
  `layout`, `clear`, and an unknown command
- the keyboard: capitals through Shift; on UK, Shift+2 is `"`, Shift+3 is `£` and Shift+' is `@`; on US, Shift+2 is
  `@`; backspace
- the serial port as a terminal: the `[ ok ]` tags arrive in green and the prompt in pink as colour codes, `clear`
  clears the terminal, and commands typed over the serial port (with DEL for Backspace and an arrow key thrown in) run

Each check prints `[PASS]` or `[FAIL]`. The full serial session and a small screenshot go in the CI log, and
full-size screenshots and the serial log (`serial.txt` without the colour codes, `serial-ansi.txt` with them) are
saved with each run.

```sh
python3 tests/qemu_test.py build/rbi-kernel.iso bios build/test-bios
python3 tests/qemu_test.py build/rbi-kernel.iso uefi build/test-uefi
```

## The compiler's own tests

The RBI Kernel leans on `rbis build`, which RBIScript tests separately. Its CI checks that whole programs match
GNU `as` byte for byte, and boots kernels that catch a breakpoint and a page fault. It also boots a Secure Boot
signed image, and checks that an image whose kernel changed after signing is refused.
