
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
APP_WIFI = "wifi"
APP_TETRIS = "tetris"

app_state = APP_MENU

menu_items = ("Text Editor", "Settings", "Tetris")

# App opened by each menu item, in the same order
MENU_APPS = (APP_EDITOR, APP_SETTINGS, APP_TETRIS)

menu_index = 0

settings_items = ("WiFi",)

# App opened by each settings item, in the same order
SETTINGS_APPS = (APP_WIFI,)

settings_index = 0


# -----------------------------
# WIFI SETTINGS
# -----------------------------
# Default WiFi credentials for the Pico 2 W.
# They can be edited on the WiFi screen.

WIFI_SSID = ""
WIFI_PASSWORD = ""

wifi_interface = None
wifi_message = "Disconnected"
wifi_field = 0


# -----------------------------
# TETRIS SETTINGS
# -----------------------------
# The well is 4 cells wide and 16 rows tall.
# It is drawn rotated 90 degrees so the full well fits the 16x4 LCD.
# Board x maps to screen rows in reverse.
# Board y maps to screen columns.
# Score and lines are only shown on the pause and game over screens.

TETRIS_W = 4
TETRIS_H = 16

# Tetromino shapes as (x, y) cells, spawn orientation
TETRIS_SHAPES = (
    ((0, 0), (1, 0), (2, 0), (3, 0)),  # I
    ((0, 0), (1, 0), (0, 1), (1, 1)),  # O
    ((1, 0), (0, 1), (1, 1), (2, 1)),  # T
    ((1, 0), (2, 0), (0, 1), (1, 1)),  # S
    ((0, 0), (1, 0), (1, 1), (2, 1)),  # Z
    ((0, 0), (0, 1), (1, 1), (2, 1)),  # J
    ((2, 0), (0, 1), (1, 1), (2, 1)),  # L
)

TETRIS_SCORES = (0, 100, 300, 500, 800)

tetris_board = []
tetris_piece = None
tetris_piece_x = 0
tetris_piece_y = 0
tetris_current = 0
tetris_next = 0
tetris_bag = []
tetris_score = 0
tetris_lines = 0
tetris_drop_counter = 0
tetris_paused = False
tetris_over = False

# Small deterministic PRNG (16-bit LCG) for shuffling the piece bag.
# A fixed seed keeps the piece sequence reproducible in tests.
tetris_rng = 1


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


def wifi_status():

    wlan = get_wifi()

    if wlan is None:
        return "Unavailable"

    if wlan.isconnected():
        return "Connected"

    return wifi_message


def render_settings():

    lines = ["SETTINGS"]

    for index, item in enumerate(settings_items):

        if index == settings_index:
            prefix = "> "
        else:
            prefix = "  "

        lines.append(prefix + item)

    lines.append(wifi_status())
    lines.append("Enter: open")

    show_lines(lines)


def get_wifi():

    global wifi_interface

    if wifi_interface is not None:
        return wifi_interface

    # Imported lazily so host-side test simulations can run without
    # the Pico network module.
    try:
        import network

    except ImportError:
        return None

    wifi_interface = network.WLAN(network.STA_IF)
    wifi_interface.active(True)

    return wifi_interface


def wifi_field_line(label, value, selected, masked):

    if selected:
        prefix = ">"
    else:
        prefix = " "

    if masked:
        text = "*" * len(value)
    else:
        text = value

    # Long values show their tail so recent typing stays visible.
    budget = LCD_WIDTH - 1 - len(label)

    if len(text) > budget:
        text = "<" + text[-(budget - 1):]

    return prefix + label + text


def render_wifi():

    wlan = get_wifi()

    if wlan is not None and wlan.isconnected():
        status_line = wlan.ifconfig()[0]
    else:
        status_line = wifi_status()

    show_lines([
        "WIFI  ^v=field",
        status_line,
        wifi_field_line("SSID:", WIFI_SSID, wifi_field == 0, False),
        wifi_field_line("PW:", WIFI_PASSWORD, wifi_field == 1, True),
    ])


def toggle_wifi():

    global wifi_message

    wlan = get_wifi()

    if wlan is None:
        wifi_message = "Unavailable"
        render_wifi()
        return

    if wlan.isconnected():
        wlan.disconnect()
        wifi_message = "Disconnected"
        render_wifi()
        return

    if not WIFI_SSID:
        wifi_message = "No SSID set"
        render_wifi()
        return

    wifi_message = "Connecting.."
    render_wifi()

    if WIFI_PASSWORD:
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    else:
        wlan.connect(WIFI_SSID)

    # Wait up to ten seconds for the connection.
    for _ in range(50):

        if wlan.isconnected():
            break

        sleep_ms(200)

    if wlan.isconnected():
        wifi_message = "Connected"
    else:
        wifi_message = "Failed"

    render_wifi()


def tetris_random(limit):

    global tetris_rng

    tetris_rng = (tetris_rng * 25173 + 13849) & 0xFFFF

    return tetris_rng % limit


def tetris_draw_piece():

    global tetris_bag

    # Draw from a shuffled bag of all 7 pieces, refilling when empty
    if not tetris_bag:

        tetris_bag = [0, 1, 2, 3, 4, 5, 6]

        for i in range(6, 0, -1):
            j = tetris_random(i + 1)
            tetris_bag[i], tetris_bag[j] = tetris_bag[j], tetris_bag[i]

    return tetris_bag.pop()


def tetris_level():

    return tetris_lines // 10 + 1


def tetris_drop_interval():

    # Gravity delay in main-loop polls (20ms each), faster per level
    interval = 25 - (tetris_level() - 1) * 2

    if interval < 3:
        interval = 3

    return interval


def pad_number(value, width):

    text = str(value)

    while len(text) < width:
        text = "0" + text

    return text[-width:]


def tetris_collides(cells, x, y):

    for dx, dy in cells:

        cx = x + dx
        cy = y + dy

        if cx < 0 or cx >= TETRIS_W or cy < 0 or cy >= TETRIS_H:
            return True

        if tetris_board[cy][cx]:
            return True

    return False


def tetris_spawn_piece():

    global tetris_piece, tetris_piece_x, tetris_piece_y
    global tetris_current, tetris_next

    cells = TETRIS_SHAPES[tetris_current]

    width = 0

    for dx, dy in cells:
        if dx + 1 > width:
            width = dx + 1

    tetris_piece = list(cells)
    tetris_piece_x = (TETRIS_W - width) // 2
    tetris_piece_y = 0

    tetris_current = tetris_next
    tetris_next = tetris_draw_piece()

    return not tetris_collides(
        tetris_piece, tetris_piece_x, tetris_piece_y
    )


def tetris_rotated(cells):

    rotated = []

    for dx, dy in cells:
        rotated.append((dy, -dx))

    min_x = rotated[0][0]
    min_y = rotated[0][1]

    for px, py in rotated:
        if px < min_x:
            min_x = px
        if py < min_y:
            min_y = py

    result = []

    for px, py in rotated:
        result.append((px - min_x, py - min_y))

    return result


def tetris_try_move(dx, dy):

    global tetris_piece_x, tetris_piece_y

    if tetris_piece is None:
        return False

    if tetris_collides(
        tetris_piece, tetris_piece_x + dx, tetris_piece_y + dy
    ):
        return False

    tetris_piece_x += dx
    tetris_piece_y += dy

    return True


def tetris_try_rotate():

    global tetris_piece, tetris_piece_x, tetris_piece_y

    if tetris_piece is None:
        return False

    rotated = tetris_rotated(tetris_piece)

    # Try the rotation at this position first.
    # Then try nearby positions with sideways and upward kicks.
    kicks = (
        (0, 0),
        (-1, 0),
        (1, 0),
        (0, -1),
        (-1, -1),
        (1, -1),
        (-2, 0),
        (2, 0),
        (0, -2),
        (-3, 0),
        (3, 0),
    )

    for kick_x, kick_y in kicks:

        if not tetris_collides(
            rotated, tetris_piece_x + kick_x, tetris_piece_y + kick_y
        ):
            tetris_piece = rotated
            tetris_piece_x += kick_x
            tetris_piece_y += kick_y
            return True

    return False


def tetris_lock_piece():

    global tetris_piece, tetris_score, tetris_lines, tetris_over

    for dx, dy in tetris_piece:
        tetris_board[tetris_piece_y + dy][tetris_piece_x + dx] = 1

    tetris_piece = None

    full = 0

    y = TETRIS_H - 1

    while y >= 0:

        if all(tetris_board[y]):
            del tetris_board[y]
            tetris_board.insert(0, [0] * TETRIS_W)
            full += 1

        else:
            y -= 1

    tetris_score += TETRIS_SCORES[full] * tetris_level()
    tetris_lines += full

    if not tetris_spawn_piece():
        tetris_over = True


def render_tetris_over():

    show_lines([
        "GAME OVER",
        "Score " + pad_number(tetris_score, 5),
        "Lines " + pad_number(tetris_lines, 5),
        "Enter: retry",
    ])


def render_tetris():

    if tetris_over:
        render_tetris_over()
        return

    lines = []

    # Screen rows are board columns in reverse.
    # Screen columns are board rows.
    for row in range(LCD_HEIGHT):

        x = TETRIS_W - 1 - row

        cells = []

        for y in range(TETRIS_H):

            if tetris_board[y][x]:
                cells.append("#")
            else:
                cells.append(".")

        if tetris_piece is not None:

            for dx, dy in tetris_piece:

                if tetris_piece_x + dx == x:
                    cells[tetris_piece_y + dy] = "*"

        lines.append("".join(cells))

    show_lines(lines)


def start_tetris():

    global tetris_board, tetris_piece, tetris_bag
    global tetris_current, tetris_next
    global tetris_score, tetris_lines, tetris_drop_counter
    global tetris_paused, tetris_over

    tetris_board = [[0] * TETRIS_W for _ in range(TETRIS_H)]
    tetris_bag = []
    tetris_current = tetris_draw_piece()
    tetris_next = tetris_draw_piece()
    tetris_piece = None
    tetris_score = 0
    tetris_lines = 0
    tetris_drop_counter = 0
    tetris_paused = False
    tetris_over = False

    if not tetris_spawn_piece():
        tetris_over = True

    render_tetris()


def tetris_tick():

    global tetris_drop_counter

    if tetris_paused or tetris_over or tetris_piece is None:
        return

    tetris_drop_counter += 1

    if tetris_drop_counter >= tetris_drop_interval():

        tetris_drop_counter = 0

        if tetris_try_move(0, 1):
            render_tetris()

        else:
            tetris_lock_piece()
            render_tetris()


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
        render_settings()

    elif new_state == APP_WIFI:

        # Display on, cursor off
        display.command(0x0C)
        render_wifi()

    elif new_state == APP_TETRIS:

        # Display on, cursor off
        display.command(0x0C)
        start_tetris()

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


def handle_settings_key(key):

    global settings_index

    # Backspace or Esc returns to the menu.
    if key in (8, 27):
        enter_state(APP_MENU)
        return

    # Up/Down arrows move the selection.
    if key == KEY_DOWN:
        settings_index = (settings_index + 1) % len(settings_items)

    elif key == KEY_UP:
        settings_index = (settings_index - 1) % len(settings_items)

    elif key == 13:
        enter_state(SETTINGS_APPS[settings_index])
        return

    else:
        return

    render_settings()


def handle_wifi_key(key):

    global WIFI_SSID, WIFI_PASSWORD, wifi_field

    # Esc returns to settings.
    if key == 27:
        enter_state(APP_SETTINGS)
        return

    # Enter toggles the connection.
    if key == 13:
        toggle_wifi()
        return

    # Up and Down arrows select the SSID or password field.
    if key == KEY_UP or key == KEY_DOWN:
        wifi_field = 1 - wifi_field
        render_wifi()
        return

    # Backspace deletes the last character in the selected field.
    if key == 8:

        if wifi_field == 0:
            WIFI_SSID = WIFI_SSID[:-1]
        else:
            WIFI_PASSWORD = WIFI_PASSWORD[:-1]

        render_wifi()
        return

    # Printable keys append to the selected field.
    if 32 <= key <= 126:

        if wifi_field == 0:

            if len(WIFI_SSID) < 32:
                WIFI_SSID += chr(key)

        elif len(WIFI_PASSWORD) < 63:
            WIFI_PASSWORD += chr(key)

        render_wifi()


def handle_tetris_key(key):

    global tetris_paused, tetris_score

    # Esc abandons the game and returns to the menu
    if key == 27:
        enter_state(APP_MENU)
        return

    if tetris_over:

        if key == 13:
            start_tetris()

        return

    # Enter pauses / resumes
    if key == 13:

        tetris_paused = not tetris_paused

        if tetris_paused:
            show_lines([
                "PAUSED",
                "Score " + pad_number(tetris_score, 5),
                "Lines " + pad_number(tetris_lines, 5),
                "Enter: resume",
            ])
        else:
            render_tetris()

        return

    if tetris_paused:
        return

    if key == KEY_LEFT:

        if tetris_try_move(-1, 0):
            render_tetris()

    elif key == KEY_RIGHT:

        if tetris_try_move(1, 0):
            render_tetris()

    elif key == KEY_DOWN:

        # Soft drop: step down (1 point per cell), lock if blocked
        if tetris_try_move(0, 1):
            tetris_score += 1
            render_tetris()
        else:
            tetris_lock_piece()
            render_tetris()

    elif key == KEY_UP:

        if tetris_try_rotate():
            render_tetris()


def read_keyboard():

    try:
        data = i2c.readfrom(KEYBOARD_ADDRESS, 2)

    except OSError:
        return

    key = data[0]

    # Gravity advances on every poll while Tetris is running,
    # whether or not a key was pressed this poll
    if app_state == APP_TETRIS:
        tetris_tick()

    if key == 0:
        return

    if app_state == APP_MENU:
        handle_menu_key(key)

    elif app_state == APP_EDITOR:
        handle_editor_key(key)

    elif app_state == APP_TETRIS:
        handle_tetris_key(key)

    elif app_state == APP_WIFI:
        handle_wifi_key(key)

    elif app_state == APP_SETTINGS:
        handle_settings_key(key)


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
