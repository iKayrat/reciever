import datetime
import re
import sqlite3
import sys
import serial
import serial.tools.list_ports

# Configuration
# WARNING: If text is corrupted, try changing this speed to 9600 or matching your hardware!
BAUD_RATE = 115200
DB_FILE = "/home/abc/clicks.db"  # Absolute path to prevent "unable to open" errors


def init_simple_database():
    """Forces the creation of the table if it's missing."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS clicks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                button_id INTEGER NOT NULL,
                timestamp TEXT NOT NULL
            )
        """
        )
        conn.commit()


def save_click(button_id):
    """Inserts the ID and timestamp, creating the table if it was deleted."""
    current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO clicks (button_id, timestamp) VALUES (?, ?)",
                (button_id, current_time),
            )
            conn.commit()
        print(f" -> Saved! (ID: {button_id} at {current_time})")
    except sqlite3.OperationalError:
        # If the table somehow disappeared, recreate it and try once more
        init_simple_database()
        save_click(button_id)
    except sqlite3.Error as e:
        print(f" -> Database Error: {e}")


def find_usb_port():
    """Scans the system for available USB serial ports."""
    ports = serial.tools.list_ports.comports()
    for p in ports:
        if "USB" in p.description or "ttyUSB" in p.device or "ttyACM" in p.device:
            return p.device
    return None


# Initialize the table cleanly on start
init_simple_database()

PORT = find_usb_port()
if not PORT:
    print("Error: No USB serial devices found!")
    sys.exit(1)

print(f"Found device on {PORT}!")
print(f"Connecting at {BAUD_RATE} baud...")

try:
    with serial.Serial(PORT, BAUD_RATE, timeout=1) as ser:
        print(f"Connected! Listening and logging to {DB_FILE}...\n")

        while True:
            if ser.in_waiting > 0:
                line_bytes = ser.readline()
                line_text = line_bytes.decode("utf-8", errors="ignore")
                clean_data = line_text.strip()

                if clean_data:
                    print(f"Received data: '{clean_data}'")

                    # SMARTER REGEX: Looks for any block of 4 to 8 digits in the text.
                    # This extracts '14800376' or '14800372' even if the words are broken!
                    match = re.search(r"(\d{4,8})", clean_data)

                    if match:
                        try:
                            button_id = int(match.group(1))
                            save_click(button_id)
                        except ValueError:
                            print(" -> Error: Failed to parse ID.")
                    else:
                        print(
                            " -> Ignored: No valid button number found in text."
                        )

except serial.SerialException:
    print(f"\nError: Could not open port {PORT}.")
    sys.exit(1)
except KeyboardInterrupt:
    print("\nStopping listener. Goodbye!")
    sys.exit(0)
