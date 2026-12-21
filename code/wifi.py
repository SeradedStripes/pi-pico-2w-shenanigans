
from time import sleep_ms

import hardware
import screen

# Default WiFi credentials for the Pico 2 W.
# They can be edited on the WiFi screen.

WIFI_SSID = ""
WIFI_PASSWORD = ""

wifi_interface = None
wifi_message = "Disconnected"
wifi_field = 0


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


def wifi_status():

    wlan = get_wifi()

    if wlan is None:
        return "Unavailable"

    if wlan.isconnected():
        return "Connected"

    return wifi_message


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
    budget = hardware.LCD_WIDTH - 1 - len(label)

    if len(text) > budget:
        text = "<" + text[-(budget - 1):]

    return prefix + label + text


def render_wifi():

    wlan = get_wifi()

    if wlan is not None and wlan.isconnected():
        status_line = wlan.ifconfig()[0]
    else:
        status_line = wifi_status()

    screen.show_lines([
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


def handle_key(key, back):

    global WIFI_SSID, WIFI_PASSWORD, wifi_field

    # Esc returns to the previous screen.
    if key == 27:
        back()
        return

    # Enter toggles the connection.
    if key == 13:
        toggle_wifi()
        return

    # Up and Down arrows select the SSID or password field.
    if key == hardware.KEY_UP or key == hardware.KEY_DOWN:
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
