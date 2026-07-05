"""Workspace reader — indexes and serves files from one or more directories.

Primary workspace files are referenced by their relative path as-is.
Extra paths (e.g. Claude memory dirs) are namespaced by their directory name:

    workspace/  →  design-doc.md
    memory/     →  memory/user-preferences.md
    my-notes/   →  my-notes/foo.md
"""

from pathlib import Path
from typing import Iterator, Optional

_INCLUDE_EXTS = {".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".py"}
_SKIP_DIRS = {".git", ".claude", "__pycache__", "node_modules", ".venv", "venv", ".data"}


class Workspace:
    def __init__(self, workspace: Path, extra_paths: list[Path] | None = None) -> None:
        # Each entry: (namespace_prefix, resolved_root)
        # Primary workspace has empty prefix — paths look like "design/foo.md"
        # Extra paths use the directory name — paths look like "memory/foo.md"
        self._roots: list[tuple[str, Path]] = [("", workspace.resolve())]
        for p in (extra_paths or []):
            resolved = p.resolve()
            self._roots.append((resolved.name, resolved))

    @property
    def roots(self) -> list[tuple[str, Path]]:
        return list(self._roots)

    def list_docs(self) -> list[dict]:
        result = []
        for prefix, root in self._roots:
            if not root.exists():
                continue
            for p in _walk(root):
                rel = str(p.relative_to(root))
                path = f"{prefix}/{rel}" if prefix else rel
                result.append({"path": path, "size": p.stat().st_size})
        return result

    def read_doc(self, path: str) -> Optional[str]:
        for prefix, root in self._roots:
            if prefix:
                if not path.startswith(f"{prefix}/"):
                    continue
                rel = path[len(prefix) + 1:]
            else:
                rel = path
            target = (root / rel).resolve()
            if not str(target).startswith(str(root)):  # path traversal guard
                continue
            if target.exists() and target.is_file():
                return target.read_text(encoding="utf-8", errors="replace")
        return None

    def search(self, query: str) -> list[dict]:
        keywords = [w.lower() for w in query.split() if len(w) > 1]
        if not keywords:
            return []
        results = []
        for prefix, root in self._roots:
            if not root.exists():
                continue
            for p in _walk(root):
                try:
                    text = p.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                lower = text.lower()
                score = sum(lower.count(kw) for kw in keywords)
                if score > 0:
                    rel = str(p.relative_to(root))
                    path = f"{prefix}/{rel}" if prefix else rel
                    results.append({
                        "path": path,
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
