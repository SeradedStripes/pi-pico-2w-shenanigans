
import hardware
import screen as screen_cache

text_buffer = ""

MAX_TEXT_LENGTH = 512


def render_editor():

    # Build wrapped text lines
    lines = [""]

    for char in text_buffer:

        if char == "\n":
            lines.append("")

        else:
            if len(lines[-1]) >= hardware.LCD_WIDTH:
                lines.append("")

            lines[-1] += char

    # Cursor position
    if len(lines[-1]) >= hardware.LCD_WIDTH:
        lines.append("")

    cursor_row = len(lines) - 1
    cursor_col = len(lines[-1])

    # Scroll to keep cursor visible
    first_row = max(
        0,
        cursor_row - (hardware.LCD_HEIGHT - 1)
    )

    # Build four display rows
    screen = []

    for row in range(hardware.LCD_HEIGHT):

        line_index = first_row + row

        if line_index < len(lines):
            line = lines[line_index][:hardware.LCD_WIDTH]
        else:
            line = ""

        while len(line) < hardware.LCD_WIDTH:
            line += " "

        screen.append(line)

    # Update only changed characters
    for row in range(hardware.LCD_HEIGHT):

        old_line = screen_cache.previous_screen[row]
        new_line = screen[row]

        col = 0

        while col < hardware.LCD_WIDTH:

            if old_line[col] != new_line[col]:

                start = col

                while (
                    col < hardware.LCD_WIDTH
                    and old_line[col] != new_line[col]
                ):
                    col += 1

                hardware.display.move_to(row, start)

                # The segment is already positioned.
                # It fits within this row.
                # Writing directly avoids stale putstr wrap tracking.
                # Stale tracking can redirect writes to the next row.
                # That leaves old characters in place as ghost letters.
                for char in new_line[start:col]:
                    hardware.display.write_char(char)

            else:
                col += 1

    # Save current display state
    screen_cache.previous_screen = screen

    # Position cursor
    visible_cursor_row = cursor_row - first_row

    hardware.display.move_to(
        visible_cursor_row,
        min(cursor_col, hardware.LCD_WIDTH - 1)
    )


def handle_key(key, back):

    global text_buffer

    # Esc returns to the previous screen.
    if key == 27:
        back()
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
