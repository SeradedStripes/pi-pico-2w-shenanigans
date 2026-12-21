
from time import sleep_ms
from machine import Pin, I2C

from lcd1604 import LCD1604

# -----------------------------
# LCD SETUP
# -----------------------------

display = LCD1604(
    rs=16,
    en=17,
    d4=18,
    d5=19,
    d6=20,
    d7=21,
)

LCD_WIDTH = 16
LCD_HEIGHT = 4


# -----------------------------
# KEYBOARD SETUP
# -----------------------------

i2c = I2C(
    0,
    sda=Pin(4),
    scl=Pin(5),
    freq=1000000
)

KEYBOARD_ADDRESS = 0x5F

# CardKB arrow key codes (from the CardKB key map)
KEY_LEFT = 180
KEY_UP = 181
KEY_DOWN = 182
KEY_RIGHT = 183


# Check keyboard connection
devices = i2c.scan()

print("I2C devices found:", devices)


# -----------------------------
# TEXT EDITOR SETTINGS
# -----------------------------

text_buffer = ""

MAX_TEXT_LENGTH = 512

# Cache of the LCD contents
previous_screen = [" " * LCD_WIDTH for _ in range(LCD_HEIGHT)]


# -----------------------------
# MENU / APP STATE
# -----------------------------

APP_MENU = "menu"
APP_EDITOR = "editor"
APP_SETTINGS = "settings"
APP_TETRIS = "tetris"

app_state = APP_MENU

menu_items = ("Text Editor", "Settings", "Tetris")

# App opened by each menu item, in the same order
MENU_APPS = (APP_EDITOR, APP_SETTINGS, APP_TETRIS)

menu_index = 0


# -----------------------------
# DISPLAY TEXT
# -----------------------------

def render_editor():

    global previous_screen

    # Build wrapped text lines
    lines = [""]

    for char in text_buffer:

        if char == "\n":
            lines.append("")

        else:
            if len(lines[-1]) >= LCD_WIDTH:
                lines.append("")

            lines[-1] += char

    # Cursor position
    if len(lines[-1]) >= LCD_WIDTH:
        lines.append("")

    cursor_row = len(lines) - 1
    cursor_col = len(lines[-1])

    # Scroll to keep cursor visible
    first_row = max(
        0,
        cursor_row - (LCD_HEIGHT - 1)
    )

    # Build four display rows
    screen = []

    for row in range(LCD_HEIGHT):

        line_index = first_row + row

        if line_index < len(lines):
            line = lines[line_index][:LCD_WIDTH]
        else:
            line = ""

        while len(line) < LCD_WIDTH:
            line += " "

        screen.append(line)

    # Update only changed characters
    for row in range(LCD_HEIGHT):

        old_line = previous_screen[row]
        new_line = screen[row]

        col = 0

        while col < LCD_WIDTH:

            if old_line[col] != new_line[col]:

                start = col

                while (
                    col < LCD_WIDTH
                    and old_line[col] != new_line[col]
                ):
                    col += 1

                display.move_to(row, start)

                # The segment is already positioned and fits within
                # this row, so write it directly. putstr() applies
                # its own line-wrap tracking on top of move_to();
                # when that tracking is stale it redirects the write
                # to the next row, leaving the old characters in
                # place (ghost letters).
                for char in new_line[start:col]:
                    display.write_char(char)

            else:
                col += 1

    # Save current display state
    previous_screen = screen

    # Position cursor
    visible_cursor_row = cursor_row - first_row

    display.move_to(
        visible_cursor_row,
        min(cursor_col, LCD_WIDTH - 1)
    )



# -----------------------------
# MENU AND STUB SCREENS
# -----------------------------


def show_lines(lines):

    global previous_screen

    display.clear()

    screen = []

    for row in range(LCD_HEIGHT):

        if row < len(lines):
            line = lines[row][:LCD_WIDTH]
        else:
            line = ""

        while len(line) < LCD_WIDTH:
            line += " "

        screen.append(line)

        display.move_to(row, 0)

        for char in line:
            display.write_char(char)

    # Keep the LCD cache in sync with what is now on screen, so the
    # editor's diff rendering stays correct when returning to it.
    previous_screen = screen


def render_menu():

    lines = ["MENU  ^v+Enter"]

    for index, item in enumerate(menu_items):

        if index == menu_index:
            prefix = "> "
        else:
            prefix = "  "

        lines.append(prefix + item)

    show_lines(lines)


def render_stub(title, message):

    show_lines([
        title,
        message,
        "",
        "Backspace: back",
    ])


def enter_state(new_state):

    global app_state

    app_state = new_state

    if new_state == APP_EDITOR:

        # Display on, cursor on, blinking on
        display.command(0x0F)
        render_editor()

    elif new_state == APP_SETTINGS:

        # Display on, cursor off
        display.command(0x0C)
        render_stub("SETTINGS", "Not implemented")

    elif new_state == APP_TETRIS:

        # Display on, cursor off
        display.command(0x0C)
        render_stub("TETRIS", "Coming soon")

    else:

        # Display on, cursor off
        display.command(0x0C)
        render_menu()



# -----------------------------
# KEYBOARD INPUT
# -----------------------------


def handle_editor_key(key):

    global text_buffer

    # Esc returns to the menu; the text is kept for next time
    if key == 27:
        enter_state(APP_MENU)
        return

    if key == 13:
        if len(text_buffer) < MAX_TEXT_LENGTH:
            text_buffer += "\n"

    elif key == 8:
        if len(text_buffer) > 0:
            text_buffer = text_buffer[:-1]

    elif 32 <= key <= 126:
        if len(text_buffer) < MAX_TEXT_LENGTH:
            text_buffer += chr(key)

    else:
        return

    render_editor()


def handle_menu_key(key):

    global menu_index

    # Up/Down arrows move the selection
    if key == KEY_DOWN:
        menu_index = (menu_index + 1) % len(menu_items)

    elif key == KEY_UP:
        menu_index = (menu_index - 1) % len(menu_items)

    elif key in (ord("1"), ord("2"), ord("3")):
        menu_index = key - ord("1")
        enter_state(MENU_APPS[menu_index])
        return

    elif key == 13:
        enter_state(MENU_APPS[menu_index])
        return

    else:
        return

    render_menu()


def handle_stub_key(key):

    # Placeholder screens: Backspace or Esc returns to the menu
    if key in (8, 27):
        enter_state(APP_MENU)


def read_keyboard():

    try:
        data = i2c.readfrom(KEYBOARD_ADDRESS, 2)

    except OSError:
        return

    key = data[0]

    if key == 0:
        return

    if app_state == APP_MENU:
        handle_menu_key(key)

    elif app_state == APP_EDITOR:
        handle_editor_key(key)

    else:
        handle_stub_key(key)


# -----------------------------
# STARTUP
# -----------------------------

text_buffer = ""

previous_screen = [" " * LCD_WIDTH for _ in range(LCD_HEIGHT)]

# Open on the menu
enter_state(APP_MENU)


# -----------------------------
# MAIN LOOP
# -----------------------------

while True:

    read_keyboard()

    sleep_ms(20)
