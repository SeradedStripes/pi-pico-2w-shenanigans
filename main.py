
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
# KEYBOARD INPUT
# -----------------------------


def read_keyboard():

    global text_buffer

    try:
        data = i2c.readfrom(KEYBOARD_ADDRESS, 2)

    except OSError:
        return

    key = data[0]

    if key == 0:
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


# -----------------------------
# START EDITOR
# -----------------------------

display.clear()

# Display on, cursor on, blinking on
display.command(0x0F)

text_buffer = ""

# Reset display cache after startup message
previous_screen = [" " * LCD_WIDTH for _ in range(LCD_HEIGHT)]

render_editor()


# -----------------------------
# MAIN LOOP
# -----------------------------

while True:

    read_keyboard()

    sleep_ms(20)
