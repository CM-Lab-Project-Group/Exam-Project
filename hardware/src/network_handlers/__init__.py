from networking import Priority, register_handler
from protocol_constants import PacketType

from . import decibles_handler, handle_trigger_camera, heartbeat_handler, event_handler

def register_handlers():
    register_handler(
        packet_type=PacketType.HEARTBEAT,
        handler=heartbeat_handler.handle_heartbeat,
        priority=Priority.NORMAL
    )

    register_handler(
        packet_type=PacketType.TRIGGER_CAMERA,
        handler=handle_trigger_camera.handle_trigger_camera,
        priority=Priority.NORMAL
    )

    register_handler(
        packet_type=PacketType.EVENT,
        handler=event_handler.handle_event,
        priority=Priority.NORMAL
    )

    register_handler(
        packet_type=PacketType.DECIBLES_UPDATE,
        handler=decibles_handler.handle_update_decibles,
        priority=Priority.NORMAL,
    )