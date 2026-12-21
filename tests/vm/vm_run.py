# Runs under real MicroPython (unix port VM).
# Usage: micropython vm_run.py <scenario_id>
import sys
import time as _real_time

# No real delays needed in simulation. MicroPython's builtin time
# module is immutable, so install a fake module in sys.modules;
# `from time import sleep_ms` in main.py/lcd1604.py then picks it up.
class _FakeTime:
    pass


_fake_time = _FakeTime()
_fake_time.sleep_ms = lambda ms: None
_fake_time.sleep_us = lambda us: None
_fake_time.sleep = _real_time.sleep
try:
    _fake_time.ticks_ms = _real_time.ticks_ms
    _fake_time.ticks_us = _real_time.ticks_us
except Exception:
    pass

sys.modules["time"] = _fake_time

# Fake Pico network module for the WiFi screen tests.
class _FakeWLAN:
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


_fake_wlan = _FakeWLAN()


class _FakeNetwork:
    pass


_fake_network = _FakeNetwork()
_fake_network.STA_IF = 0
_fake_network.WLAN = lambda iface: _fake_wlan
sys.modules["network"] = _fake_network

import machine

BS, ENTER, ESC = 8, 13, 27
KEY_UP, KEY_DOWN = 181, 182


def typed(s):
    return [ord(c) for c in s]


# Scenarios 1-7 are editor tests: ENTER opens Text Editor from the menu.
SCENARIOS = {
    "1": [ENTER] + typed("0123456789ABCDEF") + [BS],
    "2": [ENTER] + typed("HELLO") + [BS, BS],
    "3": [ENTER] + typed("0123456789ABCDEFabcdefghijklmnop") + [BS] * 3,
    "4": [ENTER] + typed("0123456789ABCDEFGHIJ") + [BS] * 5,
    "5": [ENTER] + typed("A" * 16) + [ENTER] + typed("B" * 16) + [ENTER]
    + typed("C" * 16) + [ENTER] + typed("D" * 16) + [ENTER]
    + typed("EEEE") + [BS] * 5,
    "6": [ENTER] + typed("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcd") + [BS] * 40,
    "7": [ENTER] + typed("0123456789ABCDEF") + [ENTER] + typed("xyz") + [BS] * 4,
    # Menu scenarios
    "8": [],
    "9": [KEY_DOWN],
    "10": [KEY_DOWN, ENTER],
    "11": [KEY_DOWN, ENTER, BS],
    "12": [KEY_UP],
    "13": [ENTER] + typed("HELLO") + [ESC, ENTER],
    "14": typed("3") + [BS],
    # Tetris scenarios (Down x2, Enter opens Tetris from the menu)
    "15": [KEY_DOWN, KEY_DOWN, ENTER],
    "16": [KEY_DOWN, KEY_DOWN, ENTER, KEY_UP],
    "17": [KEY_DOWN, KEY_DOWN, ENTER] + [KEY_DOWN] * 3,
    "18": [KEY_DOWN, KEY_DOWN, ENTER, ENTER],
    "19": [KEY_DOWN, KEY_DOWN, ENTER, ESC],
    "20": [KEY_DOWN, KEY_DOWN, ENTER] + [0] * 375,
    "21": [KEY_DOWN, KEY_DOWN, ENTER] + [0] * 9000 + [ENTER],
    # WiFi scenarios (via Settings: Down, Enter, Enter)
    "22": [KEY_DOWN, ENTER, ENTER],
    "23": [KEY_DOWN, ENTER, ENTER, ENTER],
    "24": [KEY_DOWN, ENTER, ENTER] + typed("Home") + [KEY_DOWN]
    + typed("password123") + [ENTER],
}

sid = sys.argv[1] if len(sys.argv) > 1 else "1"
machine.KEYS = SCENARIOS[sid]

try:
    import main  # runs the editor loop until keys are exhausted
except KeyboardInterrupt:
    pass

for r in range(4):
    print("ROW|" + "".join(machine.SCREEN[r]) + "|")
print("VM_DONE")
