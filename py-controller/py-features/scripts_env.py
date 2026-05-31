from __future__ import annotations

from pathlib import Path

import dialogs
import winapi


class EnvFeature:
    def __init__(self, app):
        self.app = app

    def run(self) -> None:
        default = ""
        clip = self.app.clipboard_get().strip(" \t\r\n\"")
        if "\\" in clip or "/" in clip:
            default = clip
        pwd = dialogs.ask_path(self.app, "Run env.bat", "Enter project directory (pwd):", default, browse=False)
        if not pwd:
            return
        script = Path(self.app.base_dir) / "scripts" / "env.bat"
        try:
            winapi.run_detached(f'cmd.exe /k ""{script}" "{pwd}""')
        except Exception as exc:
            dialogs.error("Error", f"Error running env.bat: {exc}")
