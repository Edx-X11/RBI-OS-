# Using the Shell

When the RBI Kernel has started, the screen shows the RBI Kernel banner, a few lines about what came up, and the
prompt:

```text
[ ok ] Serial COM1 and the E_DX Rose screen are up.
[ ok ] Memory: 254 MiB free, in 4 KiB pages.
[ ok ] Interrupt table loaded; the PIC sends IRQs to vectors 32-47.
[ ok ] Timer at 100 Hz and the PS/2 keyboard (UK layout) are on.

Welcome to the RBI Kernel 0.2. Type help to see what you can do.
rbi>
```

## Commands

| Command | What it does |
|---|---|
| `help` | lists the commands |
| `about` | what the RBI Kernel is and who made it |
| `mem` | physical memory: how much is free, how much in all, and the page counts |
| `uptime` | time since the kernel started, and the timer ticks behind it |
| `date` | the date and time, from the PC's clock (taken as UTC) |
| `desktop` | the desktop: windows, a Start menu, a terminal and a file browser. See [[The Desktop|Desktop]] |
| `cpuinfo` | the processor's maker and model, from `cpuid` |
| `echo TEXT` | prints `TEXT` back, £ and ¬ included |
| `echo TEXT > FILE`, `echo TEXT >> FILE` | writes `TEXT` to a file (making it if needed), or adds it to the end |
| `ls [PATH]` | what a folder holds: folders with a `/`, files with their size |
| `cd [PATH]` | goes into a folder; `cd` alone goes to `/`. The prompt shows where you are: `rbi /home> ` |
| `pwd` | the folder you are in |
| `cat FILE` | shows a file |
| `write FILE TEXT` | puts `TEXT` in a file, replacing what it held |
| `mkdir PATH`, `touch FILE` | makes a folder, or an empty file |
| `rm PATH` | removes a file or an empty folder (not `/`, and not the folder you are in) |
| `run FILE [ARGS]` | runs a program. One in `/bin` runs by its name alone: `hello`, `chello`, `crash`, `tasks`, and `sh`, a second shell that runs in Ring 3 and has pipes (`hello | wc`). Ctrl+C stops it and everything it started. See [[Programs]] |
| `layout uk`, `layout us` | switches the keyboard layout; `layout` on its own says which is on |
| `clear` | clears the screen back to the banner |
| `reboot` | restarts the machine through the keyboard controller |

## Files

The kernel keeps a filesystem in memory. It starts with `/etc` (holding `motd`), `/home` and `/tmp`. Paths work the
way they do on Linux and FreeBSD: `/` starts from the top, anything else from the folder you are in, and `.` and
`..` mean here and one up. Names are up to 27 characters and a file holds up to 1 MiB. Nothing is saved to a disk
yet, so files are gone at the next boot.

```text
rbi> cd home
rbi /home> mkdir matta
rbi /home> cd matta
rbi /home/matta> echo first line > notes.txt
rbi /home/matta> echo second line >> notes.txt
rbi /home/matta> cat notes.txt
first line
second line
rbi /home/matta> ls
  notes.txt                   23 bytes
rbi /home/matta> rm ..
rm: ..: that folder is in use.
```

A real session, from the QEMU test (UEFI firmware, 256 MiB of memory):

```text
rbi> mem
Physical memory: 208 MiB free of 254 MiB
Pages (4 KiB):   53464 free, 11671 in use, 65135 in all
rbi> cpuinfo
Vendor:  AuthenticAMD (highest leaf 13)
Model:   QEMU Virtual CPU version 2.5+
rbi> uptime
Up 0m 2s (235 ticks at 100 Hz)
rbi> echo "hi" £5 @ #
"hi" £5 @ #
```

## Typing

- **Backspace** removes the last character, whole: £ counts as one.
- **Shift** and **Caps Lock** work as on any keyboard; Caps Lock only changes letters.
- **Arrow keys**, Home, End and Delete are recognised but don't do anything yet. There's no command history.
- Lines can be up to 120 characters long.

## Keyboard layouts

The UK layout is on from the start. These are the keys that differ:

| Key | UK | UK with Shift | US | US with Shift |
|---|---|---|---|---|
| `2` | 2 | `"` | 2 | `@` |
| `3` | 3 | `£` | 3 | `#` |
| `'` (left of Enter) | `'` | `@` | `'` | `"` |
| `#` (by Enter on UK keyboards) | `#` | `~` | `\` | `\|` |
| `` ` `` (left of 1) | `` ` `` | `¬` | `` ` `` | `~` |
| `\` (left of Z on UK keyboards) | `\` | `\|` | `\` | `\|` |

## The serial port

Everything on screen also goes to COM1 at 38400 baud, 8 bits, no parity, one stop bit. In QEMU, `-serial stdio`
shows it in the terminal. £ and ¬ are sent as UTF-8, so they show properly in any modern terminal.

The serial port is a full second console:

- **Colours.** Every colour change is sent as a terminal colour code (`ESC [ 38;2;r;g;b m`), so the `[ ok ]` tags,
  the pink `rbi>` prompt and red errors look the same in a terminal as on the screen. `clear` sends `ESC [ 2J ESC [ H`,
  which clears the terminal too.
- **Typing.** The shell reads keys from the serial port as well as the keyboard. Return (CR, or CR LF) runs the line,
  Backspace (DEL or ^H) rubs out, and arrow and function keys are skipped.
- **The screen reads the codes too.** Text that reaches the console with colour codes in it (from your own kernel
  code, say) is drawn in those colours: 30-37 and 90-97 are the 16 E_DX Rose terminal colours, `38;5;n` picks one of
  them, `38;2;r;g;b` any colour, and `0` or `39` goes back to the normal text colour.

[RB-Term](https://github.com/Edx-X11/-RB-Term) has profiles for this: **RBI Kernel (QEMU)** boots the kernel with its
serial console in a tab, and **RBI Kernel (serial)** opens a real serial port at 38400 baud.

## When something goes wrong

If the CPU hits an error in the kernel (a page fault, say), the kernel shows what happened in red and stops. For
example (the numbers differ each time):

```text
[KERNEL PANIC] page fault (vector 14, error code 2)
  at rip 0xffffffff80001a2c, reading or writing 0x10
  rax 0x10  rsp 0xffff80000ff9ef90  rflags 0x10046
RBI Kernel has stopped. Restart the machine.
```

The exception's name, the instruction's address and, for a page fault, the address it touched are the place to
start looking.
