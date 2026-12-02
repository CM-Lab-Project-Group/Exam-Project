import camera_indicator
from networking import Context, Chain


def handle_trigger_camera(ctx: Context):
    if ctx.packet is None:
        raise Exception()
    
    camera_indicator.on()  # TODO: There is no way to turn it off (trigger camera has no additional keys)

    return Chain.CONTINUE