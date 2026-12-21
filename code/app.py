
from time import sleep_ms

import hardware
import screen
import editor
import wifi
import tetris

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


def render_menu():

    lines = ["MENU  ^v+Enter"]

    for index, item in enumerate(menu_items):

        if index == menu_index:
            prefix = "> "
        else:
            prefix = "  "

        lines.append(prefix + item)

    screen.show_lines(lines)


def render_settings():

    lines = ["SETTINGS"]

    for index, item in enumerate(settings_items):

        if index == settings_index:
            prefix = "> "
        else:
            prefix = "  "

        lines.append(prefix + item)

    lines.append(wifi.wifi_status())
    lines.append("Enter: open")

    screen.show_lines(lines)


def enter_state(new_state):

    global app_state

    app_state = new_state

    if new_state == APP_EDITOR:

        # Display on, cursor on, blinking on
        hardware.display.command(0x0F)
        editor.render_editor()

    elif new_state == APP_SETTINGS:

        # Display on, cursor off
        hardware.display.command(0x0C)
        render_settings()

    elif new_state == APP_WIFI:

        # Display on, cursor off
        hardware.display.command(0x0C)
        wifi.render_wifi()

    elif new_state == APP_TETRIS:

        # Display on, cursor off
        hardware.display.command(0x0C)
        tetris.start_tetris()

    else:

        # Display on, cursor off
        hardware.display.command(0x0C)
        render_menu()


def go_menu():

    enter_state(APP_MENU)


def go_settings():

    enter_state(APP_SETTINGS)


def handle_menu_key(key):

    global menu_index

    # Up/Down arrows move the selection
    if key == hardware.KEY_DOWN:
        menu_index = (menu_index + 1) % len(menu_items)

    elif key == hardware.KEY_UP:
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
    if key == hardware.KEY_DOWN:
        settings_index = (settings_index + 1) % len(settings_items)

    elif key == hardware.KEY_UP:
        settings_index = (settings_index - 1) % len(settings_items)

    elif key == 13:
        enter_state(SETTINGS_APPS[settings_index])
        return

    else:
        return

    render_settings()


def read_keyboard():

    try:
        data = hardware.i2c.readfrom(hardware.KEYBOARD_ADDRESS, 2)

    except OSError:
        return

    key = data[0]

    # Gravity advances on every poll while Tetris is running,
    # whether or not a key was pressed this poll
    if app_state == APP_TETRIS:
        tetris.tetris_tick()

    if key == 0:
        return

    if app_state == APP_MENU:
        handle_menu_key(key)

    elif app_state == APP_EDITOR:
        editor.handle_key(key, go_menu)

    elif app_state == APP_TETRIS:
        tetris.handle_key(key, go_menu)

    elif app_state == APP_WIFI:
        wifi.handle_key(key, go_settings)

    elif app_state == APP_SETTINGS:
        handle_settings_key(key)


def run_app():

    editor.text_buffer = ""

    screen.previous_screen = [
        " " * hardware.LCD_WIDTH for _ in range(hardware.LCD_HEIGHT)
    ]

    # Open on the menu
    enter_state(APP_MENU)

    while True:

        read_keyboard()

        sleep_ms(20)
