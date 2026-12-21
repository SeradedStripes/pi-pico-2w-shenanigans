import os, sys, types

# Fake machine.Pin so lcd1604.py imports/runs on CPython
class Pin:
    OUT = 1
    registry = {}
    def __init__(self, n, mode=None):
        self.n = n
        self._v = 0
        Pin.registry[n] = self
    def value(self, v=None):
        if v is None:
            return self._v
        self._v = v

machine = types.ModuleType("machine"); machine.Pin = Pin
sys.modules["machine"] = machine
# lcd1604 imports sleep_ms/sleep_us from time (CPython time has sleep but not these)
import time
time.sleep_ms = lambda ms: None
time.sleep_us = lambda us: None

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "code"))
from lcd1604 import LCD1604

lcd = LCD1604(rs=16, en=17, d4=18, d5=19, d6=20, d7=21)

# --- Virtual HD44780 DDRAM, patched in at _send level (real move_to/putstr kept) ---
# addr -> (row,col)
ADDR2RC = {}
for r, base in enumerate((0x00, 0x40, 0x10, 0x50)):
    for c in range(16):
        ADDR2RC[base + c] = (r, c)
screen = [[" "] * 16 for _ in range(4)]
state = {"addr": 0}

def fake_send(self, value, is_data):
    if is_data:
        rc = ADDR2RC.get(state["addr"])
        if rc:
            r, c = rc
            screen[r][c] = chr(value)
        state["addr"] = (state["addr"] + 1) & 0x7F
    else:
        if value == 0x01:  # clear
            for r in range(4):
                screen[r] = [" "] * 16
            state["addr"] = 0
        elif value & 0x80:  # SET_DDRAM
            state["addr"] = value & 0x7F

LCD1604._send = fake_send
lcd.clear()

def show(label):
    print(label)
    for r in range(4):
        print(f"  row{r}: |{''.join(screen[r])}|   driver _row={lcd._row} _col={lcd._col}")

# Simulate main.py render_editor diff writes while typing a full 16-char line:
# each keystroke: move_to(row,start) + putstr(segment)
lcd.move_to(0, 0); lcd.putstr("0123456789ABCDEF")
show("after typing 16 chars (driver _col should be 16):")

# Backspace last char, exactly as render_editor does:
# old='0123456789ABCDEF' new='0123456789ABCDE ' -> diff at col15 only
lcd.move_to(0, 15); lcd.putstr(" ")
show("after backspace of 'F' (expect row0 col15 == ' ', no ghost):")
ghost = screen[0][15] != " "
print("GHOST BUG REPRODUCED" if ghost else "NO GHOST - bug fixed")
print(f"row0 = {''.join(screen[0])!r}")

# Second scenario: overwrite a 3-char segment ending at col16 after writing full line2
print()
lcd.clear()
lcd.move_to(0, 0); lcd.putstr("0123456789ABCDEF")
lcd.move_to(1, 0); lcd.putstr("abcdefghijklmnop")  # fills row1, _col=16, _row stale tracking?
show("after filling rows 0-1:")
# Replace last 3 chars of row1: diff segment col13..16
lcd.move_to(1, 13); lcd.putstr("XYZ")
show("after replacing row1 cols13-15 with XYZ (expect 'abcdefghijklmXYZ'):")
ok2 = "".join(screen[1]) == "abcdefghijklmXYZ"
print("SEGMENT OK" if ok2 else "SEGMENT CORRUPTED (ghost/wrong row)")

sys.exit(1 if (ghost or not ok2) else 0)
