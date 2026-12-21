import os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
CODE_DIR = os.path.join(PROJECT, "code")


def find_micropython():
    # 1. $MICROPYTHON_BIN
    if os.environ.get("MICROPYTHON_BIN"):
        return os.environ["MICROPYTHON_BIN"]
    # 2. prebuilt binary shipped in this directory (x86_64 Linux)
    local = os.path.join(HERE, "micropython")
    if os.path.isfile(local):
        return local
    # 3. on PATH
    return shutil.which("micropython")


MP = find_micropython()
if MP is None:
    print("MicroPython binary not found. Build the Unix port (see tests/README.md)")
    print("or set MICROPYTHON_BIN to its path.")
    sys.exit(2)

# tests/vm provides the machine shim.
# code/ provides main.py and the app modules.
env = dict(os.environ, MICROPYPATH=HERE + os.pathsep + CODE_DIR)

L = lambda s: s.ljust(16)
MENU_TOP = [L("MENU  ^v+Enter"), L("> Text Editor"), L("  Settings"), L("  Tetris")]
MENU_MID = [L("MENU  ^v+Enter"), L("  Text Editor"), L("> Settings"), L("  Tetris")]
MENU_BOT = [L("MENU  ^v+Enter"), L("  Text Editor"), L("  Settings"), L("> Tetris")]
SETTINGS_HOME = [L("SETTINGS"), L("> WiFi"), L("Disconnected"), L("Enter: open")]

expected = {
    "1": ["0123456789ABCDE ", " " * 16, " " * 16, " " * 16],
    "2": ["HEL" + " " * 13, " " * 16, " " * 16, " " * 16],
    "3": ["0123456789ABCDEF", "abcdefghijklm   ", " " * 16, " " * 16],
    "4": ["0123456789ABCDE ", " " * 16, " " * 16, " " * 16],
    "5": ["B" * 16, "C" * 16, "D" * 16, " " * 16],
    "6": [" " * 16] * 4,
    "7": ["0123456789ABCDEF", " " * 16, " " * 16, " " * 16],
    "8": MENU_TOP,
    "9": MENU_MID,
    "10": SETTINGS_HOME,
    "11": MENU_MID,
    "12": MENU_BOT,
    "13": [L("HELLO"), L(""), L(""), L("")],
    "14": ["................", ".*..............",
           "**..............", "*..............."],
    "15": ["................", ".*..............",
           "**..............", "*..............."],
    "16": ["................", "................",
           "**..............", ".**............."],
    "17": ["................", "....*...........",
           "...**...........", "...*............"],
    "18": [L("PAUSED"), L("Score 00000"), L("Lines 00000"), L("Enter: resume")],
    "19": MENU_BOT,
    "20": ["................", "**.............#",
           "**............##", "..............#."],
    "21": ["................", ".*..............",
           "**..............", ".*.............."],
    "22": [L("WIFI  ^v=field"), L("Disconnected"), L(">SSID:"), L(" PW:")],
    "23": [L("WIFI  ^v=field"), L("No SSID set"), L(">SSID:"), L(" PW:")],
    "24": [L("WIFI  ^v=field"), L("192.168.1.42"), L(" SSID:Home"), L(">PW:***********")],
}
names = {
    "1": "full line + backspace (ghost F)",
    "2": "short text + backspace x2",
    "3": "two full lines + backspace x3",
    "4": "wrapped text + backspace across wrap",
    "5": "scroll 5 lines, erase last line + newline",
    "6": "type 40 chars, delete all",
    "7": "enter + backspaces over newline",
    "8": "startup opens menu",
    "9": "Down arrow moves selection down",
    "10": "Enter opens Settings",
    "11": "Backspace from Settings returns to menu",
    "12": "Up arrow wraps selection to Tetris",
    "13": "editor text preserved across Esc/menu/reopen",
    "14": "digit 3 opens Tetris (Backspace ignored in game)",
    "15": "Tetris starts (Z piece, vertical well)",
    "16": "Tetris: Up rotates",
    "17": "Tetris: Down soft-drops x3, score 3",
    "18": "Tetris: Enter pauses",
    "19": "Tetris: Esc returns to menu",
    "20": "Tetris: idle 375 polls locks first piece",
    "21": "Tetris: idle to game over, Enter retries",
    "22": "WiFi screen shows disconnected state",
    "23": "WiFi Enter with no SSID set shows message",
    "24": "WiFi typed credentials connect on Enter",
}

fails = 0
for sid, exp in expected.items():
    out = subprocess.run([MP, os.path.join(HERE, "vm_run.py"), sid],
                         capture_output=True, text=True, env=env, timeout=60)
    rows = [l[4:-1] for l in out.stdout.splitlines() if l.startswith("ROW|")]
    ok = rows == exp and "VM_DONE" in out.stdout
    fails += 0 if ok else 1
    print(f"{'PASS' if ok else 'FAIL'}: scenario {sid} - {names[sid]}")
    if not ok:
        print(f"  expected: {exp}")
        print(f"  got:      {rows}")
        print(f"  stderr:   {out.stderr[:500]}")

print("\nALL PASS (real MicroPython VM)" if not fails else f"\n{fails} FAILURE(S)")
sys.exit(1 if fails else 0)
