"""Packet router for the ESP.

This file only moves packets around. It reads lines from the UART and runs
each one through a chain of handlers. Parsing, checking, ACKs, heartbeats and
every feature are handlers that sign up with register_handler().

    register_handler(packet_type, handler, priority)

  packet_type  a PacketType, or None to see every packet
  priority     lower runs first (see Priority); ties run in the order registered
  handler      a function or async function taking one argument, ctx.
               It returns Chain.CONTINUE (or nothing) to let the next handler
               run, or Chain.ABORT to stop the chain for this packet.

Handlers for a specific packet_type are skipped until a packet has been
parsed and its type matches. If a handler aborts or raises an exception, the
rest of the chain does not run, so nothing after it (like the ACK) happens.
"""
import json
import sys
import time
import asyncio
from protocol_constants import PacketType, ErrorCode, Timing

try:
    import select
except ImportError:
    import uselect as select


class Chain:
    CONTINUE = 0
    ABORT = 1


class Priority:
    FIRST = 0        # gates that can silence everything
    PARSE = 10       # line -> packet
    VALIDATE = 20    # is the packet well formed?
    PROTOCOL = 30    # lockdown, ids, duplicates, reset, unknown types
    NORMAL = 50      # features (default)
    LAST = 100       # only reached if nothing aborted, e.g. the ACK


# --- time ------------------------------------------------------------------

def now_ms():
    try:
        return time.ticks_ms()               # MicroPython
    except AttributeError:
        return int(time.monotonic() * 1000)  # normal Python


def ms_since(start_ms):
    ticks_diff = getattr(time, "ticks_diff", None)   # copes with the tick counter wrapping
    if ticks_diff:
        return ticks_diff(now_ms(), start_ms)
    return now_ms() - start_ms


# --- sending ---------------------------------------------------------------

_write_line = print


def set_writer(write_line):
    """Send lines somewhere else than the UART (used by the tests)."""
    global _write_line
    _write_line = write_line or print


def send_packet(packet):
    _write_line(json.dumps(packet, separators=(",", ":")))


_last_error_ms = None
_errors_dropped = 0


def send_error(code, message=""):
    global _last_error_ms, _errors_dropped
    if _last_error_ms is not None and ms_since(_last_error_ms) < Timing.ERROR_MIN_INTERVAL_S * 1000:
        _errors_dropped += 1
        return
    packet = {"packet_type": PacketType.ERROR, "error_code": code}
    if message:
        packet["message"] = message
    if _errors_dropped:
        packet["suppressed"] = _errors_dropped
        _errors_dropped = 0
    send_packet(packet)
    _last_error_ms = now_ms()

class Context:

    def __init__(self, line):
        self.line = line         
        self.packet = None        
        self.aborted_by = None    

    def send(self, packet):
        send_packet(packet)

    def send_error(self, code, message=""):
        send_error(code, message)

    def send_ack(self, packet_id):
        send_packet({"packet_type": PacketType.ACK, "packet_id": packet_id})


_handlers = []     


def register_handler(packet_type, handler, priority=Priority.NORMAL):
    _handlers.append((priority, len(_handlers), packet_type, handler))
    _handlers.sort(key=lambda entry: (entry[0], entry[1]))


def reset_router():
    global _last_error_ms, _errors_dropped
    del _handlers[:]
    _last_error_ms = None
    _errors_dropped = 0


def _wanted(packet_type, ctx):
    if packet_type is None:
        return True
    return isinstance(ctx.packet, dict) and ctx.packet.get("packet_type") == packet_type


async def route(ctx):
    for _, _, packet_type, handler in list(_handlers):
        if not _wanted(packet_type, ctx):
            continue
        try:
            result = handler(ctx)
            if hasattr(result, "send"):
                result = await result
        except Exception as error:
            print("Handler", getattr(handler, "__name__", "?"), "failed:", error)
            ctx.aborted_by = handler
            return False
        if result == Chain.ABORT:
            ctx.aborted_by = handler
            return False
    return True


async def handle_line(line):
    line = line.strip()
    if not line:
        return None
    ctx = Context(line)
    await route(ctx)
    return ctx


async def listenForIncomingPackets():
    poller = select.poll()
    poller.register(sys.stdin, select.POLLIN)
    line = ""
    while True:
        while poller.poll(0):
            char = sys.stdin.read(1)
            if not char:
                send_error(ErrorCode.INVALID_JSON, "Input closed")   # protocol.md 8.2
                return
            if char == "\n":
                await handle_line(line)
                line = ""
            else:
                line += char
        await asyncio.sleep(0.01)
