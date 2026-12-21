# machine module shim for running the Pico project under the
# MicroPython Unix port VM. Pure-Python, MicroPython-compatible.
# Simulates: GPIO pins wired to an HD44780 LCD (pin-level decode)
# and a CardKB I2C keyboard fed from KEYS queue.
#
# WARNING: host-test only. Never copy this file to the Pico or to
# the project root - it would shadow the real machine module.

PINS = {}

ADDR2RC = {}
for _r, _base in enumerate((0x00, 0x40, 0x10, 0x50)):
    for _c in range(16):
        ADDR2RC[_base + _c] = (_r, _c)

SCREEN = [[" "] * 16 for _ in range(4)]
_state = {"addr": 0, "hi": None, "rs": 0, "fourbit": False}
KEYS = []


def _execute(byte, rs):
    if rs:
        rc = ADDR2RC.get(_state["addr"])
        if rc:
            SCREEN[rc[0]][rc[1]] = chr(byte)
        _state["addr"] = (_state["addr"] + 1) & 0x7F
    else:
        if byte == 0x01:
            for r in range(4):
                for c in range(16):
                    SCREEN[r][c] = " "
            _state["addr"] = 0
        elif byte & 0x80:
            _state["addr"] = byte & 0x7F


def _on_en_falling():
    nibble = 0
    for i, p in enumerate((18, 19, 20, 21)):  # d4..d7 = bits 0..3
        nibble |= PINS[p]._v << i
    rs = PINS[16]._v
    if not _state["fourbit"]:
        if nibble == 0x02:
            _state["fourbit"] = True
        return
    if _state["hi"] is None:
        _state["hi"] = nibble
        _state["rs"] = rs
    else:
        _execute((_state["hi"] << 4) | nibble, _state["rs"])
        _state["hi"] = None


class Pin:
    OUT = 1

    def __init__(self, n, mode=None):
        self.n = n
        self._v = 0
        PINS[n] = self

    def value(self, v=None):
        if v is None:
            return self._v
        prev = self._v
        self._v = v
        if self.n == 17 and prev == 1 and v == 0:  # EN falling edge
            _on_en_falling()


class I2C:
    def __init__(self, id, sda=None, scl=None, freq=None):
        pass

    def scan(self):
        return [0x5F]

    def readfrom(self, addr, n):
        if KEYS:
            return bytes([KEYS.pop(0), 0])
        raise KeyboardInterrupt  # keys exhausted: stop main loop
