# Writing Kernel Code

## Add a shell command

Say you want `ticks`, printing the raw timer count. Add a function to `kernel/shell.rbis`:

```rbis-fragment
fn cmd_ticks() {
    print("{ticks} ticks since boot")
    return 0
}
```

Then a line in `shell_run`'s `match`, and one in `cmd_help`:

```rbis-fragment
        "ticks" => cmd_ticks(),
```

```rbis-fragment
    print("  ticks        the timer count since boot")
```

Commands get the rest of the line as a string if they want it: `"echo" => print(rest)`.

## Try it without rebooting

The shell, the keymaps and the memory manager run as ordinary Linux programs: `rbis build --target linux` compiles
the same code with the screen and hardware left out. Add your command to `tests/unit/shell_test.rbis`:

```rbis-fragment
    type_line("ticks")
```

Run it and look at what it prints:

```sh
rbis build tests/unit/shell_test.rbis --target linux --run
```

When it's right, save the output as the expected result, then run every unit test:

```sh
rbis build tests/unit/shell_test.rbis --target linux -o /tmp/shell_test && /tmp/shell_test > tests/unit/shell_test.out
sh tests/run_unit.sh path/to/rbis.jar
```

Then boot it for real: `sh build.sh --run`. To make CI type your command too, add a line to `tests/qemu_test.py`:

```text
run("ticks", "ticks since boot", "ticks counts")
```

## Add a driver

A driver is a file in `kernel/` with an init function, imported from `kernel/os.rbis` and started from `kmain`.
If it uses an IRQ:

1. Unmask its line in its init: `pic_unmask(irq)`.
2. Add a case to `on_interrupt` in `kernel/interrupts.rbis` for vector `IRQ_BASE + irq`, and call your handler.
3. Keep the handler short: read the hardware, store what you need, and let the shell or a later task do the rest.
   It runs with interrupts off.
4. Leave `pic_eoi(irq)` after it, as the other cases do.

Ports are reached with `inb`, `outb`, `inw`, `outw`, `inl` and `outl`. Memory-mapped registers are reached through
pointers: `let regs = (base + hhdm_offset()) as *mut u32`.

## Good habits

- **Read, then write your own.** The OSDev wiki, hardware datasheets, and the Linux and BSD sources explain how
  hardware behaves. The RBI Kernel is BSD 2-Clause: code from FreeBSD or another BSD- or MIT-licensed project may
  be ported if its copyright notice comes with it (say where it came from at the top of the file); GPL code,
  Linux's included, is never copied in.
- **Wait with a limit.** A loop that waits for hardware should give up after a while, like `serial_putc` does, so a
  missing device can't hang the kernel.
- **Say what happened.** Print an `[ ok ]` or `[warn]` line in `kmain` for each part that starts.
- **Test both ways.** Logic that doesn't need hardware goes in a unit test. Anything else goes in `qemu_test.py`.
