import asyncio
import networking
import protocol_handlers
import heartbeat
import link
import buzzer
import camera_indicator
import button
import sensitivity
import network_handlers
from hardware_polling import poll_hardware


async def main():
    print("Listening")

    # Outputs. They are switched off in lockdown/emergency and back on after a RESET.
    buzzer.setup()
    camera_indicator.setup()
    button.setup()
    sensitivity.setup()
    link.on_safe_state(buzzer.stop)
    link.on_safe_state(camera_indicator.stop)
    link.on_resume(buzzer.setup)
    link.on_resume(camera_indicator.setup)

    # Handlers only get registered here. Nothing runs until a packet arrives.
    protocol_handlers.register_protocol_handlers()
    network_handlers.register_handlers()

    asyncio.create_task(networking.listenForIncomingPackets())  # reads lines and routes them
    asyncio.create_task(link.run())                             # timers: retries, lockdown, emergency

    while True:
        poll_hardware()
        await asyncio.sleep(5)

asyncio.run(main())
