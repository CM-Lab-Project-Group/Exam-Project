"""State of the connection to the PC: normal, lockdown or emergency.

Also owns the queue for packets the ESP sends and needs ACKs for
(see protocol.md sections 5, 7, 9 and 10).
"""
import asyncio
import networking
from networking import send_packet
from protocol_constants import PacketType, ErrorCode, EventType, State, Severity, Timing, next_id


class LinkState:
    NORMAL = 0
    LOCKDOWN = 1
    EMERGENCY = 2


state = LinkState.NORMAL
severity = Severity.OK            # health reported in heartbeat responses

_safe_state_hooks = []            # called when lockdown or emergency begins
_resume_hooks = []                # called when a RESET ends lockdown

_last_heard_ms = None             # when the last valid packet came in (None = none yet)

_queue = []                       # packets waiting to be sent
_in_flight = None                 # the one packet waiting for its ACK
_in_flight_sent_ms = 0
_retries = 0
_next_id = 0                      # id for the next packet we send

_emergency_message = ""
_emergency_sent_ms = 0


def reset():
    """Back to a fresh start (what a power cycle does)."""
    global state, severity, _last_heard_ms, _in_flight, _retries, _next_id
    state = LinkState.NORMAL
    severity = Severity.OK
    _last_heard_ms = None
    _in_flight = None
    _retries = 0
    _next_id = 0
    del _queue[:]
    del _safe_state_hooks[:]
    del _resume_hooks[:]


def on_safe_state(hook):
    """Register something that switches an output off in lockdown/emergency."""
    _safe_state_hooks.append(hook)


def on_resume(hook):
    """Register something that brings an output back after a RESET."""
    _resume_hooks.append(hook)


def _call_all(hooks):
    for hook in hooks:
        try:
            hook()
        except Exception as error:
            print("Hook failed:", error)


# --- hearing from the PC ---------------------------------------------------

def heard_from_pc():
    """Call for every valid packet; restarts the 15 second silence timer."""
    global _last_heard_ms
    _last_heard_ms = networking.now_ms()


def is_busy():
    """True while a packet is waiting for its ACK or is queued."""
    return _in_flight is not None or len(_queue) > 0

# --- sending reliable packets ----------------------------------------------

def send_reliable(packet):
    """Queue a packet that needs an ACK. Ids are filled in when it is sent."""
    if state != LinkState.NORMAL:
        return False
    _queue.append(dict(packet))
    _send_next()
    return True


def send_event(event_type, event_state):
    return send_reliable({"packet_type": PacketType.EVENT, "event_type": event_type, "state": event_state})


def send_sound_threshold(value):
    return send_reliable({"packet_type": PacketType.SOUND_THRESHOLD_UPDATE, "sound_tresh": value})


def _send_next():
    global _in_flight, _in_flight_sent_ms, _retries
    if _in_flight is not None or not _queue:
        return
    _in_flight = _queue.pop(0)
    _in_flight["packet_id"] = _next_id
    _in_flight_sent_ms = networking.now_ms()
    _retries = 0
    send_packet(_in_flight)


def ack_received(packet_id):
    """The PC's ACK carries the id to use for our next packet."""
    global _in_flight, _next_id
    if _in_flight is not None and packet_id == next_id(_in_flight["packet_id"]):
        _next_id = packet_id
        _in_flight = None
        _send_next()
    else:
        print("Ignoring unexpected ACK", packet_id)


def _resend_if_late():
    global _in_flight, _in_flight_sent_ms, _retries
    if _in_flight is None:
        return
    if networking.ms_since(_in_flight_sent_ms) < Timing.ACK_TIMEOUT_S * 1000:
        return
    if _retries < Timing.MAX_RETRIES:
        _retries += 1
        _in_flight_sent_ms = networking.now_ms()
        send_packet(_in_flight)
    else:
        print("Link problem: no ACK for", _in_flight)
        _in_flight = None          # the next packet reuses the same id
        _send_next()


# --- lockdown --------------------------------------------------------------

def enter_lockdown():
    global state, _in_flight
    if state != LinkState.NORMAL:
        return
    print("LOCKDOWN: no packets from the PC")
    state = LinkState.LOCKDOWN
    _in_flight = None
    del _queue[:]
    _call_all(_safe_state_hooks)


def handle_reset():
    """A RESET packet arrived: we start counting our own ids from 0 again."""
    global state, _next_id, _in_flight
    _next_id = 0
    _in_flight = None
    del _queue[:]
    if state == LinkState.LOCKDOWN:
        state = LinkState.NORMAL
        _call_all(_resume_hooks)
        print("Lockdown ended by RESET")


# --- emergency -------------------------------------------------------------

def enter_emergency(message="Emergency stop"):
    """Shut everything down for good. Only a power cycle gets out of this."""
    global state, _in_flight, _emergency_message
    if state == LinkState.EMERGENCY:
        return
    print("EMERGENCY:", message)
    state = LinkState.EMERGENCY
    _in_flight = None
    del _queue[:]
    _emergency_message = message
    _call_all(_safe_state_hooks)
    _send_emergency()


def _send_emergency():
    global _emergency_sent_ms
    # Sent directly: emergency repeats are exempt from the error rate limit.
    send_packet({"packet_type": PacketType.ERROR, "error_code": ErrorCode.EMERGENCY,
                 "message": _emergency_message})
    _emergency_sent_ms = networking.now_ms()


# --- timers ----------------------------------------------------------------

def tick():
    """Check all timers. run() calls this over and over."""
    if state == LinkState.EMERGENCY:
        if networking.ms_since(_emergency_sent_ms) >= Timing.EMERGENCY_REPEAT_S * 1000:
            _send_emergency()
    elif state == LinkState.NORMAL:
        silent = _last_heard_ms is not None and \
            networking.ms_since(_last_heard_ms) >= Timing.LOCKDOWN_TIMEOUT_S * 1000
        if silent:
            enter_lockdown()
        else:
            _resend_if_late()


async def run():
    while True:
        tick()
        await asyncio.sleep(0.05)
