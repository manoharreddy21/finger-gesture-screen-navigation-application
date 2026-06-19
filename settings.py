from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATABASE_DIR = BASE_DIR / "database"
MODELS_DIR = BASE_DIR / "models"
ASSETS_DIR = BASE_DIR / "assets"
LOGS_DIR = BASE_DIR / "logs"

DATABASE_PATH = DATABASE_DIR / "gestures.db"
MODEL_PATH = MODELS_DIR / "gesture_model.pkl"
LOG_PATH = LOGS_DIR / "gestureos.log"


@dataclass
class RuntimeSettings:
    sensitivity: float = 1.25
    smoothing: float = 0.35
    confidence_threshold: float = 0.72
    confirmation_delay_ms: int = 260
    safe_mode: bool = True
    active_profile: str = "Default"
    voice_feedback: bool = True
    camera_index: int = 0
    one_hand_mode: bool = False


DEFAULT_ACTIONS = {
    "pinch_left": "left_click",
    "pinch_right": "right_click",
    "double_pinch": "double_click",
    "pinch_hold": "drag",
    "pinch_release": "drop",
    "two_fingers_up": "scroll_up",
    "two_fingers_down": "scroll_down",
    "swipe_left": "previous_window",
    "swipe_right": "next_window",
    "swipe_up": "maximize_window",
    "swipe_down": "minimize_window",
    "three_swipe_left": "previous_desktop",
    "three_swipe_right": "next_desktop",
    "open_palm": "new_tab",
    "fist": "close_tab",
    "open_hand": "play_pause",
    "thumb_up": "volume_up",
    "thumb_down": "volume_down",
    "victory": "next_track",
    "rock": "previous_track",
    "three_finger_pinch": "screenshot",
    "pinch_out": "zoom_in",
    "pinch_in": "zoom_out",
}


def ensure_directories() -> None:
    for path in (DATABASE_DIR, MODELS_DIR, ASSETS_DIR, LOGS_DIR):
        path.mkdir(parents=True, exist_ok=True)
