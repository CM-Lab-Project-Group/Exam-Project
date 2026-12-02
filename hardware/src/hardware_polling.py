# This file creates a method to be called in a while loop.
# Polls the state of the button and the sensitivity and triggers network requests when necessary

import button
import sensitivity

from networking import PacketType, send_packet
from protocol_constants import next_id

def send_button_packet():
    send_packet({
        "packet_type": PacketType.TRIGGER_CAMERA,
    })
    pass

def send_sensitivity_packet():
    value = sensitivity.read()
    if value is None:
        return
    
    send_packet({
        "packet_type": PacketType.SOUND_THRESHOLD_UPDATE,
        "sound_thresh": value,
    })

def poll_hardware():
    if button.was_pressed():
        send_button_packet()
    
    if sensitivity.has_changed():
        send_sensitivity_packet()