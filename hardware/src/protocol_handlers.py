"""The rules of protocol.md, written as handlers for the packet router.

In the order they run for each packet:

  1. FIRST     ignore_in_emergency = an emergency ESP answers nothing
  2. PARSE     parse_json
  3. VALIDATE  require_object, validate_packet
  4. PROTOCOL  note_valid_packet  =  restarts the lockdown timer
               lockdown_gate     =   in lockdown only RESET gets through
               handle_error      =   logs ERROR packets, reacts to EMERGENCY
               reject_unknown_type
               handle_ack         =  the PC acknowledged one of our packets
               handle_reset
               track_sequence     =  drops duplicates
  5. NORMAL    features (heartbeat, camera, ...)
  6. LAST      acknowledge      =    not reached if anything above aborted"""

import json
import link
from link import LinkState
from networking import Chain, Priority, register_handler
from protocol_constants import PacketType, ErrorCode, EventType, State, Timing, next_id

KNOWN_TYPES = (
    PacketType.ACK, PacketType.HEARTBEAT, PacketType.HEARTBEAT_RESPONSE,
    PacketType.DECIBLES_UPDATE, PacketType.TRIGGER_CAMERA,
    PacketType.SOUND_THRESHOLD_UPDATE, PacketType.EVENT, PacketType.ERROR,
    PacketType.RESET,
)
NO_ID = (PacketType.ERROR, PacketType.DECIBLES_UPDATE)         
NOT_SEQUENCED = (PacketType.ACK,) + NO_ID                        
NEVER_ACKED = NOT_SEQUENCED + (PacketType.HEARTBEAT,            
                               PacketType.HEARTBEAT_RESPONSE)

REQUIRED_KEYS = {
    PacketType.HEARTBEAT_RESPONSE: ("severity",),
    PacketType.DECIBLES_UPDATE: ("decibles",),
    PacketType.SOUND_THRESHOLD_UPDATE: ("sound_tresh",),
    PacketType.EVENT: ("event_type", "state"),
    PacketType.ERROR: ("error_code",),
}

ALLOWED = {
    "event_type": [EventType.CAMERA, EventType.RECORDING],
    "state": [State.OFF, State.ON],
    "error_code": [0, 1, 2, 3, 4, 5, 6],
    "severity": (0, 100),
    "sound_tresh": (0, 100),
}

_expected_id = None

def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)

def _is_whole_number(value):
    return isinstance(value, int) and not isinstance(value, bool)

def ignore_in_emergency(ctx) -> int | None:
    if link.state == LinkState.EMERGENCY:
        return Chain.ABORT

def parse_json(ctx):
    try:
        ctx.packet = json.loads(ctx.line)
    except ValueError:
        ctx.send_error(ErrorCode.INVALID_JSON, "Invalid JSON")
        return Chain.ABORT

def require_object(ctx):
    if not isinstance(ctx.packet, dict):
        ctx.send_error(ErrorCode.NOT_AN_OBJECT, "Packet must be a JSON object")
        return Chain.ABORT

def find_problem(packet):
    """Returns (error code, message) for the first problem, or None."""
    if "packet_type" not in packet:
        return ErrorCode.MISSING_KEY, "packet_type"
    ptype = packet["packet_type"]
    if not _is_whole_number(ptype):
        return ErrorCode.INVALID_VALUE, "packet_type must be numeric"

    if ptype not in NO_ID:
        if "packet_id" not in packet:
            return ErrorCode.MISSING_KEY, "packet_id"
        pid = packet["packet_id"]
        if not _is_whole_number(pid) or not 0 <= pid < Timing.PACKET_ID_MODULO:
            return ErrorCode.INVALID_VALUE, "packet_id must be 0-65535"
        if ptype == PacketType.RESET and pid != 0:
            return ErrorCode.INVALID_VALUE, "RESET must use packet_id 0"

    keys = REQUIRED_KEYS.get(ptype, ())
    for key in keys:
        if key not in packet:
            return ErrorCode.MISSING_KEY, key
    for key in keys:
        value = packet[key]
        allowed = ALLOWED.get(key)
        if not _is_number(value):
            return ErrorCode.INVALID_VALUE, key + " must be numeric"
        if isinstance(allowed, list) and value not in allowed:
            return ErrorCode.INVALID_VALUE, key + " has an unknown value"
        if isinstance(allowed, tuple) and not allowed[0] <= value <= allowed[1]:
            return ErrorCode.INVALID_VALUE, key + " out of range"
    return None

def validate_packet(ctx):
    problem = find_problem(ctx.packet)
    if problem:
        ctx.send_error(problem[0], problem[1])
        return Chain.ABORT
    
def note_valid_packet(ctx):
    link.heard_from_pc()

def lockdown_gate(ctx):
    if link.state != LinkState.LOCKDOWN:
        return
    ptype = ctx.packet["packet_type"]
    if ptype == PacketType.RESET or ptype == PacketType.ERROR:   # ERRORs are never answered
        return
    ctx.send_error(ErrorCode.LOCKDOWN, "Locked")
    return Chain.ABORT

def handle_error(ctx):
    print("Peer error:", ctx.packet)
    if ctx.packet["error_code"] == ErrorCode.EMERGENCY:
        link.enter_emergency("Emergency from the PC")
        return Chain.ABORT

def reject_unknown_type(ctx):
    ptype = ctx.packet["packet_type"]
    if ptype in KNOWN_TYPES:
        return
    ctx.send_ack(next_id(ctx.packet["packet_id"]))
    ctx.send_error(ErrorCode.UNKNOWN_PACKET_TYPE, "Unknown packet type %s" % ptype)
    return Chain.ABORT

def handle_ack(ctx):
    link.ack_received(ctx.packet["packet_id"])
    return Chain.ABORT

def handle_reset(ctx):
    global _expected_id
    link.handle_reset()
    _expected_id = 1    
    ctx.send_ack(1)
    return Chain.ABORT

def track_sequence(ctx):
    global _expected_id
    packet = ctx.packet
    if packet["packet_type"] in NOT_SEQUENCED:
        return
    pid = packet["packet_id"]
    if _expected_id is not None:
        if pid == (_expected_id - 1) % Timing.PACKET_ID_MODULO:
            ctx.send_ack(_expected_id)   
            return Chain.ABORT
        if pid == 0 and _expected_id != 0:
            print("PC restarted")
        elif pid != _expected_id:
            print("Unexpected packet id", pid, "expected", _expected_id)
    _expected_id = next_id(pid)

def acknowledge(ctx):
    packet = ctx.packet
    if packet["packet_type"] not in NEVER_ACKED:
        ctx.send_ack(next_id(packet["packet_id"]))

def register_protocol_handlers():
    global _expected_id
    _expected_id = None
    register_handler(None, ignore_in_emergency, Priority.FIRST)
    register_handler(None, parse_json, Priority.PARSE)
    register_handler(None, require_object, Priority.VALIDATE)
    register_handler(None, validate_packet, Priority.VALIDATE)
    register_handler(None, note_valid_packet, Priority.PROTOCOL)
    register_handler(None, lockdown_gate, Priority.PROTOCOL)
    register_handler(PacketType.ERROR, handle_error, Priority.PROTOCOL)
    register_handler(None, reject_unknown_type, Priority.PROTOCOL)
    register_handler(PacketType.ACK, handle_ack, Priority.PROTOCOL)
    register_handler(PacketType.RESET, handle_reset, Priority.PROTOCOL)
    register_handler(None, track_sequence, Priority.PROTOCOL)
    register_handler(None, acknowledge, Priority.LAST)
