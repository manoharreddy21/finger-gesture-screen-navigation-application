from __future__ import annotations

import logging
import platform

try:
    import pyautogui
except ImportError:  # pragma: no cover - dependency guard
    pyautogui = None


class KeyboardController:
    def __init__(self) -> None:
        self.system = platform.system().lower()

    @property
    def available(self) -> bool:
        return pyautogui is not None

    def execute(self, action: str) -> None:
        if not pyautogui:
            return
        try:
            getattr(self, action)()
        except AttributeError:
            logging.info("No keyboard action named %s", action)
        except Exception:
            logging.exception("Keyboard action failed: %s", action)

    def next_window(self) -> None:
        self._hotkey("command" if self.system == "darwin" else "alt", "tab")

    def previous_window(self) -> None:
        if self.system == "darwin":
            self._hotkey("command", "shift", "tab")
        else:
            self._hotkey("alt", "shift", "tab")

    def maximize_window(self) -> None:
        if self.system == "darwin":
            self._hotkey("ctrl", "command", "f")
        elif self.system == "windows":
            self._hotkey("win", "up")
        else:
            self._hotkey("alt", "f10")

    def minimize_window(self) -> None:
        if self.system == "darwin":
            self._hotkey("command", "m")
        elif self.system == "windows":
            self._hotkey("win", "down")
        else:
            self._hotkey("alt", "f9")

    def previous_desktop(self) -> None:
        if self.system == "darwin":
            self._hotkey("ctrl", "left")
        elif self.system == "windows":
            self._hotkey("ctrl", "win", "left")
        else:
            self._hotkey("ctrl", "alt", "left")

    def next_desktop(self) -> None:
        if self.system == "darwin":
            self._hotkey("ctrl", "right")
        elif self.system == "windows":
            self._hotkey("ctrl", "win", "right")
        else:
            self._hotkey("ctrl", "alt", "right")

    def next_tab(self) -> None:
        self._hotkey("command" if self.system == "darwin" else "ctrl", "tab")

    def previous_tab(self) -> None:
        self._hotkey("command" if self.system == "darwin" else "ctrl", "shift", "tab")

    def new_tab(self) -> None:
        self._hotkey("command" if self.system == "darwin" else "ctrl", "t")

    def close_tab(self) -> None:
        self._hotkey("command" if self.system == "darwin" else "ctrl", "w")

    def play_pause(self) -> None:
        pyautogui.press("playpause")

    def volume_up(self) -> None:
        pyautogui.press("volumeup")

    def volume_down(self) -> None:
        pyautogui.press("volumedown")

    def next_track(self) -> None:
        pyautogui.press("nexttrack")

    def previous_track(self) -> None:
        pyautogui.press("prevtrack")

    def next_slide(self) -> None:
        pyautogui.press("right")

    def previous_slide(self) -> None:
        pyautogui.press("left")

    def zoom_in(self) -> None:
        self._hotkey("command" if self.system == "darwin" else "ctrl", "+")

    def zoom_out(self) -> None:
        self._hotkey("command" if self.system == "darwin" else "ctrl", "-")

    def _hotkey(self, *keys: str) -> None:
        pyautogui.hotkey(*keys)
