import link
from networking import register_handler, Chain
from protocol_constants import PacketType, Severity, next_id


def _answer_heartbeat(ctx):
    
    ctx.send({
        "packet_type": PacketType.HEARTBEAT_RESPONSE,
        "packet_id": next_id(ctx.packet["packet_id"]),
        "severity": link.severity,
    })
    if link.severity >= Severity.EMERGENCY:
        link.enter_emergency("Severity 100 reported")
    return Chain.ABORT


def register_heartbeat():
    register_handler(PacketType.HEARTBEAT, _answer_heartbeat)
