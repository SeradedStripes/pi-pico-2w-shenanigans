
from machine import Pin, I2C
from time import sleep

i2c = I2C(
    0,
    sda=Pin(4),
    scl=Pin(5),
    freq=100000
)

while True:
    devices = i2c.scan()

    print("I2C devices:", devices)

    if 95 in devices:
        print("CardKB detected!")

    elif len(devices) == 0:
        print("No I2C devices found")

    else:
        print("Device found, but not at 0x5F")

    sleep(2)
