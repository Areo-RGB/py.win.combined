from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import context
import dialogs
import winapi

ZERO_WIDTH = "\u200b\u200c\u200d\ufeff\u200e\u200f"
NBSP = "\u00a0\u2007\u202f"
SMART_DOUBLE = "\u201c\u201d\u201e\u201f\u00ab\u00bb"
SMART_SINGLE = "\u2018\u2019\u201a\u201b\u2039\u203a"
SMART_DASHES = "\u2014\u2013\u2012\u2015"


def clean_code(text: str) -> str:
    text = re.sub("^\ufeff", "", text or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?im)^\s*```(?:powershell|pwsh|sh|bash|shell|py|python|cmd|bat)?\s*$", "", text)
    text = text.strip("\n")

    for ch in ZERO_WIDTH:
        text = text.replace(ch, "")
    for ch in NBSP:
        text = text.replace(ch, " ")
    for ch in SMART_DOUBLE:
        text = text.replace(ch, '"')
    for ch in SMART_SINGLE:
        text = text.replace(ch, "'")
    for ch in SMART_DASHES:
        text = text.replace(ch, "-")

    cleaned: list[str] = []
    for line in text.split("\n"):
        line = re.sub(r"(?i)^\s*PS\s+[A-Z]:\\[^>]*>\s*", "", line)
        line = re.sub(r"(?i)^\s*PS\s*>\s*", "", line)
        line = re.sub(r"(?i)^\s*[A-Z]:\\[^>]*>\s*", "", line)
        line = re.sub(r"^\s*>\s+", "", line)
        line = re.sub(r"^\s*\$\s+", "", line)
        line = line.rstrip()
        line = re.sub(r"(?<=\S)[ \t]{2,}(?=\S)", " ", line)
        cleaned.append(line)

    final: list[str] = []
    prev_empty = False
    for line in cleaned:
        if not line.strip():
            if not prev_empty:
                final.append("")
                prev_empty = True
        else:
            final.append(line)
            prev_empty = False

    result = "\r\n".join(final)
    result = re.sub(r"(?m)^\s*@(\"|')\s*$", r"@\1", result)
    result = re.sub(r"(?m)^\s*(\"|')@\s*$", r"\1@", result)
    return result.strip(" \t\r\n") + "\r\n"


PROJECT_MARKERS = (
    ".git",
    ".idea",
    "pyproject.toml",
    "package.json",
    "requirements.txt",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
)


def _user_home() -> Path:
    return Path(os.environ.get("USERPROFILE") or str(Path.home()))


def _existing_dir_from_path(path: str) -> Path | None:
    cleaned = context.clean_path_text(path)
    if not cleaned:
        return None
    candidate = Path(cleaned)
    try:
        if candidate.is_dir():
            return candidate
        if candidate.is_file():
            return candidate.parent
    except Exception:
        return None
    return None


def _project_root_from_projects_folder(directory: Path) -> Path | None:
    # User convention: C:\Users\paul\Documents\.projects\<project>
    parts_lower = [part.lower() for part in directory.parts]
    try:
        index = parts_lower.index(".projects")
    except ValueError:
        return None
    if len(directory.parts) > index + 1:
        return Path(*directory.parts[: index + 2])
    return None


def _find_project_root(directory: Path) -> Path:
    directory = directory.resolve() if directory.exists() else directory

    projects_root = _project_root_from_projects_folder(directory)
    if projects_root and projects_root.exists():
        return projects_root

    current = directory
    while True:
        try:
            if any((current / marker).exists() for marker in PROJECT_MARKERS):
                return current
        except Exception:
            pass
        if current.parent == current:
            break
        current = current.parent

    return directory if directory.exists() else _user_home()


class ExecuteFeature:
    def __init__(self, app):
        self.app = app

    def _detected_project_dir(self) -> Path:
        path = context.get_best_explorer_or_clipboard_path(self.app.clipboard_get(), prefer_folder=True)
        directory = _existing_dir_from_path(path) if path else None
        if directory is None:
            directory = _user_home()
        return _find_project_root(directory)

    def menu_execute(self) -> None:
        self.open_terminal()

    def open_terminal(self) -> None:
        alacritty = Path(r"C:\Program Files\Alacritty\alacritty.exe")
        if not alacritty.exists():
            dialogs.error("Error", f"Alacritty not found:\n{alacritty}")
            return

        cwd = self._detected_project_dir()
        try:
            winapi.run_detached([str(alacritty), "--working-directory", str(cwd)], cwd=str(cwd))
            self.app.tooltip.show(f"Opened Terminal: {cwd}", 2000)
        except Exception as exc:
            dialogs.error("Error", f"Error opening terminal:\n{exc}")
