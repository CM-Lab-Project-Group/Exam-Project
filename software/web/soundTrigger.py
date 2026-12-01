import threading
import time

DEFAULT_THRESHOLD = 40  # volume (0-100) that counts as "sound"
QUIET_SECONDS = 3.0     # stop recording after this long without sound


class SoundTrigger:
    def __init__(self, camera, audio) -> None:
        self._camera = camera
        self._audio = audio
        self._last_sound_s = 0.0
        self._active = False
        self.threshold = DEFAULT_THRESHOLD

    @property
    def active(self) -> bool:
        """True while the trigger is recording because it heard sound."""
        return self._active

    def set_threshold(self, value: int) -> None:
        self.threshold = max(0, min(100, value))

    def start(self) -> None:
        """Start listening in a background thread."""
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self) -> None:
        while True:
            self._check()
            time.sleep(0.1)

    def _check(self) -> None:
        now = time.monotonic()

        if self._audio.volume_percent >= self.threshold:
            self._last_sound_s = now
            self._active = True
            self._camera.start_camera()      # does nothing if already on
            self._camera.start_recording()   # does nothing if already recording
            return

        if now - self._last_sound_s >= QUIET_SECONDS:
            self._active = False
            self._camera.stop_recording()    # does nothing if not recording