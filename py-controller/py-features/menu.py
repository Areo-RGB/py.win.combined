from __future__ import annotations

import re
import tkinter as tk

import context
import screenshot_ocr


def _preview(text: str) -> str:
    preview = re.sub(r"\s+", " ", text.replace("\r", " ").replace("\n", " ")).strip()
    if len(preview) > 30:
        preview = preview[:30] + "..."
    return preview or "[Whitespace]"


class ContextMenu:
    def __init__(self, app):
        self.app = app
        self.menu: tk.Menu | None = None

    def show(self) -> None:
        self.menu = self._build_menu()
        x = self.app.root.winfo_pointerx()
        y = self.app.root.winfo_pointery()
        try:
            self.menu.tk_popup(x, y)
        finally:
            try:
                self.menu.grab_release()
            except Exception:
                pass

    def _build_menu(self) -> tk.Menu:
        root = self.app.root
        menu = tk.Menu(root, tearoff=False)

        history = tk.Menu(menu, tearoff=False)
        if not self.app.history.items:
            history.add_command(label="(Empty)", state="disabled")
        else:
            for index, text in enumerate(self.app.history.items, start=1):
                history.add_command(label=f"{index}: {_preview(text)}", command=lambda t=text: self.app.history.paste_item(t))

        prompt_menu = tk.Menu(menu, tearoff=False)
        prompts = self.app.features.prompts.sorted_by_count()
        if not prompts:
            prompt_menu.add_command(label="(Empty data.json)", state="disabled")
        else:
            for index, item in enumerate(prompts, start=1):
                title = item.get("title") or f"Prompt {index}"
                prompt_text = item.get("prompt") or ""
                prompt_menu.add_command(label=title, command=lambda t=prompt_text, title=title: self.app.features.prompts.copy_prompt(t, title))

        copy_menu = tk.Menu(menu, tearoff=False)
        copy_menu.add_command(label="Copy", command=self.app.features.paste.menu_copy)
        copy_menu.add_command(label="Full Path", command=lambda: context.copy_full_path(self.app))

        scripts = tk.Menu(menu, tearoff=False)
        zip_menu = tk.Menu(scripts, tearoff=False)
        zip_menu.add_checkbutton(label="Respect .gitignore", variable=self.app.features.zip.respect_gitignore)
        zip_menu.add_separator()
        zip_menu.add_command(label="Zip folder", command=self.app.features.zip.run)
        zip_menu.add_command(label="Ext zip / install latest", command=self.app.features.ext_zip.run)
        scripts.add_cascade(label="Zip", menu=zip_menu)
        scripts.add_separator()
        scripts.add_command(label="compile + run exe", command=self.app.features.build_exe.run)

        menu.add_cascade(label="Copy", menu=copy_menu)
        menu.add_command(label="Paste", command=self.app.features.paste.perform_paste)
        menu.add_cascade(label="History", menu=history)
        menu.add_command(label="Screenshot", command=screenshot_ocr.screenshot)
        menu.add_command(label="OCR", command=screenshot_ocr.ocr)
        menu.add_command(label="Terminal", command=self.app.features.execute.menu_execute)
        menu.add_command(label="RunClipboardCode", command=self.app.features.run_clipboard.run)
        menu.add_cascade(label="Prompt", menu=prompt_menu)
        menu.add_cascade(label="Scripts", menu=scripts)
        menu.add_separator()
        menu.add_command(label="Close", command=lambda: None)
        return menu
