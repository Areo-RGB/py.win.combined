from __future__ import annotations

import fnmatch
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import filedialog
import zipfile

import context
import dialogs


class ZipFeature:
    def __init__(self, app):
        self.app = app
        self.respect_gitignore = tk.BooleanVar(master=app.root, value=True)

    def build_default_zip_path(self, src_path: str) -> str:
        return str(Path(context.clean_path_text(src_path)).with_suffix(Path(src_path).suffix + ".zip")) if Path(src_path).suffix else context.clean_path_text(src_path).rstrip("\\/") + ".zip"

    def run(self) -> None:
        default_path = context.get_best_explorer_or_clipboard_path(self.app.clipboard_get(), prefer_folder=True)
        default_zip = self.build_default_zip_path(default_path) if default_path else ""
        self._dialog(default_path, default_zip)

    def _dialog(self, default_src: str, default_dest: str) -> None:
        g = tk.Toplevel(self.app.root)
        g.title("Zip Folder (No Compression)")
        g.attributes("-topmost", True)
        g.resizable(False, False)
        g.grab_set()

        src = tk.StringVar(value=default_src)
        dest = tk.StringVar(value=default_dest)

        def auto_update(*_args) -> None:
            if src.get():
                dest.set(self.build_default_zip_path(src.get()))
            else:
                dest.set("")

        def choose_folder() -> None:
            selected = filedialog.askdirectory(initialdir=src.get() or None, title="Select Folder to Zip")
            if selected:
                src.set(selected)
                dest.set(self.build_default_zip_path(selected))

        def choose_zip_file() -> None:
            selected = filedialog.asksaveasfilename(initialfile=Path(dest.get()).name if dest.get() else "", defaultextension=".zip", filetypes=[("Zip Files", "*.zip")], title="Select Destination Zip File")
            if selected:
                if not selected.lower().endswith(".zip"):
                    selected += ".zip"
                dest.set(selected)

        def use_explorer_path() -> None:
            path = context.get_best_explorer_or_clipboard_path(self.app.clipboard_get(), prefer_folder=True)
            if not path:
                self.app.tooltip.show("No Explorer folder/selection found.")
                return
            src.set(path)
            dest.set(self.build_default_zip_path(path))

        def paste_clipboard() -> None:
            path = context.get_clipboard_path(self.app.clipboard_get(), prefer_folder=True) or context.clean_path_text(self.app.clipboard_get())
            src.set(path)
            dest.set(self.build_default_zip_path(path) if path else "")

        def ok() -> None:
            src_path = context.clean_path_text(src.get())
            dest_path = context.clean_path_text(dest.get())
            if not src_path or not dest_path:
                dialogs.error("Error", "Please specify both source folder and destination zip.")
                return
            if not os.path.isdir(src_path):
                dialogs.error("Error", f"Source folder does not exist:\n{src_path}")
                return
            if not dest_path.lower().endswith(".zip"):
                dest_path += ".zip"
            g.destroy()
            self.app.tooltip.show("Zipping folder... please wait.", 3000)
            try:
                count = zip_folder(src_path, dest_path, respect_gitignore=self.respect_gitignore.get())
                if count > 0 and Path(dest_path).exists():
                    self.app.clipboard_set(dest_path)
                    suffix = " (.gitignore respected)" if self.respect_gitignore.get() else ""
                    self.app.tooltip.show(f"Zipped {count} files{suffix}. Zip path copied.", 2500)
                else:
                    dialogs.error("Error", "Failed to create zip file. The folder may be empty or blocked by permissions.")
            except Exception as exc:
                dialogs.error("Error", f"Error zipping folder: {exc}")

        tk.Label(g, text="Source Folder:", anchor="w").grid(row=0, column=0, columnspan=3, sticky="ew", padx=12, pady=(12, 4))
        tk.Entry(g, textvariable=src, width=62).grid(row=1, column=0, columnspan=2, sticky="ew", padx=(12, 4))
        tk.Button(g, text="Browse...", width=10, command=choose_folder).grid(row=1, column=2, padx=(4, 12))
        tk.Label(g, text="Destination Zip File:", anchor="w").grid(row=2, column=0, columnspan=3, sticky="ew", padx=12, pady=(12, 4))
        tk.Entry(g, textvariable=dest, width=62).grid(row=3, column=0, columnspan=2, sticky="ew", padx=(12, 4))
        tk.Button(g, text="Browse...", width=10, command=choose_zip_file).grid(row=3, column=2, padx=(4, 12))

        options = tk.Frame(g)
        options.grid(row=4, column=0, columnspan=3, sticky="w", padx=12, pady=(10, 0))
        tk.Checkbutton(options, text="Respect .gitignore", variable=self.respect_gitignore).pack(side="left")

        bar = tk.Frame(g)
        bar.grid(row=5, column=0, columnspan=3, sticky="w", padx=12, pady=14)
        tk.Button(bar, text="OK", width=10, command=ok).pack(side="left")
        tk.Button(bar, text="Cancel", width=10, command=g.destroy).pack(side="left", padx=(8, 0))
        tk.Button(bar, text="Use Explorer Path", width=18, command=use_explorer_path).pack(side="left", padx=(8, 0))
        tk.Button(bar, text="Paste Clipboard", width=16, command=paste_clipboard).pack(side="left", padx=(8, 0))

        src.trace_add("write", auto_update)
        g.bind("<Return>", lambda _event: ok())
        g.bind("<Escape>", lambda _event: g.destroy())
        self.app.center_window(g)


@dataclass(frozen=True)
class GitIgnoreRule:
    pattern: str
    base: str = ""
    negate: bool = False
    directory_only: bool = False
    anchored: bool = False


def _normalize_rule(raw: str) -> str:
    # Git treats escaped leading #/! as literals. Keep the useful bit without
    # trying to implement every edge case of gitignore's parser.
    if raw.startswith(r"\#") or raw.startswith(r"\!"):
        raw = raw[1:]
    return raw.replace("\\", "/").strip()


def read_gitignore_rules(src: Path) -> list[GitIgnoreRule]:
    """Read root and nested .gitignore files for the non-git fallback matcher."""
    rules: list[GitIgnoreRule] = []
    for root, dirs, files in os.walk(src):
        if ".git" in dirs:
            dirs.remove(".git")
        root_path = Path(root)
        if ".gitignore" not in files:
            continue
        base = "" if root_path == src else str(root_path.relative_to(src)).replace(os.sep, "/")
        gitignore = root_path / ".gitignore"
        try:
            lines = gitignore.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for raw in lines:
            line = _normalize_rule(raw)
            if not line or line.startswith("#"):
                continue
            negate = line.startswith("!")
            if negate:
                line = line[1:].strip()
            if not line:
                continue
            directory_only = line.endswith("/")
            line = line.rstrip("/")
            anchored = line.startswith("/")
            line = line.lstrip("/")
            if line:
                rules.append(GitIgnoreRule(pattern=line, base=base, negate=negate, directory_only=directory_only, anchored=anchored))
    return rules


def _fnmatch_path(path: str, pattern: str) -> bool:
    pattern = pattern.strip("/")
    return fnmatch.fnmatchcase(path, pattern) or fnmatch.fnmatchcase(path, pattern.rstrip("/") + "/**")


def _is_under_base(rel: str, base: str) -> bool:
    if not base:
        return True
    return rel == base or rel.startswith(base.rstrip("/") + "/")


def _local_rel(rel: str, base: str) -> str:
    if not base:
        return rel
    if rel == base:
        return ""
    return rel[len(base.rstrip("/")) + 1 :]


def _rule_matches(rel_path: str, is_dir: bool, rule: GitIgnoreRule) -> bool:
    rel = rel_path.replace("\\", "/").strip("/")
    base = rule.base.strip("/")
    if not rel or not _is_under_base(rel, base):
        return False
    local = _local_rel(rel, base).strip("/")
    if not local:
        return False
    pattern = rule.pattern.strip("/")
    if not pattern:
        return False
    if rule.directory_only and not is_dir and not local.startswith(pattern.rstrip("/") + "/"):
        # A directory-only rule can still match files below the ignored dir.
        parts = local.split("/")
        if not any(fnmatch.fnmatchcase(part, pattern) for part in parts[:-1]):
            return False

    # /foo or foo/bar: match from the directory containing this .gitignore.
    if rule.anchored or "/" in pattern:
        return _fnmatch_path(local, pattern)

    # Bare pattern: match any path component, plus descendants for ignored dirs.
    parts = local.split("/")
    if any(fnmatch.fnmatchcase(part, pattern) for part in parts):
        return True
    return any(fnmatch.fnmatchcase("/".join(parts[:i]), pattern) for i in range(1, len(parts) + 1))


def ignored(relative_path: str, rules: list[GitIgnoreRule], *, is_dir: bool = False) -> bool:
    rel = relative_path.replace("\\", "/").strip("/")
    if rel == ".git" or rel.startswith(".git/"):
        return True
    ignored_now = False
    for rule in rules:
        if _rule_matches(rel, is_dir, rule):
            ignored_now = not rule.negate
    return ignored_now


def _git_available_files(src: Path) -> list[str] | None:
    """Return files Git considers package-worthy, or None when Git cannot help.

    `git ls-files -co --exclude-standard` is fast because it avoids ignored
    directories like env/, node_modules/, build/, dist/, etc. A second
    `check-ignore --no-index` pass removes tracked files that still match the
    current ignore rules, which is usually what users expect from a packaging
    toggle named "Respect .gitignore".
    """
    try:
        listed = subprocess.run(
            ["git", "-C", str(src), "ls-files", "-co", "--exclude-standard", "--", "."],
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") and os.name == "nt" else 0,
        )
    except Exception:
        return None
    if listed.returncode != 0:
        return None

    files = [line.replace("\\", "/").strip("/") for line in listed.stdout.splitlines() if line.strip()]
    if not files:
        return []

    try:
        checked = subprocess.run(
            ["git", "-C", str(src), "check-ignore", "--no-index", "--stdin"],
            input="\n".join(files) + "\n",
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") and os.name == "nt" else 0,
        )
        if checked.returncode in (0, 1):
            ignored_by_git = {line.replace("\\", "/").strip("/") for line in checked.stdout.splitlines() if line.strip()}
            files = [path for path in files if path not in ignored_by_git]
    except Exception:
        pass

    return files


def _fallback_files(src: Path, dest: Path, *, respect_gitignore: bool) -> list[str]:
    rules = read_gitignore_rules(src) if respect_gitignore else []
    files_to_zip: list[str] = []
    for root, dirs, files in os.walk(src):
        root_path = Path(root)
        kept_dirs: list[str] = []
        for dirname in dirs:
            if dirname == ".git":
                continue
            dir_path = root_path / dirname
            rel_dir = str(dir_path.relative_to(src)).replace(os.sep, "/")
            if respect_gitignore and ignored(rel_dir, rules, is_dir=True):
                continue
            kept_dirs.append(dirname)
        dirs[:] = kept_dirs

        for filename in files:
            file = root_path / filename
            try:
                if file.resolve() == dest:
                    continue
            except Exception:
                pass
            rel = str(file.relative_to(src)).replace(os.sep, "/")
            if respect_gitignore and ignored(rel, rules, is_dir=False):
                continue
            files_to_zip.append(rel)
    return files_to_zip


def zip_folder(src_dir: str, dest_zip: str, *, respect_gitignore: bool = True) -> int:
    src = Path(src_dir).resolve()
    dest = Path(dest_zip).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()

    rel_files = _git_available_files(src) if respect_gitignore else None
    if rel_files is None:
        rel_files = _fallback_files(src, dest, respect_gitignore=respect_gitignore)

    count = 0
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_STORED) as zf:
        for rel in sorted(dict.fromkeys(rel_files)):
            rel = rel.replace("\\", "/").strip("/")
            if not rel or rel.startswith("../"):
                continue
            file = src / rel
            if not file.is_file():
                continue
            try:
                if file.resolve() == dest:
                    continue
            except Exception:
                pass
            zf.write(file, rel)
            count += 1
    return count
