# Polls the button and the sensitivity knob, and sends a packet to the PC when something changes.
# poll_hardware() must be called often (every ~10 ms), see main.py.

import button
import sensitivity
from protocol_constants import PacketType
import link

def send_button_packet():
    link.send_reliable({"packet_type": PacketType.TRIGGER_CAMERA})


def send_sensitivity_packet():
    value = sensitivity.read()
    if value is None:
        return
    link.send_sound_threshold(value)


_pending_threshold = None  # newest knob value that hasn't been sent yet


def poll_hardware():
    global _pending_threshold

    if button.was_pressed():
        send_button_packet()

    if sensitivity.has_changed():
        _pending_threshold = sensitivity.read()   # remember only the newest value

    if _pending_threshold is not None and not link.is_busy():
        link.send_sound_threshold(_pending_threshold)
        _pending_threshold = None