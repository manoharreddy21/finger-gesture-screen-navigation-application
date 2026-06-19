from __future__ import annotations

import logging
import platform
import subprocess
import threading

try:
    import pyttsx3
except ImportError:  # pragma: no cover - dependency guard
    pyttsx3 = None


class VoiceFeedback:
    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.system = platform.system().lower()
        self.engine = None
        if pyttsx3:
            try:
                self.engine = pyttsx3.init()
                self.engine.setProperty("rate", 175)
            except Exception:
                logging.exception("Text-to-speech engine failed to initialize")

    def say(self, message: str) -> None:
        if not self.enabled:
            return
        threading.Thread(target=self._say_sync, args=(message,), daemon=True).start()

    def _say_sync(self, message: str) -> None:
        try:
            if self.engine:
                self.engine.say(message)
                self.engine.runAndWait()
            elif self.system == "darwin":
                subprocess.Popen(["say", message])
            else:
                logging.info("Voice feedback: %s", message)
        except Exception:
            logging.exception("Voice feedback failed")
