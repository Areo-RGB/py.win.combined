from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_PROMPTS = [
    {"title": "DeepWiki", "prompt": "Can you create a Html wiki for repo. Optimized for AI.", "count": 0}
]


class PromptsFeature:
    def __init__(self, app):
        self.app = app
        self.data_file = Path(app.base_dir) / "data.json"

    def _normalize(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for item in items:
            normalized.append(
                {
                    "title": str(item.get("title", "")),
                    "prompt": str(item.get("prompt", item.get("text", ""))),
                    "count": int(item.get("count", 0) or 0),
                }
            )
        return normalized

    def load(self) -> list[dict[str, Any]]:
        if not self.data_file.exists():
            self.save(DEFAULT_PROMPTS)
        try:
            raw = json.loads(self.data_file.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return self._normalize(raw)
        except Exception:
            pass
        return self._normalize(DEFAULT_PROMPTS)

    def save(self, prompts: list[dict[str, Any]]) -> None:
        try:
            self.data_file.write_text(json.dumps(self._normalize(prompts), ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def sorted_by_count(self) -> list[dict[str, Any]]:
        return sorted(self.load(), key=lambda item: int(item.get("count", 0) or 0), reverse=True)

    def copy_prompt(self, prompt_text: str, title: str) -> None:
        try:
            self.app.clipboard_set(prompt_text)
            self.app.tooltip.show(f"Copied: {title}", 1500)
            prompts = self.load()
            for item in prompts:
                if item.get("title") == title:
                    item["count"] = int(item.get("count", 0) or 0) + 1
                    break
            self.save(prompts)
        except Exception:
            pass
