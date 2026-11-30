# Test for camera_indicator.stop() (not part of the final program).
# Checks that:
#   1. on()/off() work normally
#   2. stop() turns the LED off immediately
#   3. after stop(), on() does nothing (LED stays off for good)
#   4. calling stop() or off() again doesn't crash

# mpremote connect port:rfc2217://localhost:4000 fs cp camera_indicator.py :camera_indicator.py + run test_camera_indicator_stop.py

import time
import camera_indicator


def main():
    camera_indicator.setup()

    print("1) on() - LED SHOULD be on")
    camera_indicator.on()
    time.sleep(2)

    print("2) off() - LED SHOULD be off")
    camera_indicator.off()
    time.sleep(2)

    print("3) on() again - LED SHOULD be on (off() doesn't disable it)")
    camera_indicator.on()
    time.sleep(2)

    print("4) stop() while on - LED SHOULD go off")
    camera_indicator.stop()
    time.sleep(2)

    print("5) on() after stop() - LED should stay OFF")
    camera_indicator.on()
    time.sleep(2)

    print("6) stop() and off() again - should not crash")
    camera_indicator.stop()
    camera_indicator.off()

    print("Done. LED disabled:", camera_indicator._led is None)


main()