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

# Fake Pico network module for the WiFi screen tests.
class FakeWLAN:
    def __init__(self):
        self._connected = False
    def active(self, on):
        pass
    def isconnected(self):
        return self._connected
    def connect(self, ssid, pw=None):
        self._connected = True
    def disconnect(self):
        self._connected = False
    def ifconfig(self):
        return ("192.168.1.42", "255.255.255.0", "192.168.1.1", "192.168.1.1")

fake_wlan = FakeWLAN()
network_fake = types.ModuleType("network")
network_fake.STA_IF = 0
network_fake.WLAN = lambda iface: fake_wlan
sys.modules["network"] = network_fake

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
    fake_wlan._connected = False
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
def typed(s): return [ord(c) for c in s]

MENU_TOP = [L("MENU  ^v+Enter"), L("> Text Editor"), L("  Settings"), L("  Tetris")]
MENU_MID = [L("MENU  ^v+Enter"), L("  Text Editor"), L("> Settings"), L("  Tetris")]
MENU_BOT = [L("MENU  ^v+Enter"), L("  Text Editor"), L("  Settings"), L("> Tetris")]
SETTINGS_HOME = [L("SETTINGS"), L("> WiFi"), L("Disconnected"), L("Enter: open")]
WIFI_OFF = [L("WIFI  ^v=field"), L("Disconnected"), L(">SSID:"), L(" PW:")]
WIFI_NO_SSID = [L("WIFI  ^v=field"), L("No SSID set"), L(">SSID:"), L(" PW:")]
TETRIS_START = [L("................"), L(".*.............."),
                L("**.............."), L("*...............")]
BLANK = [L("")] * 4

cases = [
    ("startup opens menu, Text Editor selected", [], MENU_TOP),
    ("Down arrow moves down to Settings", [KEY_DOWN], MENU_MID),
    ("Up arrow wraps from top to Tetris", [KEY_UP], MENU_BOT),
    ("Down x3 wraps back to Text Editor", [KEY_DOWN] * 3, MENU_TOP),
    ("Left/Right arrows do nothing in menu", [KEY_LEFT, KEY_RIGHT], MENU_TOP),
    ("Enter opens Settings", [KEY_DOWN, ENTER], SETTINGS_HOME),
    ("Backspace from Settings returns to menu (selection kept)",
     [KEY_DOWN, ENTER, BS], MENU_MID),
    ("Enter opens Tetris (game starts)", [KEY_DOWN, KEY_DOWN, ENTER], TETRIS_START),
    ("Esc from Tetris returns to menu", [KEY_DOWN, KEY_DOWN, ENTER, ESC], MENU_BOT),
    ("Enter in Settings opens WiFi screen",
     [KEY_DOWN, ENTER, ENTER], WIFI_OFF),
    ("Enter on WiFi with no SSID set shows message",
     [KEY_DOWN, ENTER, ENTER, ENTER], WIFI_NO_SSID),
    ("Esc from WiFi returns to Settings",
     [KEY_DOWN, ENTER, ENTER, ESC], SETTINGS_HOME),
    ("Typing edits the SSID field",
     [KEY_DOWN, ENTER, ENTER] + typed("MyNet"),
     [L("WIFI  ^v=field"), L("Disconnected"), L(">SSID:MyNet"), L(" PW:")]),
    ("Down selects password field and typing is masked",
     [KEY_DOWN, ENTER, ENTER] + typed("MyNet") + [KEY_DOWN] + typed("secret"),
     [L("WIFI  ^v=field"), L("Disconnected"), L(" SSID:MyNet"), L(">PW:******")]),
    ("Backspace deletes last SSID character",
     [KEY_DOWN, ENTER, ENTER] + typed("MyNet") + [BS],
     [L("WIFI  ^v=field"), L("Disconnected"), L(">SSID:MyNe"), L(" PW:")]),
    ("Typed credentials connect on Enter",
     [KEY_DOWN, ENTER, ENTER] + typed("Home") + [KEY_DOWN]
     + typed("password123") + [ENTER],
     [L("WIFI  ^v=field"), L("192.168.1.42"), L(" SSID:Home"), L(">PW:***********")]),
    ("digit 2 opens Settings directly", typed("2"), SETTINGS_HOME),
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

# White-box WiFi connect case.
# Credentials are set directly because the defaults in wifi.py are empty.
run([])
import wifi as W
import app as A
W.WIFI_SSID = "TestNet"
W.WIFI_PASSWORD = "secret"
A.enter_state(A.APP_WIFI)
rows = current_screen()
ok = rows == [L("WIFI  ^v=field"), L("Disconnected"), L(">SSID:TestNet"), L(" PW:******")]
fails += 0 if ok else 1
print(f"{'PASS' if ok else 'FAIL'}: WiFi screen shows editable SSID and masked password")
if not ok:
    print(f"  got: {rows}")

W.toggle_wifi()
rows = current_screen()
ok = (fake_wlan._connected
      and rows == [L("WIFI  ^v=field"), L("192.168.1.42"), L(">SSID:TestNet"), L(" PW:******")])
fails += 0 if ok else 1
print(f"{'PASS' if ok else 'FAIL'}: WiFi connects and shows IP address")
if not ok:
    print(f"  connected={fake_wlan._connected} rows={rows}")

A.enter_state(A.APP_SETTINGS)
rows = current_screen()
ok = rows == [L("SETTINGS"), L("> WiFi"), L("Connected"), L("Enter: open")]
fails += 0 if ok else 1
print(f"{'PASS' if ok else 'FAIL'}: Settings shows connected WiFi status")
if not ok:
    print(f"  got: {rows}")

A.enter_state(A.APP_WIFI)
W.toggle_wifi()
rows = current_screen()
ok = (not fake_wlan._connected
      and rows == [L("WIFI  ^v=field"), L("Disconnected"), L(">SSID:TestNet"), L(" PW:******")])
fails += 0 if ok else 1
print(f"{'PASS' if ok else 'FAIL'}: WiFi disconnects on second toggle")
if not ok:
    print(f"  connected={fake_wlan._connected} rows={rows}")

print("\nALL PASS" if fails == 0 else f"\n{fails} FAILURE(S)")
sys.exit(1 if fails else 0)
