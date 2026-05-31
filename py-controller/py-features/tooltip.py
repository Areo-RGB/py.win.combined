from __future__ import annotations

import tkinter as tk
from typing import Optional


class TooltipManager:
    def __init__(self, root: tk.Tk):
        self.root = root
        self._tip: Optional[tk.Toplevel] = None
        self._after_id: Optional[str] = None

    def show(self, text: str, ms: int = 2000) -> None:
        self.hide()
        try:
            x = self.root.winfo_pointerx() + 14
            y = self.root.winfo_pointery() + 18
            tip = tk.Toplevel(self.root)
            tip.withdraw()
            tip.overrideredirect(True)
            tip.attributes("-topmost", True)
            label = tk.Label(tip, text=text, bg="#ffffe0", fg="#111111", relief="solid", borderwidth=1, padx=8, pady=4)
            label.pack()
            tip.geometry(f"+{x}+{y}")
            tip.deiconify()
            self._tip = tip
            self._after_id = self.root.after(ms, self.hide)
        except Exception:
            self.hide()

    def hide(self) -> None:
        if self._after_id:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        if self._tip:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None
