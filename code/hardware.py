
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
