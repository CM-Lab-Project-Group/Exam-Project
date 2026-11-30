# Potentiometer on Pinb 14 sets how sensitive the sound trigger is.
# Knob fully left = 0.0, fully right = 1.0 (matches sound_tresh in the protocol).
#
# main.py calls read_if_changed() on every pass of its main loop and sends a SOUND_THRESHOLD_UPDATE to the PC whenever it returns a value

from machine import ADC, Pin

POT_PIN = 14

_adc = None
_last_value = None  # last value that was reported (None = nothing reported yet)


def setup():
    """Call once at startup."""
    global _adc
    _adc = ADC(Pin(POT_PIN))
    # Read the full 0-3.3 V range (without this the ADC only reads up to ~1 V)
    _adc.atten(ADC.ATTN_11DB)


def read():
    """Current knob position, 0 to 100 (None if setup() wasn't called)."""
    if _adc is None:
        return None
    return round(_adc.read_u16() * 100 / 65535)


def read_if_changed():
    """Returns the knob position if it changed since the last report, else None."""
    global _last_value
    value = read()
    if value is None:
        return None  # not set up

    if value != _last_value:
        _last_value = value
        return value

    return None


def stop():
    """Disable the knob for good (lockdown/emergency).
    After this, read() and read_if_changed() return None."""
    global _adc
    _adc = None