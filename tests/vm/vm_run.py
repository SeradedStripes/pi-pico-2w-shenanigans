# Runs under real MicroPython (unix port VM).
# Usage: micropython vm_run.py <scenario_id>
import sys
import time

# No real delays needed in simulation.
try:
    time.sleep_ms = lambda ms: None
except Exception:
    pass
try:
    time.sleep_us = lambda us: None
except Exception:
    pass

import machine

BS, ENTER, ESC = 8, 13, 27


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
    "9": typed("s"),
    "10": typed("s") + [ENTER],
    "11": typed("s") + [ENTER, BS],
    "12": typed("w"),
    "13": [ENTER] + typed("HELLO") + [ESC, ENTER],
    "14": typed("3") + [BS],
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
