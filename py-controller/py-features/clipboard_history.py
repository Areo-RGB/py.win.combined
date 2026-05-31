from __future__ import annotations

from typing import List


class ClipboardHistory:
    def __init__(self, app, max_items: int = 10):
        self.app = app
        self.max_items = max_items
        self.items: List[str] = []
        self._last_seen = ""

    def start(self) -> None:
        self._last_seen = self.app.clipboard_get()
        self.app.root.after(350, self._poll)

    def _poll(self) -> None:
        try:
            text = self.app.clipboard_get()
            if text and text != self._last_seen:
                self._last_seen = text
                self.add(text)
        finally:
            self.app.root.after(350, self._poll)

    def add(self, text: str) -> None:
        if not text:
            return
        self.items = [item for item in self.items if item != text]
        self.items.insert(0, text)
        del self.items[self.max_items :]

    def paste_item(self, text: str) -> None:
        try:
            saved = self.app.clipboard_get()
            self.app.clipboard_set(text)
            self.app.features.paste.perform_paste()
            self.app.root.after(120, lambda: self.app.clipboard_set(saved))
        except Exception:
            self.app.features.paste.raw_paste()
