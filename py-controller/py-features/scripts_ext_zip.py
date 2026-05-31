from __future__ import annotations

from pathlib import Path

import dialogs
import winapi


class ExtZipFeature:
    def __init__(self, app):
        self.app = app

    def run(self) -> None:
        script = Path(self.app.base_dir) / "scripts" / "ext_zip.ps1"
        if not script.exists():
            dialogs.error("Error", f"Script not found:\n{script}")
            return
        try:
            winapi.run_detached(["powershell.exe", "-NoExit", "-ExecutionPolicy", "Bypass", "-File", str(script)])
        except Exception as exc:
            dialogs.error("Error", f"Error running ext.zip: {exc}")
