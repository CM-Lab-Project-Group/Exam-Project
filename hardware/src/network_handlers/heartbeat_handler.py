from networking import Chain, Context
from protocol_constants import PacketType, Severity, next_id
import link

def handle_heartbeat(ctx: Context):
    if ctx.packet is None:
        raise Exception()

    ctx.send({
        "packet_type": PacketType.HEARTBEAT_RESPONSE,
        "packet_id": next_id(ctx.packet["packet_id"]),
        "severity": link.severity
    })

    if link.severity >= Severity.EMERGENCY:
        link.enter_emergency("Severity 100 has been reported")

    return Chain.ABORT