import indicator
from networking import Chain, Context

def handle_update_decibles(ctx: Context):
    if ctx.packet is None:
        raise Exception()
    
    new_decibles: int = ctx.packet["decibles"]
    indicator.update_leds(
        indicator.from_dbfs(new_decibles)
    )

    return Chain.CONTINUE