import asyncio
import json
import time
import threading
from collections import deque
from typing import Any, Callable
import serial

class PacketType:
    ACK=0; HEARTBEAT=1; HEARTBEAT_RESPONSE=2; DECIBLES_UPDATE=3
    TRIGGER_CAMERA=4; SOUND_THRESHOLD_UPDATE=5; EVENT=6; ERROR=7; RESET=8
class ErrorCode:
    INVALID_JSON=0; NOT_AN_OBJECT=1; MISSING_KEY=2; INVALID_VALUE=3
    UNKNOWN_PACKET_TYPE=4; LOCKDOWN=5; EMERGENCY=6
class Timing:
    HEARTBEAT_INTERVAL_S=5; ACK_TIMEOUT_S=.5; MAX_RETRIES=3
    MISSED_HEARTBEATS_LIMIT=3; LOCKDOWN_TIMEOUT_S=15
    ERROR_MIN_INTERVAL_S=1; PACKET_ID_MODULO=65536

Handler = Callable[[dict[str, Any]], None]
_handlers: dict[Any, Handler] = {}
_queue = deque()
_unreliable = deque()   # id-less packets (DECIBLES_UPDATE): sent once, never retried
_lock = threading.Lock()
_next_id = 0
_pending = None
_pending_sent_at = 0.0
_pending_retries = 0
_last_heartbeat = 0.0
_missed_heartbeats = 0
_lockdown = False
_emergency = False
_expected_esp_id = None


def register_handler(packet_type, handler):
    """Register a callback for an incoming numeric protocol packet type."""
    _handlers[packet_type] = handler
    print(f"Registered handler for packet type: {packet_type}")


def next_id(packet_id):
    return (packet_id + 1) % Timing.PACKET_ID_MODULO


def write_serial(payload: dict):
    """Queue a packet for sending. IDs are assigned when it reaches the head."""
    if not isinstance(payload, dict) or "packet_type" not in payload:
        raise ValueError("Packet must be a dict containing packet_type")
    packet = dict(payload)
    # Support the former symbolic heartbeat input while enforcing numeric protocol.
    if packet["packet_type"] == "heartbeat":
        packet["packet_type"] = PacketType.HEARTBEAT
    ptype = packet["packet_type"]
    if ptype in (PacketType.ACK, PacketType.ERROR, PacketType.DECIBLES_UPDATE,
                 PacketType.HEARTBEAT_RESPONSE):
        raise ValueError("This packet type is receiver-generated or id-less")
    if ptype == PacketType.RESET:
        packet["packet_id"] = 0
    elif "packet_id" not in packet:
        packet["packet_id"] = None  # assigned at dispatch
    with _lock:
        _queue.append(packet)


def _send(s, packet):
    s.write((json.dumps(packet, separators=(",", ":")) + "\n").encode("utf-8"))


def _emit_error(s, code, message):
    # Protocol says PC logs invalid input, but sends ERROR only for valid JSON objects.
    _send(s, {"packet_type": PacketType.ERROR, "error_code": code, "message": message})


def _dispatch(packet):
    handler = _handlers.get(packet.get("packet_type"))
    if handler:
        try: handler(packet)
        except Exception as exc: print("Packet handler failed:", exc)


def _receive(line, s):
    global _next_id, _pending, _pending_retries, _missed_heartbeats
    global _expected_esp_id, _lockdown, _emergency
    if not line: return
    text = line.decode("utf-8", errors="replace").strip()
    if not text: return
    try: packet = json.loads(text)
    except ValueError:
        print("Ignoring non-JSON serial line:", text)
        return  # boot/debug lines are not answered
    if not isinstance(packet, dict):
        print("Invalid packet: expected JSON object")
        return
    ptype = packet.get("packet_type")
    if ptype is None:
        print("Invalid packet: missing packet_type")
        _emit_error(s, ErrorCode.MISSING_KEY, "packet_type")
        return
    if isinstance(ptype, bool) or not isinstance(ptype, int):
        print("Invalid packet_type value")
        _emit_error(s, ErrorCode.INVALID_VALUE, "packet_type must be numeric")
        return
    required = {
        PacketType.HEARTBEAT_RESPONSE: ("packet_id", "severity"),
        PacketType.SOUND_THRESHOLD_UPDATE: ("packet_id", "sound_tresh"),
        PacketType.EVENT: ("packet_id", "event_type", "state"),
        PacketType.ACK: ("packet_id",),
        PacketType.TRIGGER_CAMERA: ("packet_id",),
        PacketType.HEARTBEAT: ("packet_id",),
        PacketType.RESET: ("packet_id",),
    }.get(ptype, ("error_code",) if ptype == PacketType.ERROR else ())
    for key in required:
        if key not in packet:
            print("Invalid packet: missing", key)
            if ptype != PacketType.ERROR:
                _emit_error(s, ErrorCode.MISSING_KEY, key)
            return
    ranges = {"severity": (0, 100), "event_type": (0, 1), "state": (0, 1),
             "sound_tresh": (0, 100), "error_code": (0, 6)}
    for key, (low, high) in ranges.items():
        if key in packet:
            value = packet[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                print("Invalid packet value:", key)
                if ptype != PacketType.ERROR:
                    _emit_error(s, ErrorCode.INVALID_VALUE, key)
                return
    if ptype == PacketType.ERROR:
        print("ESP error:", packet)
        if packet.get("error_code") == ErrorCode.EMERGENCY:
            _emergency = True
            _queue.clear()
            _pending = None
        _dispatch(packet)
        return
    if ptype == PacketType.HEARTBEAT_RESPONSE:
        expected = next_id(_pending["packet_id"]) if _pending and _pending["packet_type"] == PacketType.HEARTBEAT else None
        if expected is not None and packet.get("packet_id") == expected:
            _pending = None
            _pending_retries = 0
            _next_id = expected
            _missed_heartbeats = 0
        severity = packet.get("severity", 0)
        if severity == 100:
            _emergency = True
            _queue.clear()
            _pending = None
        _dispatch(packet)
        return
    if ptype == PacketType.ACK:
        if _pending and packet.get("packet_id") == next_id(_pending["packet_id"]):
            _next_id = packet["packet_id"]
            _pending = None
            _pending_retries = 0
        else:
            print("Ignoring unexpected ACK", packet)
        return
    if ptype == PacketType.DECIBLES_UPDATE:
        _dispatch(packet)
        return
    if ptype not in range(0, 9):
        print("Unknown packet type", ptype)
        if isinstance(packet.get("packet_id"), int):
            _send(s, {"packet_type": PacketType.ACK, "packet_id": next_id(packet["packet_id"])})
        _emit_error(s, ErrorCode.UNKNOWN_PACKET_TYPE, str(ptype))
        return
    if "packet_id" not in packet:
        print("Invalid packet: missing packet_id")
        _emit_error(s, ErrorCode.MISSING_KEY, "packet_id")
        return
    pid = packet["packet_id"]
    if isinstance(pid, bool) or not isinstance(pid, int) or not 0 <= pid <= 65535:
        _emit_error(s, ErrorCode.INVALID_VALUE, "packet_id must be 0-65535")
        return
    if _expected_esp_id is not None:
        if pid == ((_expected_esp_id - 1) % 65536):
            _send(s, {"packet_type": PacketType.ACK, "packet_id": _expected_esp_id})
            return
        if pid == 0 and _expected_esp_id != 0:
            _expected_esp_id = 0  # ESP restart
    _expected_esp_id = next_id(pid)
    _dispatch(packet)
    _send(s, {"packet_type": PacketType.ACK, "packet_id": _expected_esp_id})



def _pump(s):
    """Send one queued reliable packet, retransmit on timeout, and heartbeat."""
    global _next_id, _pending, _pending_sent_at, _pending_retries, _last_heartbeat, _missed_heartbeats, _lockdown
    now = time.monotonic()
    if _emergency or _lockdown: return
    while _unreliable:
        _send(s, _unreliable.popleft())
    if _pending:
        if now - _pending_sent_at >= Timing.ACK_TIMEOUT_S:
            if _pending_retries < Timing.MAX_RETRIES:
                _send(s, _pending)
                _pending_retries += 1
                _pending_sent_at = now
            else:
                print("Reliable packet failed after retries:", _pending)
                if _pending["packet_type"] == PacketType.HEARTBEAT:
                    _missed_heartbeats += 1
                    if _missed_heartbeats >= Timing.MISSED_HEARTBEATS_LIMIT:
                        _lockdown = True
                        _queue.clear()
                        print("LOCKDOWN: heartbeat responses lost")
                # Failed packet uses same ID for the next queued packet.
                _pending = None
                _pending_retries = 0
        return
    if _queue:
        packet = _queue.popleft()
        if packet["packet_type"] == PacketType.RESET:
            _send(s, packet)
            _pending = packet
            _next_id = 0
        else:
            packet["packet_id"] = _next_id
            _pending = packet
            _send(s, packet)
        _pending_sent_at = now
        _pending_retries = 0
        return
    if now - _last_heartbeat >= Timing.HEARTBEAT_INTERVAL_S:
        packet = {"packet_type": PacketType.HEARTBEAT, "packet_id": _next_id}
        _pending = packet
        _send(s, packet)
        _pending_sent_at = now
        _pending_retries = 0
        _last_heartbeat = now


def send_decibels(value):
    """Send the current sound level (DECIBLES_UPDATE). no id, no ACK, no retry."""
    _unreliable.append({"packet_type": PacketType.DECIBLES_UPDATE, "decibles": round(value)})


def reconnect(s=None):
    """Clear PC-side lockdown state; queues a RESET if a serial connection is active."""
    global _lockdown, _emergency, _next_id, _pending, _expected_esp_id
    if _emergency:
        print("Emergency state cannot be cleared without restarting the program")
        return
    _lockdown = False
    _next_id = 0
    _pending = None
    _expected_esp_id = None
    with _lock:
        _queue.clear()
        _queue.append({"packet_type": PacketType.RESET, "packet_id": 0})
    print("Reconnect requested; RESET queued")


def poll_serial(serial_url="rfc2217://localhost:4000"):
    """Poll UART; this is intentionally synchronous for executor/thread use."""
    with serial.serial_for_url(serial_url, timeout=0.05) as s:
        try:
            line = s.readline()
            if line:
                _receive(line, s)
            _pump(s)
        except serial.SerialException as exc:
            print("Serial connection error:", exc)


def run_serial_forever(serial_url="rfc2217://localhost:4000"):
    """"Keep the connection to the EPS open and handle packets. Runs forever."""
    while True:
        try:
            with serial.serial_for_url(serial_url, timeout=0.05) as s:
                print("Connected to", serial_url)
                while True:
                    line = s.readline()
                    if line:
                        _receive(line, s)
                    _pump(s)
        except serial.SerialException as exc:
            print("Serial connection error:", exc, "- retrying in 2 s")
            time.sleep(2)


async def run_serial(serial_url="rfc2217://localhost:4000"):
    """Async version of run_serial_forever(), so it doesn't block"""
    await asyncio.to_thread(run_serial_forever, serial_url)