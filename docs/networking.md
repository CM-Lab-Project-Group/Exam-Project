# Networking documentation


## Abstract

The hardware (esp32) and the server (what runs on the computer) communicate through a serial connection. Wokwi is nice enough to provide us with access to the esp32s serial port by mapping it to an rfc2217 complient networking socket. How nice of them.

## Hardware

On the hardware side, the serial port is mapped directly to stdin/out of the micropython script, meaning one can use `input()` for reading serial and `print()` for writing serial data. While `input()` is very convenient, it doesn't play nicely with the asynchrounous nature of our project. That's why we use `asyncio.StreamReader` to read directly from sys.stdin.
This is perfect for our case, since asyncio.StreamReader can read the input (guess what?) **asynchronously 🥳**.

### Reading Incoming Packets

We use a callback-based message routing. Each message has (as described in the protocol documentation) a field for a `packet_type`.

Every request needs that, every request has that.

When you want to listen for a specific packet_type, you have to create a handler. What does a Handler look like? Take a look at the `Handler` type in `networking.py`:

```py
Callable[[dict], Awaitable[dict | None]]
```

now, this does look scary, but it is actually not that complicated.
all this says is that the handler needs to take one argument, a dictionary, and it can return either nothing (so, just `return`) or a dictionary (so, `return { something: value }`)
However, the function needs to be asyncronous (so, defined with `async def function_name()`)

Then you just call the `register_handler()` function from the networking module.
It takes two arguments: The first one is the packet type you would like to listen to. The second one is the handler we just discussed.

> [!WARNING]
> If a handler gets registered for a packet_type which already has a listener, it will **replace** the existing listener. (This might change, but I couldn't figure out how do deal with the return values so either suggest a way of implementing this or deal with it I guess)

### Sending (writing) Outgoing Packets

> to be continued

## Software (server side)

the software side uses a similar architecture. However, since sys.stdin and sys.stdout are not mapped directly to the serial communication, we have to use a seperate package for serial communication.
I chose `pyserial-asyncio`, because it allows us to use asynchronous code without having to deal with threading ourselves.

### Reading Incoming Packets

For reading incoming packets, one has to register a handler for a specific `packet_type`. Similarily to how the hardware works, only the last registered handler will be called.
Packet type handlers need to have the following signature:

```py
Callable[[dict[str, Any]], None | Awaitable[None]]
```

again, this looks scarier than it is. The `[dict[str, Any]]` part of the signature denotes the parameters that the handling function takes. In this case, it will be a dictionary with strings as keys and anything as the values. (The value will very likely be either a number or a string, but could be anything)

The `None | Awaitable[None]` part is what the function returns. In both cases, it returns `None` (nothing), but the type `Awaitable[None]` notes that the function MAY be defined as `async def`, the `None` also allows for plain `def` functions (non-asynchronous)

The
```py
def register_handler(packet_type: str, handler: Handler)
```
works the same as it does on the hardware side. You call it with the packet_type you want to listen for and the handler you want to be called when that packet type arrives.

> [!WARNING]
> If a handler gets registered for a packet_type which already has a listener, it will **replace** the existing listener. (This might change, but I couldn't figure out how do deal with the return values so either suggest a way of implementing this or deal with it I guess)

### Sending (writing) Outgoing Packets

for sending packets on the software side, a queue structure is employed. This ensures that packets will be sent in the exact same order they have been recieved in.
To send a packet to the esp, call `write_serial(payload: dict)` from `serial_networking.py`. Pass the payload you want to send as it's first argument.
A loop running as a background task will pick it up from the queue and put it onto the wire (as an encoded JSON string)
