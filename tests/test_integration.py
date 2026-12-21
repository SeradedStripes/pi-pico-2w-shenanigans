import os, sys, types, time

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE_DIR = os.path.join(PROJECT, "code")
sys.path.insert(0, CODE_DIR)

# ---------- virtual HD44780 decoded from pin transitions ----------
ADDR2RC = {}
for r, base in enumerate((0x00, 0x40, 0x10, 0x50)):
    for c in range(16):
        ADDR2RC[base + c] = (r, c)

screen = [[" "] * 16 for _ in range(4)]
dec = {"addr": 0, "hi": None, "rs": 0, "fourbit": False, "en": 0}
pins = {}

def execute(byte, rs):
    if rs:
        rc = ADDR2RC.get(dec["addr"])
        if rc:
            r, c = rc
            screen[r][c] = chr(byte)
        dec["addr"] = (dec["addr"] + 1) & 0x7F
    else:
        if byte == 0x01:
            for r in range(4):
                screen[r] = [" "] * 16
            dec["addr"] = 0
        elif byte & 0x80:
            dec["addr"] = byte & 0x7F

def on_en_falling():
    nibble = 0
    for i, p in enumerate((18, 19, 20, 21)):  # d4..d7 = bits 0..3
        nibble |= pins[p]._v << i
    rs = pins[16]._v
    if not dec["fourbit"]:
        if nibble == 0x02:
            dec["fourbit"] = True
        return
    if dec["hi"] is None:
        dec["hi"] = nibble; dec["rs"] = rs
    else:
        execute((dec["hi"] << 4) | nibble, dec["rs"])
        dec["hi"] = None

class Pin:
    OUT = 1
    def __init__(self, n, mode=None):
        self.n = n; self._v = 0
        pins[n] = self
    def value(self, v=None):
        if v is None:
            return self._v
        prev = self._v; self._v = v
        if self.n == 17 and prev == 1 and v == 0:
            on_en_falling()

class I2C:
    queue = []
    def __init__(self, *a, **kw): pass
    def scan(self): return [0x5F]
    def readfrom(self, addr, n):
        if I2C.queue:
            return bytes([I2C.queue.pop(0), 0])
        raise KeyboardInterrupt  # stop main loop

machine = types.ModuleType("machine"); machine.Pin = Pin; machine.I2C = I2C
sys.modules["machine"] = machine
time.sleep_ms = lambda ms: None
time.sleep_us = lambda us: None

MAIN_SRC = open(os.path.join(CODE_DIR, "main.py")).read()

# Fresh module imports give each run fresh hardware and state.
APP_MODULES = ("hardware", "screen", "editor", "wifi", "tetris", "app", "lcd1604")

def run(keys):
    for r in range(4):
        screen[r] = [" "] * 16
    dec.update(addr=0, hi=None, fourbit=False, en=0)
    pins.clear()
    for name in APP_MODULES:
        sys.modules.pop(name, None)
    I2C.queue = [13] + list(keys)  # Enter: open Text Editor from startup menu
    try:
        exec(compile(MAIN_SRC, "main.py", "exec"), {})
    except KeyboardInterrupt:
        pass
    return ["".join(r) for r in screen]

BS, ENTER = 8, 13
def typed(s): return [ord(c) for c in s]

cases = [
    ("full line + backspace (ghost F)",
     typed("0123456789ABCDEF") + [BS],
     ["0123456789ABCDE ", " " * 16, " " * 16, " " * 16]),
    ("short text + backspace x2",
     typed("HELLO") + [BS, BS],
     ["HEL" + " " * 13, " " * 16, " " * 16, " " * 16]),
    ("two full lines + backspace x3",
     typed("0123456789ABCDEFabcdefghijklmnop") + [BS] * 3,
     ["0123456789ABCDEF", "abcdefghijklm   ", " " * 16, " " * 16]),
    ("wrapped text + backspace across wrap",
     typed("0123456789ABCDEFGHIJ") + [BS] * 5,
     ["0123456789ABCDE ", " " * 16, " " * 16, " " * 16]),
    ("scroll 5 lines then erase last line + newline",
     typed("A" * 16) + [ENTER] + typed("B" * 16) + [ENTER] +
     typed("C" * 16) + [ENTER] + typed("D" * 16) + [ENTER] +
     typed("EEEE") + [BS] * 5,
     ["B" * 16, "C" * 16, "D" * 16, " " * 16]),
    ("type 40 chars then delete all",
     typed("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcd") + [BS] * 40,
     [" " * 16] * 4),
    ("enter mid-scroll + backspaces over newline",
     typed("0123456789ABCDEF") + [ENTER] + typed("xyz") + [BS] * 4,
     ["0123456789ABCDEF", " " * 16, " " * 16, " " * 16]),
]

fails = 0
for name, keys, expected in cases:
    got = run(keys)
    ok = got == expected
    fails += 0 if ok else 1
    print(f"{'PASS' if ok else 'FAIL'}: {name}")
    if not ok:
        print(f"  expected: {expected}")
        print(f"  got:      {got}")

print("\nALL PASS" if fails == 0 else f"\n{fails} FAILURE(S)")
sys.exit(1 if fails else 0)
