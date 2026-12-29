# How It Works

The RBI Kernel is about 900 lines of RBIScript in `kernel/`, comments included. `rbis build` compiles it to x86-64 machine code. The
code is identical, byte for byte, to what GNU `as` makes from the same assembly. This page follows the kernel from
power-on to the prompt.

## 1. Starting up

```text
power on
 └─► UEFI or BIOS firmware
      └─► Limine: 64-bit mode, paging, a stack, the screen, the memory map
           └─► _start (written by rbis build): sets up COM1, calls kmain
                └─► kmain (kernel/main.rbis)
```

Limine reads `boot/kernel.elf` from the image and checks it against the BLAKE2b hash in `limine.conf`. It loads the
kernel at `0xffffffff80000000` and jumps to `_start` with the CPU already in 64-bit mode. On the way it answers the
requests the kernel left in its data:

- the framebuffer (`framebuffer()`)
- the memory map (`memmap_count()`, `memmap_entry(i)`)
- where all physical memory is mapped (`hhdm_offset()`)

`kmain` then brings everything up in order:

```rbis-fragment
console_init()        // the screen, the banner, and putc drawing there
pmm_init()            // the page allocator, from Limine's memory map
interrupts_init()     // the interrupt table: every vector to on_interrupt
pic_init()            // IRQs moved to vectors 32-47, all masked
pit_init()            // the timer at 100 Hz (unmasks IRQ 0)
keyboard_init()       // empties the keyboard's buffer, unmasks IRQ 1
sti()                 // interrupts on
loop { shell_key(read_key()) }
```

## 2. The screen (`console.rbis`, `font8x8.rbis`)

`Screen` is a struct holding the framebuffer's address, size and pitch, with methods to fill rectangles, draw a
glyph from the 8x8 font, write text and scroll. Pixels are 32-bit `0xRRGGBB` in E_DX Rose colours.

The console keeps a column and row. `console_init` sets the prelude's `text_hook` to `console_putc`, so everything
the kernel prints (`print`, `puts`, the shell's echo) is drawn there and also sent to COM1. £ and ¬ arrive as two
UTF-8 bytes; the console waits for the second byte and draws the right glyph. When the text reaches the bottom, it
copies the screen up one line.

Colours travel as terminal escape codes (`ansi.rbis`). `set_fg` sends `ESC [ 38;2;r;g;b m` through `putc`, so the
serial port gets it as-is and a terminal shows the colour; `console_putc` feeds every byte through `ansi_feed`, a
small state machine (text, after ESC, inside `ESC [`, inside a title) that hands back text to draw or says what a
finished code asked for: a colour, clear, home or clear-to-end-of-line. The screen and the terminal on COM1 always
agree, because they read the same bytes.

`serial.rbis` goes the other way. `read_key` checks COM1's line status when the keyboard's ring buffer is empty;
`serial_translate` turns CR into Enter, DEL into Backspace and swallows `ESC [ ...` sequences, so a terminal like
RB-Term can drive the shell.

## 3. Interrupts (`interrupts.rbis`, `pic.rbis`, `pit.rbis`)

`on_interrupt` is the kernel's one `@interrupt` function. `rbis build` writes 256 small entry stubs, one per
vector. Each pushes its vector number (and a 0 where the CPU pushes no error code), saves every register, calls
`on_interrupt` with an `InterruptFrame`, then restores everything and returns with `iretq`.

| Vectors | What they are | What happens |
|---|---|---|
| 0-31 | CPU exceptions (divide by zero, page fault...) | `kernel_panic`: the name, `rip`, the faulting address, then stop |
| 32 | IRQ 0, the timer | `ticks += 1` |
| 33 | IRQ 1, the keyboard | the scan code goes into the ring buffer |
| 34-47 | the other IRQs | acknowledged (and checked for spurious IRQ 7 and 15) |

The two 8259 PICs start out sending IRQs as vectors 8-15, which in 64-bit mode are CPU exceptions, so `pic_init`
moves them to 32-47 and masks every line. Each driver unmasks its own line. The PIT is set to divide its 1.193 MHz
clock by 11931, about 100 ticks a second.

## 4. The keyboard (`keyboard.rbis`, `keymap.rbis`)

The interrupt only reads the scan code from port 0x60 into a 256-byte ring buffer. The shell takes codes out
(with interrupts off for that moment) and turns them into characters with `decode_scancode`, which tracks Shift,
Caps Lock and the `0xE0` prefix of the arrow keys. The layouts are tables of scan code to character, `UK_NORMAL`,
`UK_SHIFT`, `US_NORMAL` and `US_SHIFT`.

When there's no key, the shell runs `sti; hlt`: the CPU sleeps until the next interrupt, which is at most 10 ms
away because of the timer.

## 5. Memory (`pmm.rbis`)

The physical memory manager keeps one bit per 4 KiB page: 1 for in use, 0 for free.

1. Find the highest usable address in Limine's memory map. That sets how many pages the bitmap covers.
2. Put the bitmap in the first usable region big enough for it, reached through Limine's map of all physical memory
   (`physical address + hhdm_offset()`).
3. Mark every page in use, then free the usable regions' whole pages.
4. Lock page 0 (so a null pointer is never a valid page) and the bitmap's own pages.

`pmm_alloc_page()` hands out the next free page and `pmm_free_page()` takes it back; `pmm_alloc_run(n)` finds `n`
free pages in a row, for anything bigger than a page.

## 5½. The kernel heap (`heap.rbis`)

`kmalloc(size)` gives the kernel memory of any size, zeroed and 16-byte aligned; `kfree(p)` takes it back.

- **Small blocks (up to 1 KiB)** come from pages cut into slots of one size: 16, 32, 64, 128, 256, 512 or 1024
  bytes. Each size keeps a list of its free slots, and a page is cut up only when its list runs dry.
- **Bigger blocks** get whole pages in a row from `pmm_alloc_run`, and go straight back to the page allocator
  when they're freed.
- **Every page starts with a header** (`HeapPage`) saying which it is and how big, so `kfree` and `ksize` need only
  the address.
- **Mistakes are caught.** A freed slot is marked, so freeing it twice, or freeing an address that isn't the start
  of a block, does nothing and counts in `heap.bad_frees` instead of corrupting the lists.
- `krealloc(p, size)` moves a block to a new size, keeping what fits.

At boot, `heap_selftest()` runs every slot size, writes and reads back, frees and reuses, makes a three-page block
and tries both mistakes; the boot log says it passed, and `mem` shows the heap's blocks, bytes and pages.

## 5¾. Files (`fs.rbis`)

The kernel's first filesystem lives in memory, on the heap. Every folder and file is an `FsNode` from `kmalloc`:
its kind, its name, the folder it is in, and for a folder its first child. Children link to each other in name
order, so `ls` needs no sorting. A file's bytes are one block that doubles when a write outgrows it, up to 1 MiB.

- `fs_resolve(path)` walks a path one name at a time, from `/` or from the current folder, with `.` and `..`.
- `fs_create`, `fs_write` (replace or append), `fs_remove` and `fs_chdir` do the work; each failure leaves a reason
  in `fs.err` (no such file, name taken, not a folder, folder not empty, in use, no room).
- `/` can't be removed, nor can the folder you are in or one above it.
- Removing a file gives every block back: the unit test ends with the heap holding only `/`.

Nothing reaches a disk yet. That comes after the disk drivers; until then the next step is unpacking an archive
loaded by Limine into `/` at boot.

## 5⅘. The boot disk (`tar.rbis`)

Limine loads one more file with the kernel, `disk.tar`, and hands over where it is in memory (a *module*).
`disk_unpack_all` walks the archive: each 512-byte header gives a name, a size in octal and a checksum, and the
file's bytes follow, padded to 512. Folders on the way are made as needed, a file already there is replaced, and
anything that isn't a plain file or folder is left out. A header whose checksum is wrong stops the unpacking
there, with what came before kept. This is where `/bin` comes from.

## 5⅞. Programs (`gdt.rbis`, `vm.rbis`, `elf.rbis`, `proc.rbis`, `syscall.rbis`)

A program runs in Ring 3, in its own address space, and asks the kernel for things with `syscall`. Running one:

1. `task_spawn` (through `proc_image`) makes an address space (`vm_space_new`: a fresh top-level page table whose upper half is the
   kernel's), has `elf_load` put the file's segments in it, and builds the first stack: the arguments and a few
   facts for the program, as the System V ABI lays them out.
2. `sched_run` switches to those page tables and calls `user_resume`, which saves the kernel's place and drops to
   Ring 3 with `iretq`.
3. Each `syscall` lands in `syscall_entry`. It swaps to the kernel's stack, saves every register in the same frame
   an interrupt makes, and calls `syscall_dispatch`, which picks the call by its Linux number.
4. `exit`, a CPU exception from the program, or Ctrl+C ends the task (`task_end` frees every page it had) and
   `user_leave` goes back to the place `user_resume` saved, in the scheduler's loop.

Several programs run at once as **tasks** (`task.rbis`). `sched_run` is a loop on the shell's own stack: read any
typed keys, wake sleepers whose time has come, pick the next ready task and `user_resume` it. Control comes back
to the loop when the timer interrupts the task, or it has to wait, or it ends; each time, the task's registers
are copied from the interrupt frame into its slot first. A system call that has to wait answers `SYS_BLOCK`: the
dispatcher moves the saved `rip` back two bytes onto the `syscall` instruction and parks the task, so the call
runs again when it's woken. [[Programs]] explains why that keeps the kernel small.

The kernel never follows a program's pointer directly: `vm_copy_in` and `vm_copy_out` look each page up in the
program's own tables first. [[Programs]] has the table of system calls and the limits.

## 6. The shell (`shell.rbis`)

`shell_key` adds each key to a 128-byte line buffer and echoes it. Enter runs the line: `first_word` splits off the
command, and a `match` on its text picks the command. Each command is an ordinary function, `cmd_mem`,
`cmd_cpuinfo` and so on.

## The rules of kernel code

The RBI Kernel uses the bare-metal subset of RBIScript (the
[Bare Metal and Kernels](https://script.etworks.xyz/bare-metal.html) guide has it all):

- There's no heap yet. Buffers are `reserve(n)` at the top of a file, and tables are `const` lists.
- Structs are passed by reference, so a method changing `self.x` changes the caller's struct.
- A `"{x}"` string used as a value is built in a buffer that belongs to that line, so use it before that line runs
  again.
