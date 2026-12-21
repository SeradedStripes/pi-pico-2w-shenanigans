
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
# TETRIS SETTINGS
# -----------------------------
# The well is 10 cells wide and 12 rows tall, but the LCD only shows
# 4 rows, so the view scrolls to follow the falling piece. The right
# hand columns (11-15) show the score and line count.

TETRIS_W = 10
TETRIS_H = 12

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


def render_stub(title, message):

    show_lines([
        title,
        message,
        "",
        "Backspace: back",
    ])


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

        if cx < 0 or cx >= TETRIS_W or cy >= TETRIS_H:
            return True

        if cy >= 0 and tetris_board[cy][cx]:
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

    global tetris_piece, tetris_piece_x

    if tetris_piece is None:
        return False

    rotated = tetris_rotated(tetris_piece)

    # Try the rotation here, then with small sideways kicks
    for kick in (0, -1, 1, -2, 2):

        if not tetris_collides(
            rotated, tetris_piece_x + kick, tetris_piece_y
        ):
            tetris_piece = rotated
            tetris_piece_x += kick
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


def tetris_window_start():

    height = 0

    if tetris_piece is not None:

        for dx, dy in tetris_piece:
            if dy + 1 > height:
                height = dy + 1

    # Show a row above the piece if it all still fits, otherwise
    # scroll just enough to keep the whole piece on screen
    start = tetris_piece_y - 1

    if start + LCD_HEIGHT - 1 < tetris_piece_y + height - 1:
        start = tetris_piece_y + height - LCD_HEIGHT

    if start < 0:
        start = 0

    max_start = TETRIS_H - LCD_HEIGHT

    if start > max_start:
        start = max_start

    return start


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

    hud = (
        "SCORE",
        pad_number(tetris_score, 5),
        "LINES",
        pad_number(tetris_lines, 5),
    )

    start = tetris_window_start()

    lines = []

    for row in range(LCD_HEIGHT):

        board_row = start + row

        cells = []

        for x in range(TETRIS_W):

            if tetris_board[board_row][x]:
                cells.append("#")
            else:
                cells.append(".")

        if tetris_piece is not None:

            for dx, dy in tetris_piece:

                if tetris_piece_y + dy == board_row:
                    cells[tetris_piece_x + dx] = "*"

        lines.append(" " + "".join(cells) + hud[row])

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
        render_stub("SETTINGS", "Not implemented")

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


def handle_stub_key(key):

    # Settings placeholder screen: Backspace or Esc returns to the menu
    if key in (8, 27):
        enter_state(APP_MENU)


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
                "",
                "Enter: resume",
                "Esc: menu",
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
