from machine import Pin

# Number of LEDs connected to the shift register
NUM_LEDS = 8

# Pins connected to the 74HC595 shift register
data  = Pin(18, Pin.OUT)  # DS
clock = Pin(19, Pin.OUT)  # SHCP
latch = Pin(5, Pin.OUT)   # STCP

def update_leds(level):
    """Light up `level` LEDs (0 to NUM_LEDS) on the 74HC595."""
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

def update_from_rms(rms):
    """Convert RMS volume (0 to 100) to 0-NUM_LEDS LEDs."""
    level = round((rms / 100) * NUM_LEDS)
    update_leds(level)

def update_from_dbfs(dbfs):
    """Convert dBFS volume (-60 to 0) to 0-NUM_LEDS LEDs."""
    level = round(((dbfs + 60) / 60) * NUM_LEDS)
    update_leds(level)