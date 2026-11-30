# Test for buzzer.stop() (not part of the final program).
# Checks that:
#   1. normal beeps still work after a beep ends (update() doesn't disable the buzzer)
#   2. stop() silences a beep immediately
#   3. after stop(), the buzzer stays silent for good

import time
import buzzer


def run_for(ms):
    """Keep calling update() for a while, like the main loop would."""
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < ms:
        buzzer.update()
        time.sleep_ms(10)


def main():
    buzzer.setup()

    print("1) Start beep - you SHOULD hear it")
    buzzer.beep_start()
    run_for(1500)

    print("2) Stop beep - you SHOULD hear it (buzzer still works after a normal beep)")
    buzzer.beep_stop()
    run_for(1500)

    print("3) Long beep (3 s), cut off after 0.5 s by stop() - it SHOULD go silent early")
    buzzer.beep(1500, 3000)
    run_for(500)
    buzzer.stop()
    print("   stop() called")
    run_for(1500)

    print("4) Start beep after stop() - you should hear NOTHING")
    buzzer.beep_start()
    run_for(1500)

    print("5) stop() again - should not crash")
    buzzer.stop()

    print("Done. Buzzer disabled:", buzzer._pwm is None)


main()