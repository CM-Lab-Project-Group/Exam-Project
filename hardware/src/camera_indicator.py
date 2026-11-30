from machine import Pin

# Red LED on GPIO13: on while the camera is recording, off otherwise.
LED_PIN = 13

_led = None


def setup():
    """Call once at startup in main.py"""
    global _led
    _led = Pin(LED_PIN, Pin.OUT, value=0)


def on():
    if _led is None:
        return  # not setup or stopped for good
    _led.on()


def off():
    if _led is None:
        return  # not setup or stopped for good
    _led.off()


def stop():
    """Turn the LED off and disable it for good (lockdown/emergency).
    After this, on() does nothing until setup() is called again."""
    global _led
    off()
    _led = None