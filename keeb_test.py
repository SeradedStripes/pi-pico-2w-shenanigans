
from machine import Pin, I2C
from time import sleep

i2c = I2C(
    0,
    sda=Pin(4),
    scl=Pin(5),
    freq=100000
)

print("I2C devices:", i2c.scan())
print("Press keys on CardKB...")

while True:
    key = i2c.readfrom(0x5F, 1)[0]

    if key != 0:
        print("Key pressed:", key, chr(key))

    sleep(0.1)
