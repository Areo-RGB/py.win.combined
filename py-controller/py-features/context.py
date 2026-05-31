from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

import winapi

TERMINAL_PROCESSES = {
    "windowsterminal.exe",
    "wt.exe",
    "openterminal.exe",
    "openconsole.exe",
    "conhost.exe",
    "cmd.exe",
    "powershell.exe",
    "pwsh.exe",
    "bash.exe",
    "wsl.exe",
    "ubuntu.exe",
    "debian.exe",
    "alacritty.exe",
    "wezterm.exe",
    "wezterm-gui.exe",
    "mintty.exe",
    "putty.exe",
    "tabby.exe",
}

BROWSER_PROCESSES = {"chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe"}
TERMINAL_CLASSES = {
    "cascadia_hosting_window_class",
    "consolewindowclass",
    "virtualconsoleclass",
}


@dataclass
class ExplorerContext:
    folder: str = ""
    selected: list[str] = field(default_factory=list)


def is_terminal_process(proc_name: str = "") -> bool:
    if not proc_name:
        try:
            proc_name = winapi.get_process_name()
        except Exception:
            proc_name = ""
    return proc_name.lower() in TERMINAL_PROCESSES


def is_browser_process(proc_name: str = "") -> bool:
    if not proc_name:
        try:
            proc_name = winapi.get_process_name()
        except Exception:
            proc_name = ""
    return proc_name.lower() in BROWSER_PROCESSES


def is_terminal_window(hwnd: Optional[int] = None) -> bool:
    try:
        hwnd = hwnd or winapi.get_foreground_window()
        if is_terminal_process(winapi.get_process_name(hwnd)):
            return True
        cls = winapi.get_window_class(hwnd).lower()
        return cls in TERMINAL_CLASSES or any(part in cls for part in ("mintty", "alacritty", "wezterm"))
    except Exception:
        return False


def send_smart_paste(hwnd: Optional[int] = None) -> None:
    hwnd = hwnd or None
    if is_terminal_window(hwnd):
        winapi.send_ctrl_shift_v()
        return
    try:
        proc_name = winapi.get_process_name(hwnd)
    except Exception:
        proc_name = ""
    if is_browser_process(proc_name):
        winapi.send_ctrl_v()
    else:
        winapi.send_ctrl_shift_v()


def clean_path_text(text: str) -> str:
    text = (text or "").strip(" \t\r\n\"")
    text = re.sub(r"^file:///?", "", text, flags=re.IGNORECASE)
    text = text.replace("/", "\\")
    try:
        text = urllib.parse.unquote(text)
    except Exception:
        pass
    return text


def _existing_file_or_dir(path: str) -> bool:
    try:
        return bool(path) and (os.path.isdir(path) or os.path.isfile(path))
    except Exception:
        return False


def get_clipboard_path(text: str, prefer_folder: bool = True) -> str:
    cleaned = clean_path_text(text)
    if not cleaned:
        return ""
    if os.path.isdir(cleaned):
        return cleaned
    if os.path.isfile(cleaned):
        if prefer_folder:
            return str(Path(cleaned).parent)
        return cleaned
    return ""


def _explorer_context_pywin32(hwnd: int) -> ExplorerContext:
    try:
        import win32com.client  # type: ignore
    except Exception:
        return ExplorerContext()

    try:
        shell = win32com.client.Dispatch("Shell.Application")
        for window in shell.Windows():
            try:
                if int(window.HWND) != int(hwnd):
                    continue
                doc = window.Document
                folder = ""
                selected: list[str] = []
                try:
                    folder = str(doc.Folder.Self.Path)
                except Exception:
                    folder = ""
                try:
                    for item in doc.SelectedItems():
                        path = str(item.Path)
                        if path:
                            selected.append(path)
                except Exception:
                    pass
                return ExplorerContext(folder=folder, selected=selected)
            except Exception:
                continue
    except Exception:
        pass
    return ExplorerContext()


def _explorer_context_powershell(hwnd: int) -> ExplorerContext:
    # Fallback when pywin32 is not installed. Slower, but keeps Copy Full Path / zip context usable.
    if not hwnd:
        return ExplorerContext()
    script = r'''
$ErrorActionPreference = 'SilentlyContinue'
$hwnd = [int64]$args[0]
$shell = New-Object -ComObject Shell.Application
foreach ($w in $shell.Windows()) {
  if ([int64]$w.HWND -eq $hwnd) {
    $sel = @()
    foreach ($item in $w.Document.SelectedItems()) { if ($item.Path) { $sel += [string]$item.Path } }
    $obj = [pscustomobject]@{ folder = [string]$w.Document.Folder.Self.Path; selected = $sel }
    $obj | ConvertTo-Json -Compress
    exit 0
  }
}
'{}'
'''
    try:
        completed = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script, str(hwnd)],
            capture_output=True,
            text=True,
            timeout=2.5,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0,
        )
        raw = (completed.stdout or "{}").strip().splitlines()[-1] if completed.stdout else "{}"
        data = json.loads(raw)
        selected = data.get("selected") or []
        if isinstance(selected, str):
            selected = [selected]
        return ExplorerContext(folder=data.get("folder") or "", selected=[str(x) for x in selected if x])
    except Exception:
        return ExplorerContext()


def get_active_explorer_context() -> ExplorerContext:
    try:
        hwnd = winapi.get_foreground_window()
    except Exception:
        return ExplorerContext()
    ctx = _explorer_context_pywin32(hwnd)
    if ctx.folder or ctx.selected:
        return ctx
    return _explorer_context_powershell(hwnd)


def get_best_explorer_or_clipboard_path(clipboard_text: str, prefer_folder: bool = True) -> str:
    ctx = get_active_explorer_context()
    if ctx.selected:
        for path in ctx.selected:
            if os.path.isdir(path):
                return path
        if prefer_folder and ctx.folder:
            return ctx.folder
        return ctx.selected[0]
    if ctx.folder:
        return ctx.folder
    return get_clipboard_path(clipboard_text, prefer_folder)


def copy_full_path(app) -> None:
    ctx = get_active_explorer_context()
    paths: list[str] = []
    if ctx.selected:
        paths.extend(ctx.selected)
    elif ctx.folder:
        paths.append(ctx.folder)
    else:
        clip_path = get_clipboard_path(app.clipboard_get(), prefer_folder=False)
        if clip_path:
            paths.append(clip_path)

    if not paths:
        app.tooltip.show("No Explorer file/folder path found.")
        return

    app.clipboard_set("\r\n".join(paths))
    app.tooltip.show("Path copied." if len(paths) == 1 else f"{len(paths)} paths copied.")
