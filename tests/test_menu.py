import os, sys, types, time

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT)

ADDR2RC = {}
for r, base in enumerate((0x00, 0x40, 0x10, 0x50)):
    for c in range(16):
        ADDR2RC[base + c] = (r, c)

screen = [[" "] * 16 for _ in range(4)]
dec = {"addr": 0, "hi": None, "rs": 0, "fourbit": False}
pins = {}

def execute(byte, rs):
    if rs:
        rc = ADDR2RC.get(dec["addr"])
        if rc:
            screen[rc[0]][rc[1]] = chr(byte)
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
    for i, p in enumerate((18, 19, 20, 21)):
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
        raise KeyboardInterrupt

machine = types.ModuleType("machine"); machine.Pin = Pin; machine.I2C = I2C
sys.modules["machine"] = machine
time.sleep_ms = lambda ms: None
time.sleep_us = lambda us: None

MAIN_SRC = open(f"{PROJECT}/main.py").read()

def run(keys):
    for r in range(4):
        screen[r] = [" "] * 16
    dec.update(addr=0, hi=None, fourbit=False)
    pins.clear()
    I2C.queue = list(keys)
    try:
        exec(compile(MAIN_SRC, "main.py", "exec"), {})
    except KeyboardInterrupt:
        pass
    return ["".join(r) for r in screen]

L = lambda s: s.ljust(16)
BS, ENTER, ESC = 8, 13, 27
KEY_LEFT, KEY_UP, KEY_DOWN, KEY_RIGHT = 180, 181, 182, 183
def typed(s): return [ord(c) for c in s]

MENU_TOP = [L("MENU  ^v+Enter"), L("> Text Editor"), L("  Settings"), L("  Tetris")]
MENU_MID = [L("MENU  ^v+Enter"), L("  Text Editor"), L("> Settings"), L("  Tetris")]
MENU_BOT = [L("MENU  ^v+Enter"), L("  Text Editor"), L("  Settings"), L("> Tetris")]
SETTINGS = [L("SETTINGS"), L("Not implemented"), L(""), L("Backspace: back")]
TETRIS_START = [L("................"), L(".*.............."),
                L("**.............."), L("*...............")]
BLANK = [L("")] * 4

cases = [
    ("startup opens menu, Text Editor selected", [], MENU_TOP),
    ("Down arrow moves down to Settings", [KEY_DOWN], MENU_MID),
    ("Up arrow wraps from top to Tetris", [KEY_UP], MENU_BOT),
    ("Down x3 wraps back to Text Editor", [KEY_DOWN] * 3, MENU_TOP),
    ("Left/Right arrows do nothing in menu", [KEY_LEFT, KEY_RIGHT], MENU_TOP),
    ("Enter opens Settings stub", [KEY_DOWN, ENTER], SETTINGS),
    ("Backspace from Settings stub returns to menu (selection kept)",
     [KEY_DOWN, ENTER, BS], MENU_MID),
    ("Enter opens Tetris (game starts)", [KEY_DOWN, KEY_DOWN, ENTER], TETRIS_START),
    ("Esc from Tetris returns to menu", [KEY_DOWN, KEY_DOWN, ENTER, ESC], MENU_BOT),
    ("digit 3 opens Tetris directly", typed("3"), TETRIS_START),
    ("digit 1 opens editor (blank)", typed("1"), BLANK),
    ("editor: type, Esc to menu, reopen - text preserved, no menu remnants",
     [ENTER] + typed("HELLO") + [ESC, ENTER],
     [L("HELLO"), L(""), L(""), L("")]),
    ("editor full line + backspace under menu flow (ghost regression)",
     [ENTER] + typed("0123456789ABCDEF") + [BS] + [ESC, ENTER],
     [L("0123456789ABCDE"), L(""), L(""), L("")]),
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
