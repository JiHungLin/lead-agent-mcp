"""Workspace reader — indexes and serves files from a project directory."""

from pathlib import Path
from typing import Iterator, Optional

_INCLUDE_EXTS = {".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".py"}
_SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".data"}


class Workspace:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def list_docs(self) -> list[dict]:
        return [
            {"path": str(p.relative_to(self.root)), "size": p.stat().st_size}
            for p in _walk(self.root)
        ]

    def read_doc(self, rel_path: str) -> Optional[str]:
        target = (self.root / rel_path).resolve()
        if not str(target).startswith(str(self.root)):  # path traversal guard
            return None
        if not target.exists() or not target.is_file():
            return None
        return target.read_text(encoding="utf-8", errors="replace")

    def search(self, query: str) -> list[dict]:
        keywords = [w.lower() for w in query.split() if len(w) > 1]
        if not keywords:
            return []
        results = []
        for p in _walk(self.root):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            lower = text.lower()
            score = sum(lower.count(kw) for kw in keywords)
            if score > 0:
                results.append({
                    "path": str(p.relative_to(self.root)),
                    "score": score,
                    "snippet": _snippet(text, keywords),
                })
        results.sort(key=lambda x: -x["score"])
        return results[:8]


def _walk(root: Path) -> Iterator[Path]:
    for p in sorted(root.rglob("*")):
        if (
            p.is_file()
            and p.suffix in _INCLUDE_EXTS
            and not any(part in _SKIP_DIRS for part in p.parts)
        ):
            yield p


def _snippet(text: str, keywords: list[str]) -> str:
    lower = text.lower()
    for kw in keywords:
        idx = lower.find(kw)
        if idx >= 0:
            s = max(0, idx - 60)
            e = min(len(text), idx + 140)
            return "…" + text[s:e].strip() + "…"
    return text[:200]
