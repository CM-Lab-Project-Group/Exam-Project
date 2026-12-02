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
        """True while a recording started by the trigger is running."""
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

        # our recording was stopped with the button: forget it
        if self._active and not self._camera.is_recording:
            self._active = False

        if self._audio.volume_percent >= self.threshold:
            self._last_sound_s = now
            self._start_recording()
            return

        # only stop recordings the trigger started, never ones started with the button
        if self._active and now - self._last_sound_s >= QUIET_SECONDS:
            self._active = False
            self._camera.stop_recording()

    def _start_recording(self) -> None:
        if self._camera.is_recording:
            return  # already recording (ours, or started with the button)
        self._camera.start_camera()
        self._camera.start_recording()
        self._active = True