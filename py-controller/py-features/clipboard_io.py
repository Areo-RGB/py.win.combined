from __future__ import annotations

import time
import tkinter as tk
from typing import Optional

import ctypes

CF_BITMAP = 2
CF_DIB = 8
CF_DIBV5 = 17
CF_HDROP = 15


def get_text(root: tk.Tk) -> str:
    try:
        return root.clipboard_get()
    except tk.TclError:
        return ""
    except Exception:
        return ""


def set_text(root: tk.Tk, text: str) -> None:
    root.clipboard_clear()
    root.clipboard_append(text)
    # Keep clipboard data alive after the app regains focus or menu closes.
    root.update_idletasks()
    root.update()


def wait_for_text(root: tk.Tk, timeout: float = 0.5, previous: Optional[str] = None) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        text = get_text(root)
        if text and (previous is None or text != previous):
            return text
        root.update()
        time.sleep(0.02)
    return get_text(root)


def is_rich_or_file() -> bool:
    try:
        user32 = ctypes.windll.user32
        return any(bool(user32.IsClipboardFormatAvailable(fmt)) for fmt in (CF_BITMAP, CF_DIB, CF_DIBV5, CF_HDROP))
    except Exception:
        return False
