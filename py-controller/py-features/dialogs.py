from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Optional


def error(title: str, message: str) -> None:
    try:
        messagebox.showerror(title, message)
    except Exception:
        pass


def info(title: str, message: str) -> None:
    try:
        messagebox.showinfo(title, message)
    except Exception:
        pass


def ask_path(app, title: str, label: str, default: str = "", *, browse: bool = True) -> Optional[str]:
    result: dict[str, Optional[str]] = {"value": None}
    g = tk.Toplevel(app.root)
    g.title(title)
    g.attributes("-topmost", True)
    g.resizable(False, False)
    g.grab_set()

    tk.Label(g, text=label, anchor="w").grid(row=0, column=0, columnspan=4, sticky="ew", padx=12, pady=(12, 4))
    value = tk.StringVar(value=default)
    entry = tk.Entry(g, textvariable=value, width=58)
    entry.grid(row=1, column=0, columnspan=4, sticky="ew", padx=12)
    entry.focus_set()
    entry.icursor("end")

    def choose_folder() -> None:
        selected = filedialog.askdirectory(initialdir=value.get() or None, title="Select Project Directory")
        if selected:
            value.set(selected)

    def paste() -> None:
        value.set(app.clipboard_get())

    def ok() -> None:
        result["value"] = value.get().strip()
        g.destroy()

    def cancel() -> None:
        result["value"] = None
        g.destroy()

    tk.Button(g, text="OK", width=10, command=ok).grid(row=2, column=0, sticky="w", padx=(12, 4), pady=12)
    tk.Button(g, text="Cancel", width=10, command=cancel).grid(row=2, column=1, sticky="w", padx=4, pady=12)
    if browse:
        tk.Button(g, text="Browse...", width=10, command=choose_folder).grid(row=2, column=2, sticky="w", padx=4, pady=12)
    tk.Button(g, text="Paste Clipboard", width=16, command=paste).grid(row=2, column=3, sticky="w", padx=(4, 12), pady=12)

    g.bind("<Return>", lambda _event: ok())
    g.bind("<Escape>", lambda _event: cancel())
    g.protocol("WM_DELETE_WINDOW", cancel)
    app.center_window(g)
    app.root.wait_window(g)
    return result["value"]
