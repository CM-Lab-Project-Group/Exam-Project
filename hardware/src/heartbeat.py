from networking import register_handler, PacketType


async def _handle_heartbeat(packet):
    return {
        "packet_type": PacketType.HEARTBEAT_RESPONSE,
        "packet_id": (packet["packet_id"] + 1) % 65536,
        "severity": 0,
    }


def register_heartbeat():
    register_handler(PacketType.HEARTBEAT, _handle_heartbeat)
