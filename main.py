from __future__ import annotations

import logging
import sys

from gui.dashboard import launch_dashboard
from settings import LOG_PATH, ensure_directories


def configure_logging() -> None:
    ensure_directories()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(LOG_PATH),
            logging.StreamHandler(),
        ],
    )


def main() -> None:
    configure_logging()
    overlay = "--overlay" in sys.argv
    launch_dashboard(auto_start="--start" in sys.argv or overlay, overlay=overlay)


if __name__ == "__main__":
    main()
