from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path
import tkinter as tk

import winapi


class RunClipboardFeature:
    def __init__(self, app):
        self.app = app

    def detect(self, code: str) -> tuple[str, list[str]]:
        if re.search(r"(?im)^(\s*const\s+|\s*let\s+|\s*var\s+|\s*console\.log|\s*document\.)", code):
            return "js", ["node"]
        if re.search(r"(?im)^(\s*\$|Write-Host|Get-\w+|Set-\w+|Remove-\w+|Invoke-\w+|New-\w+)", code):
            return "ps1", ["powershell.exe", "-ExecutionPolicy", "Bypass", "-File"]
        if re.search(r"(?im)^(\s*def\s+|\s*import\s+[\w\.]+|\s*from\s+[\w\.]+\s+import|\s*print\s*\()", code):
            return "py", [sys.executable or "python"]
        if re.search(r"(?im)^(\s*#Requires\s+|\s*MsgBox|\s*A_\w+)", code):
            return "ahk", ["AutoHotkey64.exe", "/ErrorStdOut"]
        return "py", [sys.executable or "python"]

    def run(self) -> None:
        code = self.app.clipboard_get().strip()
        if not code:
            return
        ext, exe = self.detect(code)
        temp_file = Path(tempfile.gettempdir()) / f"ahk_temp_run.{ext}"
        try:
            temp_file.write_text(code, encoding="utf-8")
        except Exception:
            return

        try:
            completed = subprocess.run(
                [*exe, str(temp_file)],
                text=True,
                capture_output=True,
                timeout=60,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0,
            )
            out_text = (completed.stdout or "") + (completed.stderr or "")
        except subprocess.TimeoutExpired as exc:
            out_text = ((exc.stdout or "") if isinstance(exc.stdout, str) else "") + "\n[TIMEOUT after 60s]"
        except Exception as exc:
            out_text = f"ERROR: {exc}"

        self.show_output(winapi.strip_ansi(out_text).strip())

    def show_output(self, out_text: str) -> None:
        g = tk.Toplevel(self.app.root)
        g.title("Execution Output")
        g.attributes("-topmost", True)
        g.geometry("820x560")
        g.minsize(420, 220)

        text = tk.Text(g, wrap="none", font=("Consolas", 10))
        text.insert("1.0", out_text)
        text.configure(state="disabled")
        text.pack(fill="both", expand=True, padx=10, pady=(10, 6))

        button_bar = tk.Frame(g)
        button_bar.pack(fill="x", padx=10, pady=(0, 10))

        def copy_and_close() -> None:
            self.app.clipboard_set(text.get("1.0", "end-1c"))
            self.app.tooltip.show("Output Copied!")
            g.destroy()

        tk.Button(button_bar, text="Copy Output", width=14, command=copy_and_close).pack(side="left")
        tk.Button(button_bar, text="Close", width=10, command=g.destroy).pack(side="left", padx=(10, 0))
        g.bind("<Escape>", lambda _event: g.destroy())
