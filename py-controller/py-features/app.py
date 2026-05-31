from __future__ import annotations

import queue
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
import tkinter as tk

import clipboard_io
from clipboard_history import ClipboardHistory
from execute import ExecuteFeature
from menu import ContextMenu
from paste import PasteFeature
from prompts import PromptsFeature
from run_clipboard import RunClipboardFeature
from scripts_env import EnvFeature
from scripts_zip import ZipFeature
from scripts_ext_zip import ExtZipFeature
from scripts_build_exe import BuildExeFeature
from tooltip import TooltipManager
from bindings import GlobalBindings


@dataclass
class Features:
    paste: PasteFeature
    execute: ExecuteFeature
    run_clipboard: RunClipboardFeature
    env: EnvFeature
    zip: ZipFeature
    ext_zip: ExtZipFeature
    build_exe: BuildExeFeature
    prompts: PromptsFeature


class HotkeysApp:
    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)
        self.log_dir = self.base_dir / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("py-controller")
        self._set_window_icon()
        self._queue: queue.Queue[tuple[Callable, tuple, dict]] = queue.Queue()

        self.tooltip = TooltipManager(self.root)
        self.features = Features(
            paste=PasteFeature(self),
            execute=ExecuteFeature(self),
            run_clipboard=RunClipboardFeature(self),
            env=EnvFeature(self),
            zip=ZipFeature(self),
            ext_zip=ExtZipFeature(self),
            build_exe=BuildExeFeature(self),
            prompts=PromptsFeature(self),
        )
        self.history = ClipboardHistory(self)
        self.menu = ContextMenu(self)
        self.bindings = GlobalBindings(self)

    def _set_window_icon(self) -> None:
        icon_path = self.base_dir / "assets" / "py-controller.ico"
        if not icon_path.exists():
            return
        try:
            self.root.iconbitmap(default=str(icon_path))
        except Exception as exc:
            self.log(f"Failed to set app icon: {exc}")

    def clipboard_get(self) -> str:
        return clipboard_io.get_text(self.root)

    def clipboard_set(self, text: str) -> None:
        clipboard_io.set_text(self.root, text)

    def post(self, func: Callable, *args, **kwargs) -> None:
        self._queue.put((func, args, kwargs))

    def _drain_queue(self) -> None:
        while True:
            try:
                func, args, kwargs = self._queue.get_nowait()
            except queue.Empty:
                break
            try:
                func(*args, **kwargs)
            except Exception as exc:
                self.log(f"UI callback error: {exc}")
        self.root.after(25, self._drain_queue)

    def center_window(self, win: tk.Toplevel) -> None:
        try:
            win.update_idletasks()
            width = win.winfo_width()
            height = win.winfo_height()
            x = max(0, (win.winfo_screenwidth() - width) // 2)
            y = max(0, (win.winfo_screenheight() - height) // 2)
            win.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def log(self, message: str) -> None:
        try:
            with (self.log_dir / "debug.log").open("a", encoding="utf-8") as fh:
                fh.write(str(message) + "\n")
        except Exception:
            pass

    def run(self) -> None:
        self.history.start()
        self._drain_queue()
        try:
            self.bindings.start()
        except Exception as exc:
            self.log(f"Failed to start hooks: {exc}")
            raise
        try:
            self.root.mainloop()
        finally:
            self.bindings.stop()
