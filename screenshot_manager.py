from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from settings import ASSETS_DIR, ensure_directories

try:
    import pyautogui
except ImportError:  # pragma: no cover - dependency guard
    pyautogui = None


class ScreenshotManager:
    def __init__(self, output_dir: Path | None = None) -> None:
        ensure_directories()
        self.output_dir = output_dir or (ASSETS_DIR / "screenshots")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def capture(self) -> Path | None:
        if not pyautogui:
            logging.warning("pyautogui is required for screenshots")
            return None
        filename = f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        path = self.output_dir / filename
        try:
            image = pyautogui.screenshot()
            image.save(path)
            return path
        except Exception:
            logging.exception("Screenshot capture failed")
            return None
