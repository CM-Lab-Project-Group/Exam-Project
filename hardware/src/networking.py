import json
import sys
import asyncio

class PacketType:
    ACK = 0
    HEARTBEAT = 1
    HEARTBEAT_RESPONSE = 2
    DECIBLES_UPDATE = 3
    TRIGGER_CAMERA = 4
    SOUND_THRESHOLD_UPDATE = 5
    EVENT = 6
    ERROR = 7
    RESET = 8

class ErrorCode:
    INVALID_JSON = 0
    NOT_AN_OBJECT = 1
    MISSING_KEY = 2
    INVALID_VALUE = 3
    UNKNOWN_PACKET_TYPE = 4
    LOCKDOWN = 5
    EMERGENCY = 6

PACKET_ID_MODULO = 65536
_handlers = {}
_expected_id = None
_error_last = None
_error_suppressed = 0

def next_id(packet_id):
    return (packet_id + 1) % PACKET_ID_MODULO

def register_handler(packet_type, handler):
    _handlers[packet_type] = handler

def _send(packet):
    print(json.dumps(packet, separators=(",", ":")))

def _send_error(code, message=""):
    global _error_last, _error_suppressed
    now = time_ms() / 1000
    if _error_last is not None and now - _error_last < 1:
        _error_suppressed += 1
        return
    packet = {"packet_type": PacketType.ERROR, "error_code": code}
    if message:
        packet["message"] = message
    if _error_suppressed:
        packet["suppressed"] = _error_suppressed
        _error_suppressed = 0
    _send(packet)
    _error_last = now

def time_ms():
    try:
        return asyncio.get_event_loop().time() * 1000
    except Exception:
        return 0

def _validate(packet):
    if "packet_type" not in packet:
        return ErrorCode.MISSING_KEY, "packet_type"
    try:
        ptype = packet["packet_type"]
        if isinstance(ptype, bool) or not isinstance(ptype, int):
            return ErrorCode.INVALID_VALUE, "packet_type must be numeric"
    except Exception:
        return ErrorCode.INVALID_VALUE, "packet_type"
    if ptype not in (PacketType.ERROR, PacketType.DECIBLES_UPDATE):
        if "packet_id" not in packet:
            return ErrorCode.MISSING_KEY, "packet_id"
        pid = packet["packet_id"]
        if isinstance(pid, bool) or not isinstance(pid, int) or not 0 <= pid <= 65535:
            return ErrorCode.INVALID_VALUE, "packet_id must be 0-65535"
    required = {
        PacketType.HEARTBEAT_RESPONSE: ("severity",),
        PacketType.DECIBLES_UPDATE: ("decibles",),
        PacketType.SOUND_THRESHOLD_UPDATE: ("sound_tresh",),
        PacketType.EVENT: ("event_type", "state"),
        PacketType.ERROR: ("error_code",),
    }.get(ptype, ())
    for key in required:
        if key not in packet:
            return ErrorCode.MISSING_KEY, key
    numeric_ranges = {
        "event_type": (0, 1), "state": (0, 1), "severity": (0, 100),
        "sound_tresh": (0, 1), "error_code": (0, 6),
    }
    for key in required:
        if key in numeric_ranges:
            value = packet[key]
            low, high = numeric_ranges[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                return ErrorCode.INVALID_VALUE, key + " out of range or not numeric"
    if ptype == PacketType.EVENT and packet["event_type"] not in (0, 1):
        return ErrorCode.INVALID_VALUE, "event_type must be 0 or 1"
    return None

async def _dispatch(packet):
    ptype = packet["packet_type"]
    handler = _handlers.get(ptype)
    if handler:
        result = await handler(packet)
        if isinstance(result, dict):
            _send(result)

async def handle_line(line):
    """Process one incoming line; exposed for tests and alternate transports."""
    global _expected_id
    line = line.strip()
    if not line:
        return
    try:
        packet = json.loads(line)
    except Exception:
        _send_error(ErrorCode.INVALID_JSON, "Invalid JSON")
        return
    if not isinstance(packet, dict):
        _send_error(ErrorCode.NOT_AN_OBJECT, "Packet must be a JSON object")
        return
    invalid = _validate(packet)
    if invalid:
        _send_error(invalid[0], invalid[1])
        return
    ptype = packet["packet_type"]
    if ptype == PacketType.ERROR:
        print("Peer error:", packet)
        return
    if ptype == PacketType.DECIBLES_UPDATE:
        await _dispatch(packet)
        return
    if ptype == PacketType.ACK:
        # ACKs are handled by the PC; ESP has no outgoing reliable queue here.
        return
    if ptype not in range(0, 9):
        _send({"packet_type": PacketType.ACK, "packet_id": next_id(packet["packet_id"])})
        _send_error(ErrorCode.UNKNOWN_PACKET_TYPE, "Unknown packet type %s" % ptype)
        return
    pid = packet["packet_id"]
    if ptype == PacketType.RESET and pid == 0:
        _expected_id = 1
        _send({"packet_type": PacketType.ACK, "packet_id": 1})
        return
    if _expected_id is not None:
        if pid == (_expected_id - 1) % PACKET_ID_MODULO:
            _send({"packet_type": PacketType.ACK, "packet_id": _expected_id})
            return
        if pid == 0 and _expected_id != 0:  # peer restart
            _expected_id = 0
    _expected_id = next_id(pid)
    if ptype == PacketType.HEARTBEAT:
        await _dispatch(packet)  # response takes the place of an ACK
    else:
        await _dispatch(packet)
        _send({"packet_type": PacketType.ACK, "packet_id": _expected_id})

async def listenForIncomingPackets():
    """Poll stdin for complete UART lines, tolerating CRLF and blank lines."""
    while True:
        try:
            line = sys.stdin.readline()
        except Exception:
            line = ""
        if line:
            await handle_line(line)
        else:
            await asyncio.sleep_ms(20) if hasattr(asyncio, "sleep_ms") else await asyncio.sleep(0.02)
