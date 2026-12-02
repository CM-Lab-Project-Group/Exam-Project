import buzzer
import camera_indicator
from networking import Chain, Context
from protocol_constants import EventType, State

_recording = False  # what the PC last told us


def handle_event(ctx: Context):
    """The PC says recording started or stopped: switch the REC LED and beep."""
    global _recording
    packet = ctx.packet
    if packet["event_type"] != EventType.RECORDING:
        return Chain.CONTINUE

    recording = packet["state"] == State.ON
    if recording == _recording:
        return Chain.CONTINUE
    _recording = recording

    if recording:
        camera_indicator.on()
        buzzer.beep_start()
    else:
        camera_indicator.off()
        buzzer.beep_stop()
    return Chain.CONTINUE