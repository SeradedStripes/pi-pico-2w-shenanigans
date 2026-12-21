
import hardware

# Cache of the LCD contents
previous_screen = [" " * hardware.LCD_WIDTH for _ in range(hardware.LCD_HEIGHT)]


def show_lines(lines):

    global previous_screen

    hardware.display.clear()

    screen = []

    for row in range(hardware.LCD_HEIGHT):

        if row < len(lines):
            line = lines[row][:hardware.LCD_WIDTH]
        else:
            line = ""

        while len(line) < hardware.LCD_WIDTH:
            line += " "

        screen.append(line)

        hardware.display.move_to(row, 0)

        for char in line:
            hardware.display.write_char(char)

    # The cache is kept in sync with the screen.
    # The editor diff relies on this sync.
    previous_screen = screen
