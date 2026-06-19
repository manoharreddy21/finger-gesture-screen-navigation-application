# GestureOS Controller

GestureOS Controller is a Python desktop application that converts webcam hand gestures into operating system actions using OpenCV, MediaPipe, PyAutoGUI, SQLite, and a Tkinter dashboard.

## Download the Application

Download the latest packaged macOS application from the
[GitHub Releases page](https://github.com/manoharreddy21/finger-gesture-screen-navigation-application/releases/latest).
After opening it, grant GestureOS Camera and Accessibility access in macOS
System Settings so it can detect gestures and control the pointer.

## Quick Start

MediaPipe support can lag behind the newest Python release. If your system Python is 3.14, create a Python 3.11 or 3.12 virtual environment for best results.

```bash
cd GestureOS
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

For a compact always-on-top panel suitable for screen-recorded demos:

```bash
python main.py --overlay
```

On macOS, grant Terminal or your IDE Camera and Accessibility permissions so webcam capture and PyAutoGUI actions can work.

## Included Features

- Real-time MediaPipe hand landmark detection
- Cursor movement with smoothing and sensitivity controls
- Pinch click, right click, double click, drag, drop, and scroll gestures
- Window, virtual desktop, browser, media, zoom, screenshot, and launch action routing
- SQLite storage for settings, profiles, samples, usage statistics, and gesture history
- Random Forest custom gesture training hooks from recorded landmark features
- Voice feedback through `pyttsx3` or macOS `say`
- Modern Tkinter dashboard with webcam feed, gesture, FPS, CPU, profile, and history
- Screen recording and screenshot managers

## Mouse Gestures

- Move the index finger to position the pointer.
- Briefly pinch the thumb and index finger once for a normal left click.
- Briefly pinch twice within 0.42 seconds for a mouse double-click. This opens
  the link, file, or control currently under the pointer just like a mouse.
- Keep the thumb and index finger pinched for drag, then release to drop.

## Project Structure

```text
GestureOS/
├── main.py
├── gesture_detector.py
├── mouse_controller.py
├── keyboard_controller.py
├── app_launcher.py
├── voice_feedback.py
├── screenshot_manager.py
├── recorder.py
├── settings.py
├── database_manager.py
├── database/
│   └── gestures.db
├── models/
│   └── gesture_model.pkl
├── assets/
├── gui/
│   └── dashboard.py
└── logs/
```

## Custom Gesture Training

Use `DatabaseManager.add_gesture_sample(profile, gesture, features)` with `GestureDetector.extract_features(landmarks)` to collect examples. After enough samples exist, call `GestureDetector.train_custom_model(features, labels)`. The trained Random Forest model is saved to `models/gesture_model.pkl` and loaded automatically.
