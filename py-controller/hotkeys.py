from __future__ import annotations

import ctypes
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # In the exe, project modules are bundled into PyInstaller's PYZ archive.
    # Do not prepend _MEIPASS/py-features to sys.path: loading app.py as a loose
    # data file prevents PyInstaller from resolving stdlib dependencies such as
    # queue, which caused: ModuleNotFoundError: No module named 'queue'.
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent
    FEATURE_DIR = BASE_DIR / "py-features"
    if str(FEATURE_DIR) not in sys.path:
        sys.path.insert(0, str(FEATURE_DIR))

from app import HotkeysApp  # noqa: E402


def _ensure_windows() -> None:
    if not sys.platform.startswith("win"):
        raise SystemExit("hotkeys.py is a Windows hotkey app. Run it on Windows with Python 3.")


def main() -> int:
    _ensure_windows()
    try:
        # Match AHK's DPI-friendly behavior before any coordinates are read.
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

    app = HotkeysApp(BASE_DIR)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
