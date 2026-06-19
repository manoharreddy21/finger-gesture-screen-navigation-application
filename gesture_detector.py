from __future__ import annotations

import logging
import math
import platform
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from settings import MODEL_PATH

try:
    import cv2
except ImportError:  # pragma: no cover - dependency guard
    cv2 = None

try:
    import mediapipe as mp
except ImportError:  # pragma: no cover - dependency guard
    mp = None

try:
    import joblib
except ImportError:  # pragma: no cover - dependency guard
    joblib = None


@dataclass
class GestureEvent:
    name: str
    confidence: float
    landmarks: list[tuple[float, float, float]]
    handedness: str = "Unknown"
    position: tuple[float, float] | None = None


class GestureDetector:
    def __init__(self, camera_index: int = 0, confidence_threshold: float = 0.72) -> None:
        self.camera_index = camera_index
        self.confidence_threshold = confidence_threshold
        self.cap: Any = None
        self.last_frame_time = time.perf_counter()
        self.fps = 0.0
        self.previous_center: tuple[float, float] | None = None
        self.previous_swipe_time = 0.0
        self.previous_pinch_time = 0.0
        self.pinch_active = False
        self.pinch_started_at = 0.0
        self.pinch_hold_active = False
        self.pinch_tap_consumed = False
        self.pending_pinch: tuple[float, tuple[float, float]] | None = None
        self.double_tap_window = 0.42
        self.pinch_hold_delay = 0.55
        self.read_failures = 0
        self.model = self._load_model()

        if mp:
            self.mp_hands = mp.solutions.hands
            self.hands = self.mp_hands.Hands(
                max_num_hands=1,
                min_detection_confidence=0.65,
                min_tracking_confidence=0.65,
            )
            self.drawer = mp.solutions.drawing_utils
        else:
            self.mp_hands = None
            self.hands = None
            self.drawer = None

    @property
    def available(self) -> bool:
        return cv2 is not None and mp is not None

    def open(self) -> None:
        if not self.available:
            missing = []
            if cv2 is None:
                missing.append("opencv-python")
            if mp is None:
                missing.append("mediapipe")
            raise RuntimeError(f"Missing dependencies: {', '.join(missing)}")
        backend = cv2.CAP_AVFOUNDATION if platform.system().lower() == "darwin" else cv2.CAP_ANY
        self.cap = cv2.VideoCapture(self.camera_index, backend)
        if not self.cap.isOpened():
            raise RuntimeError(f"Could not open webcam index {self.camera_index}")
        self.read_failures = 0

    def close(self) -> None:
        if self.cap is not None:
            self.cap.release()
            self.cap = None

    def read(self) -> tuple[Any, GestureEvent | None, float]:
        if self.cap is None:
            self.open()
        frame = None
        ok = False
        for _ in range(5):
            ok, frame = self.cap.read()
            if ok and frame is not None:
                break
            time.sleep(0.03)
        if not ok or frame is None:
            self.read_failures += 1
            if self.read_failures % 5 == 0:
                self.close()
            raise RuntimeError(f"Webcam frame could not be read ({self.read_failures} consecutive failures)")
        self.read_failures = 0

        frame = cv2.flip(frame, 1)
        now = time.perf_counter()
        delta = max(now - self.last_frame_time, 1e-6)
        self.fps = (self.fps * 0.85) + ((1.0 / delta) * 0.15)
        self.last_frame_time = now

        event = self.detect(frame)
        return frame, event, self.fps

    def detect(self, frame: Any) -> GestureEvent | None:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.hands.process(rgb)
        if not results.multi_hand_landmarks:
            self.previous_center = None
            self._finish_pinch(time.perf_counter())
            return None

        hand_landmarks = results.multi_hand_landmarks[0]
        handedness = "Unknown"
        if results.multi_handedness:
            handedness = results.multi_handedness[0].classification[0].label

        self.drawer.draw_landmarks(frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)
        landmarks = [(lm.x, lm.y, lm.z) for lm in hand_landmarks.landmark]
        features = self.extract_features(landmarks)

        model_event = self._predict_custom(features, landmarks, handedness)
        rule_event = self._rule_based_event(landmarks, handedness)
        return model_event if model_event and model_event.confidence >= self.confidence_threshold else rule_event

    def extract_features(self, landmarks: list[tuple[float, float, float]]) -> list[float]:
        wrist = landmarks[0]
        normalized: list[float] = []
        scale = self._distance(landmarks[0], landmarks[9]) or 1.0
        for x, y, z in landmarks:
            normalized.extend([(x - wrist[0]) / scale, (y - wrist[1]) / scale, (z - wrist[2]) / scale])
        return normalized

    def train_custom_model(self, features: list[list[float]], labels: list[str], output_path: Path = MODEL_PATH) -> bool:
        if joblib is None:
            logging.warning("scikit-learn and joblib are required for custom gesture training")
            return False
        try:
            from sklearn.ensemble import RandomForestClassifier
        except ImportError:
            logging.warning("scikit-learn is required for custom gesture training")
            return False
        if len(set(labels)) < 2 or len(labels) < 6:
            logging.warning("Need at least two gestures and six samples to train")
            return False
        model = RandomForestClassifier(n_estimators=160, random_state=42, class_weight="balanced")
        model.fit(features, labels)
        joblib.dump(model, output_path)
        self.model = model
        return True

    def _load_model(self) -> Any:
        if joblib is None or not MODEL_PATH.exists():
            return None
        try:
            return joblib.load(MODEL_PATH)
        except Exception:
            logging.exception("Could not load gesture model")
            return None

    def _predict_custom(
        self, features: list[float], landmarks: list[tuple[float, float, float]], handedness: str
    ) -> GestureEvent | None:
        if self.model is None:
            return None
        try:
            probs = self.model.predict_proba([features])[0]
            best_idx = int(max(range(len(probs)), key=lambda idx: probs[idx]))
            return GestureEvent(
                name=str(self.model.classes_[best_idx]),
                confidence=float(probs[best_idx]),
                landmarks=landmarks,
                handedness=handedness,
                position=(landmarks[8][0], landmarks[8][1]),
            )
        except Exception:
            logging.exception("Custom gesture prediction failed")
            return None

    def _rule_based_event(self, landmarks: list[tuple[float, float, float]], handedness: str) -> GestureEvent | None:
        fingers = self._extended_fingers(landmarks)
        center = self._palm_center(landmarks)
        swipe = self._detect_swipe(center, fingers)
        if swipe:
            return GestureEvent(swipe, 0.82, landmarks, handedness, center)

        thumb_index = self._distance(landmarks[4], landmarks[8])
        thumb_middle = self._distance(landmarks[4], landmarks[12])
        pinch_threshold = 0.045
        now = time.perf_counter()
        index_position = (landmarks[8][0], landmarks[8][1])

        if thumb_index < pinch_threshold:
            if not self.pinch_active:
                self.pinch_active = True
                self.pinch_started_at = now
                self.pinch_hold_active = False
                self.pinch_tap_consumed = False

                if self.pending_pinch and now - self.pending_pinch[0] <= self.double_tap_window:
                    self.pending_pinch = None
                    self.pinch_tap_consumed = True
                    return GestureEvent("double_pinch", 0.92, landmarks, handedness, index_position)

                # Wait for either a release or a second tap. This prevents the
                # first tap plus a doubleClick() call from becoming three clicks.
                return GestureEvent("pinch_pending", 0.9, landmarks, handedness, index_position)

            if not self.pinch_hold_active and now - self.pinch_started_at >= self.pinch_hold_delay:
                self.pinch_hold_active = True
                self.pinch_tap_consumed = True
                self.pending_pinch = None
                return GestureEvent("pinch_hold", 0.9, landmarks, handedness, index_position)

            name = "pinch_hold" if self.pinch_hold_active else "pinch_pending"
            return GestureEvent(name, 0.9, landmarks, handedness, index_position)

        if self.pinch_active:
            was_hold = self.pinch_hold_active
            self._finish_pinch(now, index_position)
            if was_hold:
                return GestureEvent("pinch_release", 0.88, landmarks, handedness, index_position)

        if self.pending_pinch and now - self.pending_pinch[0] > self.double_tap_window:
            _, position = self.pending_pinch
            self.pending_pinch = None
            return GestureEvent("pinch_left", 0.9, landmarks, handedness, position)

        if thumb_middle < pinch_threshold:
            return GestureEvent("pinch_right", 0.87, landmarks, handedness, (landmarks[12][0], landmarks[12][1]))

        if fingers == [False, True, True, False, False]:
            return GestureEvent("two_fingers_up", 0.82, landmarks, handedness, (landmarks[8][0], landmarks[8][1]))
        if fingers == [False, False, False, False, False]:
            return GestureEvent("fist", 0.84, landmarks, handedness, center)
        if fingers == [True, True, True, True, True]:
            return GestureEvent("open_palm", 0.82, landmarks, handedness, center)
        if fingers == [False, True, True, False, False]:
            return GestureEvent("victory", 0.8, landmarks, handedness, center)
        if fingers == [True, True, False, False, True]:
            return GestureEvent("rock", 0.8, landmarks, handedness, center)

        if self._thumb_vertical(landmarks) == "up":
            return GestureEvent("thumb_up", 0.78, landmarks, handedness, center)
        if self._thumb_vertical(landmarks) == "down":
            return GestureEvent("thumb_down", 0.78, landmarks, handedness, center)

        return GestureEvent("cursor_move", 0.75, landmarks, handedness, (landmarks[8][0], landmarks[8][1]))

    def _finish_pinch(
        self, now: float, position: tuple[float, float] | None = None
    ) -> None:
        if not self.pinch_active:
            return
        if not self.pinch_hold_active and not self.pinch_tap_consumed and position is not None:
            self.pending_pinch = (now, position)
            self.previous_pinch_time = now
        self.pinch_active = False
        self.pinch_started_at = 0.0
        self.pinch_hold_active = False
        self.pinch_tap_consumed = False

    def _detect_swipe(self, center: tuple[float, float], fingers: list[bool]) -> str | None:
        now = time.perf_counter()
        if self.previous_center is None:
            self.previous_center = center
            return None
        dx = center[0] - self.previous_center[0]
        dy = center[1] - self.previous_center[1]
        self.previous_center = center
        if now - self.previous_swipe_time < 0.75:
            return None
        three_fingers = fingers[1] and fingers[2] and fingers[3]
        if abs(dx) > 0.12 and abs(dx) > abs(dy):
            self.previous_swipe_time = now
            if three_fingers:
                return "three_swipe_right" if dx > 0 else "three_swipe_left"
            return "swipe_right" if dx > 0 else "swipe_left"
        if abs(dy) > 0.11 and abs(dy) > abs(dx):
            self.previous_swipe_time = now
            return "swipe_down" if dy > 0 else "swipe_up"
        return None

    def _extended_fingers(self, landmarks: list[tuple[float, float, float]]) -> list[bool]:
        thumb = abs(landmarks[4][0] - landmarks[2][0]) > 0.055
        index = landmarks[8][1] < landmarks[6][1]
        middle = landmarks[12][1] < landmarks[10][1]
        ring = landmarks[16][1] < landmarks[14][1]
        pinky = landmarks[20][1] < landmarks[18][1]
        return [thumb, index, middle, ring, pinky]

    def _thumb_vertical(self, landmarks: list[tuple[float, float, float]]) -> str | None:
        fingers = self._extended_fingers(landmarks)
        if not fingers[0] or any(fingers[1:]):
            return None
        if landmarks[4][1] < landmarks[2][1] - 0.06:
            return "up"
        if landmarks[4][1] > landmarks[2][1] + 0.06:
            return "down"
        return None

    def _palm_center(self, landmarks: list[tuple[float, float, float]]) -> tuple[float, float]:
        xs = [landmarks[i][0] for i in (0, 5, 9, 13, 17)]
        ys = [landmarks[i][1] for i in (0, 5, 9, 13, 17)]
        return sum(xs) / len(xs), sum(ys) / len(ys)

    def _distance(self, a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
        return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)
