from machine import Pin

# Number of LEDs connected to the shift register
NUM_LEDS = 8

# Pins connected to the 74HC595 shift register
data  = Pin(18, Pin.OUT)  # DS
clock = Pin(19, Pin.OUT)  # SHCP
latch = Pin(5, Pin.OUT)   # STCP

def from_rms(level):
    """Convert RMS volume (0 to 100) to an LED count (0 to NUM_LEDS)."""
    return round((level / 100) * NUM_LEDS)

def from_dbfs(level):
    """Convert dBFS volume (-60 to 0) to an LED count (0 to NUM_LEDS)."""
    return round(((level + 60) / 60) * NUM_LEDS)

def update_leds(level):
    """Light up level LEDs (0 to NUM_LEDS) on the 74HC595."""
    level = max(0, min(NUM_LEDS, int(level)))
    latch.value(0)

    for i in range(NUM_LEDS):
        clock.value(0)
        if i < level:
            data.value(1)
        else:
            data.value(0)
        clock.value(1)

    latch.value(1)