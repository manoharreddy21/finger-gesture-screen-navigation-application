from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from app_launcher import AppLauncher
from database_manager import DatabaseManager
from gesture_detector import GestureDetector, GestureEvent
from keyboard_controller import KeyboardController
from mouse_controller import MouseConfig, MouseController
from recorder import ScreenRecorder
from screenshot_manager import ScreenshotManager
from settings import RuntimeSettings
from voice_feedback import VoiceFeedback

try:
    import customtkinter as ctk
except ImportError:  # pragma: no cover - dependency guard
    ctk = None

try:
    import tkinter as tk
    from tkinter import ttk
except ImportError:  # pragma: no cover - dependency guard
    tk = None
    ttk = None

try:
    import cv2
except ImportError:  # pragma: no cover - dependency guard
    cv2 = None

try:
    from PIL import Image, ImageTk
except ImportError:  # pragma: no cover - dependency guard
    Image = None
    ImageTk = None

try:
    import psutil
except ImportError:  # pragma: no cover - dependency guard
    psutil = None


class ActionRouter:
    def __init__(
        self,
        db: DatabaseManager,
        settings: RuntimeSettings,
        mouse: MouseController,
        keyboard: KeyboardController,
        launcher: AppLauncher,
        voice: VoiceFeedback,
        screenshots: ScreenshotManager,
        recorder: ScreenRecorder,
    ) -> None:
        self.db = db
        self.settings = settings
        self.mouse = mouse
        self.keyboard = keyboard
        self.launcher = launcher
        self.voice = voice
        self.screenshots = screenshots
        self.recorder = recorder
        self.actions = db.load_profile_actions(settings.active_profile)
        self.last_action_at: dict[str, float] = {}

    def route(self, event: GestureEvent, frame: Any | None = None) -> str | None:
        if event.name == "cursor_move" and event.position:
            self.mouse.move_cursor(event.position)
            return None

        action = self.actions.get(event.name)
        if not action:
            return None
        if event.confidence < self.settings.confidence_threshold:
            return None

        now = time.perf_counter()
        delay = self.settings.confirmation_delay_ms / 1000
        last = self.last_action_at.get(action, 0)
        if action not in {"drag", "drop"} and now - last < delay:
            return None
        self.last_action_at[action] = now

        if self.settings.safe_mode and action in {"close_tab", "minimize_window"}:
            delay *= 1.8
            if now - last < delay:
                return None

        self._execute(action, frame)
        self.db.add_history(event.name, action, event.confidence)
        return action

    def _execute(self, action: str, frame: Any | None) -> None:
        mouse_actions = {
            "left_click": self.mouse.left_click,
            "right_click": self.mouse.right_click,
            "double_click": self.mouse.double_click,
            "scroll_up": self.mouse.scroll_up,
            "scroll_down": self.mouse.scroll_down,
            "drag": self.mouse.start_drag,
            "drop": self.mouse.stop_drag,
        }
        if action in mouse_actions:
            mouse_actions[action]()
        elif action == "screenshot":
            path = self.screenshots.capture()
            self.voice.say("Screenshot taken" if path else "Screenshot failed")
            return
        elif action == "start_recording" and frame is not None:
            height, width = frame.shape[:2]
            self.recorder.start((width, height))
        elif action == "stop_recording":
            self.recorder.stop()
        elif action.startswith("launch_"):
            self.launcher.launch(action.replace("launch_", "", 1))
        else:
            self.keyboard.execute(action)
        spoken = action.replace("_", " ").title()
        self.voice.say(spoken)


class GestureDashboard:
    def __init__(self, auto_start: bool = False, overlay: bool = False) -> None:
        if tk is None:
            raise RuntimeError("Tkinter is not available in this Python installation")

        self.db = DatabaseManager()
        self.settings = self.db.load_settings()
        self.event_queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.running = False
        self.allow_exit = False
        self.overlay = overlay
        self.worker: threading.Thread | None = None
        self.detector = GestureDetector(self.settings.camera_index, self.settings.confidence_threshold)
        self.mouse = MouseController(MouseConfig(self.settings.sensitivity, self.settings.smoothing))
        self.keyboard = KeyboardController()
        self.voice = VoiceFeedback(self.settings.voice_feedback)
        self.router = ActionRouter(
            self.db,
            self.settings,
            self.mouse,
            self.keyboard,
            AppLauncher(),
            self.voice,
            ScreenshotManager(),
            ScreenRecorder(),
        )

        if ctk:
            ctk.set_appearance_mode("dark")
            ctk.set_default_color_theme("blue")
            self.root = ctk.CTk()
        else:
            self.root = tk.Tk()
        self.root.title("GestureOS Controller")
        if self.overlay:
            width, height = 420, 360
            self.root.geometry(f"{width}x{height}+18+28")
            self.root.resizable(False, False)
            self.root.attributes("-topmost", True)
        else:
            self.root.geometry("1180x760")
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._photo = None
        if self.overlay:
            self._build_overlay_ui()
        else:
            self._build_ui()
        self._poll_queue()
        if auto_start:
            self.root.after(750, self.start)

    def run(self) -> None:
        logging.info("Dashboard main loop starting")
        self.root.mainloop()
        logging.info("Dashboard main loop ended")

    def _build_ui(self) -> None:
        self.root.configure(bg="#111827")
        shell = tk.Frame(self.root, bg="#111827")
        shell.pack(fill="both", expand=True, padx=18, pady=18)

        header = tk.Frame(shell, bg="#111827")
        header.pack(fill="x", pady=(0, 14))
        tk.Label(
            header,
            text="GestureOS Controller",
            fg="#f9fafb",
            bg="#111827",
            font=("Helvetica", 24, "bold"),
        ).pack(side="left")
        self.status_var = tk.StringVar(value="Ready")
        tk.Label(header, textvariable=self.status_var, fg="#93c5fd", bg="#111827", font=("Helvetica", 12)).pack(
            side="right"
        )

        body = tk.Frame(shell, bg="#111827")
        body.pack(fill="both", expand=True)

        left = tk.Frame(body, bg="#1f2937", width=760, height=560)
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))
        left.pack_propagate(False)
        self.video_label = tk.Label(
            left,
            text="Webcam feed appears here",
            bg="#030712",
            fg="#e5e7eb",
            font=("Helvetica", 16),
        )
        self.video_label.pack(fill="both", expand=True, padx=10, pady=10)

        right = tk.Frame(body, bg="#111827", width=360)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        self.gesture_var = tk.StringVar(value="None")
        self.action_var = tk.StringVar(value="None")
        self.fps_var = tk.StringVar(value="0.0")
        self.cpu_var = tk.StringVar(value="N/A")
        self.profile_var = tk.StringVar(value=self.settings.active_profile)

        self._metric(right, "Detected Gesture", self.gesture_var)
        self._metric(right, "Last Action", self.action_var)
        self._metric(right, "FPS", self.fps_var)
        self._metric(right, "CPU Usage", self.cpu_var)
        self._metric(right, "Active Profile", self.profile_var)

        controls = tk.Frame(right, bg="#111827")
        controls.pack(fill="x", pady=10)
        tk.Button(controls, text="Start", command=self.start, bg="#2563eb", fg="white", relief="flat").pack(
            side="left", fill="x", expand=True, padx=(0, 6), ipady=8
        )
        tk.Button(controls, text="Stop", command=self.stop, bg="#374151", fg="white", relief="flat").pack(
            side="left", fill="x", expand=True, padx=(6, 0), ipady=8
        )

        self._slider(right, "Sensitivity", self.settings.sensitivity, 0.5, 2.5, self._set_sensitivity)
        self._slider(
            right,
            "Confidence",
            self.settings.confidence_threshold,
            0.45,
            0.95,
            self._set_confidence,
        )

        tk.Label(right, text="Gesture History", fg="#f9fafb", bg="#111827", font=("Helvetica", 13, "bold")).pack(
            anchor="w", pady=(14, 6)
        )
        self.history = tk.Listbox(right, bg="#030712", fg="#e5e7eb", height=10, relief="flat", highlightthickness=0)
        self.history.pack(fill="both", expand=True)
        self._load_history()

    def _build_overlay_ui(self) -> None:
        self.root.configure(bg="#090e18")
        shell = tk.Frame(self.root, bg="#090e18")
        shell.pack(fill="both", expand=True, padx=8, pady=8)

        header = tk.Frame(shell, bg="#090e18", height=36)
        header.pack(fill="x", pady=(0, 6))
        tk.Label(
            header,
            text="GestureOS Live",
            fg="#f9fafb",
            bg="#090e18",
            font=("Helvetica", 14, "bold"),
        ).pack(side="left")
        self.status_var = tk.StringVar(value="Starting...")
        tk.Label(
            header,
            textvariable=self.status_var,
            fg="#67e8f9",
            bg="#090e18",
            font=("Helvetica", 10),
        ).pack(side="right", padx=(0, 8))

        self.video_label = tk.Label(
            shell,
            text="Opening laptop camera...",
            bg="#020617",
            fg="#e5e7eb",
            font=("Helvetica", 13),
            width=50,
            height=14,
        )
        self.video_label.pack(fill="both", expand=True)

        footer = tk.Frame(shell, bg="#111827", height=62)
        footer.pack(fill="x", pady=(6, 0))
        footer.pack_propagate(False)
        self.gesture_var = tk.StringVar(value="No gesture")
        self.action_var = tk.StringVar(value="Ready")
        self.fps_var = tk.StringVar(value="0.0")
        self.cpu_var = tk.StringVar(value="N/A")
        self.profile_var = tk.StringVar(value=self.settings.active_profile)

        text = tk.Frame(footer, bg="#111827")
        text.pack(side="left", fill="both", expand=True, padx=10, pady=6)
        tk.Label(
            text,
            textvariable=self.gesture_var,
            fg="#f9fafb",
            bg="#111827",
            font=("Helvetica", 15, "bold"),
        ).pack(anchor="w")
        tk.Label(
            text,
            textvariable=self.action_var,
            fg="#9ca3af",
            bg="#111827",
            font=("Helvetica", 10),
        ).pack(anchor="w")
        tk.Label(
            footer,
            textvariable=self.fps_var,
            fg="#67e8f9",
            bg="#111827",
            font=("Helvetica", 11, "bold"),
        ).pack(side="right", padx=12)

    def _metric(self, parent: Any, title: str, variable: tk.StringVar) -> None:
        frame = tk.Frame(parent, bg="#1f2937")
        frame.pack(fill="x", pady=5)
        tk.Label(frame, text=title, fg="#9ca3af", bg="#1f2937", font=("Helvetica", 10)).pack(anchor="w", padx=10, pady=(8, 0))
        tk.Label(frame, textvariable=variable, fg="#f9fafb", bg="#1f2937", font=("Helvetica", 15, "bold")).pack(
            anchor="w", padx=10, pady=(0, 8)
        )

    def _slider(self, parent: Any, title: str, value: float, low: float, high: float, command: Any) -> None:
        tk.Label(parent, text=title, fg="#f9fafb", bg="#111827", font=("Helvetica", 11, "bold")).pack(anchor="w", pady=(12, 0))
        scale = tk.Scale(
            parent,
            from_=low,
            to=high,
            resolution=0.01,
            orient="horizontal",
            bg="#111827",
            fg="#e5e7eb",
            troughcolor="#374151",
            highlightthickness=0,
            command=lambda val: command(float(val)),
        )
        scale.set(value)
        scale.pack(fill="x")

    def start(self) -> None:
        if self.running:
            return
        logging.info("Gesture detection starting on camera index %s", self.settings.camera_index)
        self.running = True
        self.status_var.set("Starting camera...")
        self.worker = threading.Thread(target=self._camera_loop, daemon=True)
        self.worker.start()

    def stop(self) -> None:
        logging.info("Gesture detection stopping")
        self.running = False
        self.mouse.stop_drag()
        self.detector.close()
        self.status_var.set("Stopped")

    def close(self) -> None:
        logging.info("Dashboard close requested")
        if self.running and not self.allow_exit:
            self.status_var.set("Running - use Stop before closing")
            self.root.after(250, self.root.deiconify)
            return
        self.stop()
        self.db.save_settings(self.settings)
        self.root.after(120, self.root.destroy)

    def _camera_loop(self) -> None:
        failure_count = 0
        try:
            while self.running:
                try:
                    frame, event, fps = self.detector.read()
                    failure_count = 0
                except Exception as exc:
                    failure_count += 1
                    logging.warning("Camera frame failure %s: %s", failure_count, exc)
                    self.event_queue.put(("error", f"Camera retrying... {failure_count}"))
                    time.sleep(min(0.25 + failure_count * 0.05, 2.0))
                    if failure_count >= 30:
                        raise
                    continue
                if self.router.recorder.recording:
                    self.router.recorder.write(frame)
                action = self.router.route(event, frame) if event else None
                self.event_queue.put(("frame", (frame, event, fps, action)))
        except Exception as exc:
            logging.exception("Camera loop stopped")
            self.event_queue.put(("error", str(exc)))
            self.running = False
        finally:
            self.detector.close()

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self.event_queue.get_nowait()
                if kind == "frame":
                    self._update_frame(*payload)
                elif kind == "error":
                    self.status_var.set(payload)
        except queue.Empty:
            pass
        self.root.after(30, self._poll_queue)

    def _update_frame(self, frame: Any, event: GestureEvent | None, fps: float, action: str | None) -> None:
        self.status_var.set("Running")
        self.gesture_var.set(event.name if event else "None")
        if action:
            self.action_var.set(action)
            if hasattr(self, "history"):
                self._load_history()
        self.fps_var.set(f"{fps:.1f}")
        self.cpu_var.set(f"{psutil.cpu_percent(interval=None):.0f}%" if psutil else "Install psutil")
        if cv2 and Image and ImageTk:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = Image.fromarray(rgb)
            image.thumbnail((404, 270) if self.overlay else (740, 540))
            self._photo = ImageTk.PhotoImage(image=image)
            self.video_label.configure(image=self._photo, text="")
        elif cv2 is None:
            self.video_label.configure(text="Install opencv-python to show webcam feed")
        elif Image is None:
            self.video_label.configure(text="Install pillow to render webcam feed in dashboard")

    def _load_history(self) -> None:
        self.history.delete(0, "end")
        for row in self.db.recent_history(20):
            confidence = row["confidence"] or 0
            self.history.insert(0, f"{row['gesture_name']} -> {row['action_name']} ({confidence:.2f})")

    def _set_sensitivity(self, value: float) -> None:
        self.settings = replace(self.settings, sensitivity=value)
        self.mouse.config.sensitivity = value

    def _set_confidence(self, value: float) -> None:
        self.settings = replace(self.settings, confidence_threshold=value)
        self.detector.confidence_threshold = value


def launch_dashboard(auto_start: bool = False, overlay: bool = False) -> None:
    GestureDashboard(auto_start=auto_start, overlay=overlay).run()
