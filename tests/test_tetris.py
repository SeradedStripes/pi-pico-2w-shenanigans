import os, sys, types, time

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE_DIR = os.path.join(PROJECT, "code")
sys.path.insert(0, CODE_DIR)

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

MAIN_SRC = open(os.path.join(CODE_DIR, "main.py")).read()
G = {}

# Fresh module imports give each run fresh hardware and state.
APP_MODULES = ("hardware", "screen", "editor", "wifi", "tetris", "app", "lcd1604")

def current_screen():
    return ["".join(r) for r in screen]

def run(keys):
    for r in range(4):
        screen[r] = [" "] * 16
    dec.update(addr=0, hi=None, fourbit=False)
    pins.clear()
    I2C.queue = list(keys)
    G.clear()
    for name in APP_MODULES:
        sys.modules.pop(name, None)
    try:
        exec(compile(MAIN_SRC, "main.py", "exec"), G)
    except KeyboardInterrupt:
        pass
    return current_screen()

L = lambda s: s.ljust(16)
BS, ENTER, ESC = 8, 13, 27
KEY_LEFT, KEY_UP, KEY_DOWN, KEY_RIGHT = 180, 181, 182, 183
OPEN = [KEY_DOWN, KEY_DOWN, ENTER]  # menu -> Tetris

START = ["................", ".*..............",
         "**..............", "*..............."]
ROTATED = ["................", "................",
           "**..............", ".**............."]
LEFT_WALL = START
RIGHT_WALL = [".*..............", "**..............",
              "*...............", "................"]
SOFT3 = ["................", "....*...........",
         "...**...........", "...*............"]
AFTER_25 = ["................", "..*.............",
            ".**.............", ".*.............."]
PAUSED = [L("PAUSED"), L("Score 00000"), L("Lines 00000"), L("Enter: resume")]
PAUSED_SCORE3 = [L("PAUSED"), L("Score 00003"), L("Lines 00000"), L("Enter: resume")]
MENU_BOT = [L("MENU  ^v+Enter"), L("  Text Editor"), L("  Settings"), L("> Tetris")]
AFTER_375 = ["................", "**.............#",
             "**............##", "..............#."]
GAME_OVER = [L("GAME OVER"), L("Score 00100"), L("Lines 00001"), L("Enter: retry")]
RETRY = ["................", ".*..............",
         "**..............", ".*.............."]

cases = [
    ("game starts: vertical well, first piece (Z) spawned", OPEN, START),
    ("Up rotates piece", OPEN + [KEY_UP], ROTATED),
    ("Left at spawn stays at left wall", OPEN + [KEY_LEFT] * 10, LEFT_WALL),
    ("Right x10 stops at right wall", OPEN + [KEY_RIGHT] * 10, RIGHT_WALL),
    ("Down soft-drops 3 rows, +1 pt each",
     OPEN + [KEY_DOWN] * 3, SOFT3),
    ("gravity: no drop after 24 idle polls", OPEN + [0] * 24, START),
    ("gravity: drops 1 row on 25th idle poll", OPEN + [0] * 25, AFTER_25),
    ("Enter pauses, score shown", OPEN + [ENTER], PAUSED),
    ("score shown on pause after soft drop",
     OPEN + [KEY_DOWN] * 3 + [ENTER], PAUSED_SCORE3),
    ("Enter again resumes", OPEN + [ENTER, ENTER], START),
    ("Esc abandons to menu", OPEN + [ESC], MENU_BOT),
    ("idle 375 polls: piece locks, next piece (O) spawns",
     OPEN + [0] * 375, AFTER_375),
    ("idle 9000 polls: stack reaches top, game over", OPEN + [0] * 9000, GAME_OVER),
    ("Enter on game over retries (sequence continues, T spawns)",
     OPEN + [0] * 9000 + [ENTER], RETRY),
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

# White-box line-clear case.
# Set up the bottom row with only cols 2-3 empty.
# Drop an O piece into the gap and lock it.
run(OPEN)
import tetris as T
T.tetris_board[15] = [1, 1, 0, 0]
T.tetris_piece = [(0, 0), (1, 0), (0, 1), (1, 1)]
T.tetris_piece_x = 2
T.tetris_piece_y = 14
T.tetris_lock_piece()
T.handle_key(13, lambda: None)
rows = current_screen()
ok = (T.tetris_lines == 1 and T.tetris_score == 100
      and rows[1] == L("Score 00100") and rows[2] == L("Lines 00001")
      and T.tetris_board[15] == [0, 0, 1, 1]
      and T.tetris_board[14] == [0] * 4)
fails += 0 if ok else 1
print(f"{'PASS' if ok else 'FAIL'}: line clear scores 100, lines=1, row cleared")
if not ok:
    print(f"  lines={T.tetris_lines} score={T.tetris_score} rows={rows}")

# White-box rotation cases.
# A T piece resting on the floor needs an upward kick to rotate.
run(OPEN)
import tetris as T
T.tetris_board = [[0] * 4 for _ in range(16)]
T.tetris_piece = [(1, 0), (0, 1), (1, 1), (2, 1)]
T.tetris_piece_x = 0
T.tetris_piece_y = 14
ok = T.tetris_try_rotate() and T.tetris_piece_y == 13
fails += 0 if ok else 1
print(f"{'PASS' if ok else 'FAIL'}: T rotates at the floor (upward kick)")
if not ok:
    print(f"  piece={T.tetris_piece} y={T.tetris_piece_y}")

# A vertical I against the right wall needs a -3 kick to rotate.
T.tetris_piece = [(0, 0), (0, 1), (0, 2), (0, 3)]
T.tetris_piece_x = 3
T.tetris_piece_y = 0
ok = (T.tetris_try_rotate() and T.tetris_piece_x == 0
      and T.tetris_piece == [(0, 0), (1, 0), (2, 0), (3, 0)])
fails += 0 if ok else 1
print(f"{'PASS' if ok else 'FAIL'}: vertical I rotates at the right wall")
if not ok:
    print(f"  piece={T.tetris_piece} x={T.tetris_piece_x}")

print("\nALL PASS" if fails == 0 else f"\n{fails} FAILURE(S)")
sys.exit(1 if fails else 0)
