# Tests

Host-side tests for `main.py` / `lcd1604.py`. None of these run on the
Pico itself (except `../test-main.py`, the original on-device I2C scan
check) — they simulate the hardware on a PC.

## Layout

```
tests/
  test_menu.py          Menu, WiFi and editor behaviour (CPython simulation)
  test_tetris.py        Tetris gameplay (CPython simulation)
  test_integration.py   Text-editor regression tests (CPython simulation)
  repro_ghost.py        Focused regression for the "ghost letters" bug
  vm/
    check_vm.py         Runs the scenarios under a real MicroPython VM
    vm_run.py           Scenario runner (executes under MicroPython)
    machine.py          Shim: simulated machine.Pin / machine.I2C + LCD
    micropython         Prebuilt MicroPython Unix-port binary (x86_64 Linux)
```

All tests run the project's actual `main.py` and `lcd1604.py`. The
simulations decode the HD44780 4-bit protocol from GPIO pin transitions
(RS/EN/D4–D7) into a virtual 16×4 screen, and feed keystrokes through a
fake CardKB on I2C. They verify final screen contents.

> **Warning:** `tests/vm/machine.py` is a host-only shim. Never copy it
> to the Pico or to the project root — it would shadow the real
> `machine` module.

## Run the CPython simulations

No dependencies beyond Python 3:

```bash
python3 tests/test_menu.py
python3 tests/test_tetris.py
python3 tests/test_integration.py
python3 tests/repro_ghost.py
```

## Run under the real MicroPython VM

`tests/vm/check_vm.py` drives `vm_run.py` with the MicroPython Unix-port
binary (found via `$MICROPYTHON_BIN`, then `tests/vm/micropython`, then
`micropython` on PATH) and asserts the virtual screen after each scenario:

```bash
python3 tests/vm/check_vm.py
```

The shipped `tests/vm/micropython` is an x86_64 Linux build. On another
platform, build your own and point the checker at it:

```bash
git clone --depth 1 https://github.com/micropython/micropython.git
make -C micropython/ports/unix submodules
make -C micropython/ports/unix -j4
MICROPYTHON_BIN=$PWD/micropython/ports/unix/build-standard/micropython \
    python3 tests/vm/check_vm.py
```

## What the simulations can't catch

Electrical behaviour on real hardware — EN pulse timing, I2C signal
integrity at 1 MHz, LCD module variations. Those still need the Pico.
