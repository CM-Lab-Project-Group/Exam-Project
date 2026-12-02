"""Proxy between the ESP (serial) and the web app (app.py, over HTTP)."""
# ESP  <-- serial -->  main.py  <-- HTTP -->  app.py
# Start app.py first, then the Wokwi simulator, then this file.

import json
import urllib.error
import urllib.request

import constants as const
from packet_handlers import ack_handler, error_handler
from serial_networking import register_handler, run_serial_forever

WEB_APP_URL = "http://127.0.0.1:8080"
SERIAL_URL = "rfc2217://localhost:4000"


# ---------- talking to the web app ----------

def http_post(path: str, data: dict | None = None) -> None:
    body = json.dumps(data or {}).encode("utf-8")
    request = urllib.request.Request(
        WEB_APP_URL + path, data=body, method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(request, timeout=2).close()
    except urllib.error.URLError as error:
        print(f"Web app request {path} failed: {error}")


# ---------- ESP -> web app ----------

def on_threshold_update(packet: dict) -> None:
    """The knob was turned."""
    http_post("/api/threshold", {"threshold": int(packet["sound_tresh"])})


# ---------- start ----------

def main() -> None:
    error_handler.register()
    ack_handler.register()
    register_handler(const.PacketType.SOUND_THRESHOLD_UPDATE, on_threshold_update)

    run_serial_forever(SERIAL_URL)   # runs forever: reads/sends packets and heartbeats


if __name__ == "__main__":
    main()