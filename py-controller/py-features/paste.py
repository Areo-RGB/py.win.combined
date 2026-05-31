from __future__ import annotations

import time

import clipboard_io
import context
import winapi


class PasteFeature:
    def __init__(self, app):
        self.app = app

    def menu_copy(self) -> None:
        try:
            previous = self.app.clipboard_get()
            self.app.clipboard_set("")
            winapi.send_ctrl_c()
            text = clipboard_io.wait_for_text(self.app.root, timeout=0.5, previous=previous)
            if text:
                self.app.clipboard_set(text)  # strip rich formatting, matching AHK behavior
        except Exception:
            pass

    def raw_paste(self) -> None:
        winapi.send_ctrl_v()

    def perform_paste(self) -> None:
        try:
            if clipboard_io.is_rich_or_file():
                if context.is_terminal_window():
                    winapi.send_ctrl_shift_v()
                else:
                    winapi.send_ctrl_v()
                return

            saved = self.app.clipboard_get()
            self.app.clipboard_set(saved.strip())
            context.send_smart_paste()
            self.app.root.after(120, lambda: self.app.clipboard_set(saved))
        except Exception:
            winapi.send_ctrl_v()

    def paste_at_cursor(self) -> None:
        try:
            x, y = winapi.get_cursor_pos()
            hwnd = winapi.window_from_point(x, y)
            if not hwnd:
                return
            winapi.activate_window(hwnd)
            time.sleep(0.05)
            winapi.click_left()
            time.sleep(0.05)
            context.send_smart_paste(hwnd)
        except Exception:
            winapi.send_ctrl_v()
