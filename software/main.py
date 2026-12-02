"""Proxy between the ESP (serial) and the web app (app.py, over HTTP)."""
# ESP  <-- serial -->  main.py  <-- HTTP -->  app.py
# Start app.py first, then the Wokwi simulator, then this file.

import json
import threading
import time
import urllib.error
import urllib.request

import constants as const
from packet_handlers import ack_handler, error_handler
from serial_networking import register_handler, run_serial_forever, write_serial, send_decibels

WEB_APP_URL = "http://127.0.0.1:8080"
SERIAL_URL = "rfc2217://localhost:4000"
STATUS_POLL_SECONDS = 0.2   # how often the web app's status is checked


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

# ---------- reads the web app's status ----------

def http_get_status() -> dict | None:
    try:
        with urllib.request.urlopen(WEB_APP_URL + "/api/status", timeout=2) as response:
            return json.loads(response.read())
    except (urllib.error.URLError, ValueError):
        return None


# ---------- ESP -> web app ----------

def on_threshold_update(packet: dict) -> None:
    """The knob was turned."""
    http_post("/api/threshold", {"threshold": int(packet["sound_tresh"])})

# ---------- button handler ----------

def on_trigger_camera(packet: dict) -> None:
    """The button was pressed: start recording if it's off, stop it if it's on."""
    status = http_get_status()
    if status is None:
        return
    if status.get("recording"):
        http_post("/api/record/stop")
        return
    http_post("/api/camera/start")   # recording needs the camera to be on
    http_post("/api/record/start")


# ---------- web app -> ESP ----------

def forward_status_to_esp() -> None:
    """Watch the web app and tell the ESP whenever recording starts or stops."""
    last_recording = None
    while True:
        status = http_get_status()
        if status is None:
            time.sleep(1)   # web app not running (yet)
            continue

        recording = bool(status.get("recording"))
        if recording != last_recording:
            last_recording = recording
            print("Sending recording state to ESP:", recording) # for quick debug
            write_serial({
                "packet_type": const.PacketType.EVENT,
                "event_type": const.EventType.RECORDING,
                "state": int(const.State.ON if recording else const.State.OFF),
            })

        volume_percent = status.get("volume", 0)        # 0-100, as on the web page
        send_decibels(volume_percent * 0.6 - 60)        # -> dBFS: 0 % = -60, 100 % = 0

        time.sleep(STATUS_POLL_SECONDS)


# ---------- start ----------

def main() -> None:
    error_handler.register()
    ack_handler.register()
    register_handler(const.PacketType.SOUND_THRESHOLD_UPDATE, on_threshold_update)
    register_handler(const.PacketType.TRIGGER_CAMERA, on_trigger_camera)

    threading.Thread(target=forward_status_to_esp, daemon=True).start()
    run_serial_forever(SERIAL_URL)   # runs forever: reads/sends packets and heartbeats


if __name__ == "__main__":
    main()