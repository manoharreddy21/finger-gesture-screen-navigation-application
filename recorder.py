from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from settings import ASSETS_DIR, ensure_directories

try:
    import cv2
except ImportError:  # pragma: no cover - dependency guard
    cv2 = None


class ScreenRecorder:
    def __init__(self, output_dir: Path | None = None, fps: int = 20) -> None:
        ensure_directories()
        self.output_dir = output_dir or (ASSETS_DIR / "recordings")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.fps = fps
        self.writer: Any = None
        self.path: Path | None = None

    @property
    def recording(self) -> bool:
        return self.writer is not None

    def start(self, frame_size: tuple[int, int]) -> Path | None:
        if cv2 is None:
            logging.warning("opencv-python is required for recording")
            return None
        if self.recording:
            return self.path
        self.path = self.output_dir / f"recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self.writer = cv2.VideoWriter(str(self.path), fourcc, self.fps, frame_size)
        return self.path

    def write(self, frame: Any) -> None:
        if self.writer is not None:
            self.writer.write(frame)

    def stop(self) -> Path | None:
        path = self.path
        if self.writer is not None:
            self.writer.release()
        self.writer = None
        self.path = None
        return path
