# Test for sensitivity.py (not part of the final program).
# Turn the knob in Wokwi: a line is printed only when it moves noticeably.
#
# mpremote connect port:rfc2217://localhost:4000 fs cp sensitivity.py :sensitivity.py + run test_sensitivity.py

import time
import sensitivity


def main():
    sensitivity.setup()
    print("Turn the knob...")

    while True:
        value = sensitivity.read_if_changed()
        if value is not None:
            print("Sensitivity:", round(value, 2))

        time.sleep_ms(50)


main()