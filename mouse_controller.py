from __future__ import annotations

import logging
from dataclasses import dataclass

try:
    import pyautogui
except ImportError:  # pragma: no cover - dependency guard
    pyautogui = None


@dataclass
class MouseConfig:
    sensitivity: float = 1.25
    smoothing: float = 0.35


class MouseController:
    def __init__(self, config: MouseConfig | None = None) -> None:
        self.config = config or MouseConfig()
        self.smoothed_x: float | None = None
        self.smoothed_y: float | None = None
        self.dragging = False
        if pyautogui:
            pyautogui.FAILSAFE = True

    @property
    def available(self) -> bool:
        return pyautogui is not None

    def move_cursor(self, normalized_position: tuple[float, float]) -> None:
        if not pyautogui:
            return
        screen_w, screen_h = pyautogui.size()
        x = max(0, min(1, normalized_position[0])) * screen_w
        y = max(0, min(1, normalized_position[1])) * screen_h
        center_x, center_y = screen_w / 2, screen_h / 2
        x = center_x + (x - center_x) * self.config.sensitivity
        y = center_y + (y - center_y) * self.config.sensitivity

        if self.smoothed_x is None or self.smoothed_y is None:
            self.smoothed_x, self.smoothed_y = x, y
        else:
            alpha = max(0.05, min(0.95, self.config.smoothing))
            self.smoothed_x = self.smoothed_x + (x - self.smoothed_x) * alpha
            self.smoothed_y = self.smoothed_y + (y - self.smoothed_y) * alpha

        try:
            pyautogui.moveTo(self.smoothed_x, self.smoothed_y, duration=0)
        except Exception:
            logging.exception("Cursor movement failed")

    def left_click(self) -> None:
        self._click("left")

    def right_click(self) -> None:
        self._click("right")

    def double_click(self) -> None:
        if pyautogui:
            # Use the operating system's normal primary-button double-click so
            # links, files, and controls behave exactly as they do with a mouse.
            pyautogui.doubleClick(button="left", interval=0.12)

    def scroll_up(self) -> None:
        if pyautogui:
            pyautogui.scroll(5)

    def scroll_down(self) -> None:
        if pyautogui:
            pyautogui.scroll(-5)

    def start_drag(self) -> None:
        if pyautogui and not self.dragging:
            pyautogui.mouseDown()
            self.dragging = True

    def stop_drag(self) -> None:
        if pyautogui and self.dragging:
            pyautogui.mouseUp()
            self.dragging = False

    def _click(self, button: str) -> None:
        if pyautogui:
            pyautogui.click(button=button)
