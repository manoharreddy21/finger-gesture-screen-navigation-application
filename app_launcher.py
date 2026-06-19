from __future__ import annotations

import logging
import platform
import subprocess


APP_COMMANDS = {
    "vscode": {"darwin": ["open", "-a", "Visual Studio Code"], "windows": ["code"], "linux": ["code"]},
    "chrome": {"darwin": ["open", "-a", "Google Chrome"], "windows": ["chrome"], "linux": ["google-chrome"]},
    "spotify": {"darwin": ["open", "-a", "Spotify"], "windows": ["spotify"], "linux": ["spotify"]},
    "terminal": {"darwin": ["open", "-a", "Terminal"], "windows": ["cmd"], "linux": ["x-terminal-emulator"]},
}


class AppLauncher:
    def __init__(self) -> None:
        self.system = platform.system().lower()

    def launch(self, app_name: str) -> bool:
        command = APP_COMMANDS.get(app_name.lower(), {}).get(self.system)
        if not command:
            logging.warning("No launch command configured for %s on %s", app_name, self.system)
            return False
        try:
            subprocess.Popen(command)
            return True
        except Exception:
            logging.exception("Could not launch %s", app_name)
            return False
