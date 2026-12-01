# Potentiometer on Pin 14 sets how sensitive the sound trigger is.
# Knob fully left = 0, fully right = 100.
#
# main.py calls has_changed() on every pass of its main loop and calls read()
# to send a SOUND_THRESHOLD_UPDATE to the PC whenever it returns True.

from machine import ADC, Pin

POT_PIN = 14

_adc = None
_last_value = None  # last value that was reported (None = nothing reported yet)


def setup():
    """Call once at startup."""
    global _adc
    _adc = ADC(
        Pin(POT_PIN),
        atten=ADC.ATTN_11DB  # Read the full 0-3.3 V range (without this the ADC only reads up to ~1 V)
    )


def read():
    """Current knob position, 0 to 100 (None if setup() wasn't called)."""
    if _adc is None:
        return None
    return round(_adc.read_u16() * 100 / 65535)


def has_changed():
    """Returns True if the knob position changed since the last check, else False."""
    global _last_value
    value = read()
    if value is None:
        return False  # not set up

    if value != _last_value:
        _last_value = value
        return True

    return False


def stop():
    """Disable the knob for good (lockdown/emergency).
    After this, read() returns None and has_changed() returns False."""
    global _adc
    _adc = None
