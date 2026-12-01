import serial
import inspect
import json
import asyncio
from typing import Any, Callable, Awaitable
import constants as const

class PacketEnvelope:
    data: bytes
    _packet_id: int | None
    _packet_type: const.PacketType

    def __init__(self, *, packet_type: const.PacketType, packet_id: int | None, data: bytes) -> None:
        self.data = data
        self._packet_id = packet_id
        self._packet_type = packet_type

Handler = Callable[[dict[str, Any]], None | Awaitable[None]]
__HANDLERS: dict[const.PacketType, Handler] = {}

__send_queue: asyncio.Queue[PacketEnvelope] = asyncio.Queue()

current_packet_id: int = 0


def register_handler(packet_type: const.PacketType, handler: Handler):
    print(f"Registered handler for packet type: {packet_type}")
    __HANDLERS[packet_type] = handler


async def _handle_receive(text: str):
    try:
        payload: dict[str, Any] = json.loads(text)
    except ValueError as e:
        print(e)
        return

    packet_id: int | None = payload.get("packet_id", None)
    packet_type: const.PacketType | None = payload.get("packet_type", None)

    if not packet_type or not packet_id:
        return

    print(f"Received packet of type {const.name_of(const.PacketType, packet_type)} with id {packet_id}")

    await _call_correct_handler(packet_type, payload)


async def _call_correct_handler(packet_type: const.PacketType, payload: dict[str, Any]):
    handler = __HANDLERS.get(packet_type, None)
    if not handler:
        return
    result = handler(payload)
    if inspect.isawaitable(result):
        await result


async def _handle_line(line: bytes):
    if not line: return
    text = line.decode(errors="replace").strip()
    if not text: return
    await _handle_receive(text)


def write_serial(payload: dict):
    """Writes a packet of data to serial (to be recieved by the esp32)

    Args:
        payload (dict): _description_
    """
    packet_type: const.PacketType | None = payload.get("packet_type")
    if not packet_type:
        raise ValueError("Packet does not include a packet_type, which is required")
    data = json.dumps(payload)
    next_id = const.next_id(current_packet_id)
    if packet_type in [
        const.PacketType.ERROR,
        const.PacketType.DECIBLES_UPDATE
    ]:
        next_id = None

    sendoff = data + "\n"
    print(f"Queueing {data}")

    __send_queue.put_nowait(PacketEnvelope(
        packet_type=packet_type,
        packet_id=next_id,
        data=sendoff.encode(),
    ))


async def _read_loop(s: serial.Serial):
    while True:
        line = await asyncio.to_thread(s.readline)
        if not line:
            continue
        print(f"Received: {line!r}")
        await _handle_line(line)

async def _write_loop(s: serial.Serial):
    while True:
        envelope = await __send_queue.get()
        print(f"Sending: {envelope.data.decode(errors="replace").strip()}")
        await asyncio.to_thread(s.write, envelope.data)
        __send_queue.task_done()

async def run_serial(serial_url: str = "rfc2217://localhost:4000"):
    print(f"Connecting to {serial_url}")
    s = await asyncio.to_thread(serial.serial_for_url, serial_url, timeout=.1)

    read_task = asyncio.create_task(_read_loop(s))
    write_task = asyncio.create_task(_write_loop(s))

    try:
        await asyncio.gather(read_task, write_task)
    except asyncio.CancelledError:
        pass
    finally:
        read_task.cancel()
        write_task.cancel()
        await asyncio.gather(read_task, write_task, return_exceptions=True)
        await asyncio.to_thread(s.close)