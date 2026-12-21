
from machine import Pin
from time import sleep_ms, sleep_us


class LCD1604:
    # HD44780 command constants
    CLEAR_DISPLAY = 0x01
    RETURN_HOME = 0x02
    ENTRY_MODE = 0x06
    DISPLAY_ON = 0x0C
    FUNCTION_SET = 0x28
    SET_DDRAM = 0x80

    def __init__(self, rs, en, d4, d5, d6, d7):
        self.rs = Pin(rs, Pin.OUT)
        self.en = Pin(en, Pin.OUT)

        self.data = [
            Pin(d4, Pin.OUT),
            Pin(d5, Pin.OUT),
            Pin(d6, Pin.OUT),
            Pin(d7, Pin.OUT),
        ]

        self.rs.value(0)
        self.en.value(0)

        # Allow the LCD controller to power up.
        sleep_ms(50)

        # Initialise in 4-bit mode.
        # These are single nibbles, not full-byte commands.
        self._write_nibble(0x03)
        sleep_ms(5)
        self._write_nibble(0x03)
        sleep_us(150)
        self._write_nibble(0x03)
        sleep_us(150)
        self._write_nibble(0x02)

        # 4-bit mode, 2-line controller configuration,
        # 5x8 font. This also works for a 16x4 display.
        self.command(self.FUNCTION_SET)
        self.command(self.DISPLAY_ON)
        self.command(self.CLEAR_DISPLAY)
        sleep_ms(2)
        self.command(self.ENTRY_MODE)
        self._row = 0
        self._col = 0
        

    def _write_nibble(self, nibble):
        for i in range(4):
            self.data[i].value((nibble >> i) & 1)

        self.en.value(1)
        sleep_us(1)
        self.en.value(0)
        sleep_us(50)

    def _send(self, value, is_data):
        self.rs.value(1 if is_data else 0)

        # Upper nibble first, then lower nibble.
        self._write_nibble((value >> 4) & 0x0F)
        self._write_nibble(value & 0x0F)

        # Clear and Home need longer execution time.
        if not is_data and value in (
            self.CLEAR_DISPLAY, self.RETURN_HOME
        ):
            sleep_ms(2)

    def command(self, value):
        self._send(value, False)

    def write_char(self, char):
        self._send(ord(char), True)
        # Hardware auto-increments the cursor after each write.
        self._col += 1

    
    def clear(self):
        self.command(self.CLEAR_DISPLAY)
        self._row = 0
        self._col = 0
        sleep_ms(2)
        self.move_to(0, 0)


    def move_to(self, row, col):
        if not (0 <= row < 4 and 0 <= col < 16):
            raise ValueError("Position outside 16x4 display")

        # Standard 16x4 HD44780 row addresses:
        # Row 1 = 0x00, Row 2 = 0x40,
        # Row 3 = 0x10, Row 4 = 0x50.
        row_offsets = (0x00, 0x40, 0x10, 0x50)
        self.command(
            self.SET_DDRAM | (row_offsets[row] + col)
        )

        # Keep the cached cursor in sync with the hardware cursor.
        # putstr() wraps based on _row/_col; if they still hold the
        # position from the previous putstr() call, it wraps to the
        # wrong row and the intended characters are never written
        # (leaving ghost letters behind).
        self._row = row
        self._col = col

    
    def putstr(self, text):
        for char in text:
            if char == "\n":
                self._row = (self._row + 1) % 4
                self._col = 0
                self.move_to(self._row, self._col)
            else:
                if self._col >= 16:
                    self._row = (self._row + 1) % 4
                    self._col = 0
                    self.move_to(self._row, self._col)

                # write_char() advances _col.
                self.write_char(char)
