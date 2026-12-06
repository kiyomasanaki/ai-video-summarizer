"""On-disk summary history shared by the web UI (no Streamlit dependency).

File format (compatible with the CLI and the former Streamlit UI)::

    # Summary for: <source>

    Generated on: YYYY-mm-dd HH:MM:SS

    Title: <title>          (optional, written by the web UI)

    <summary markdown>
"""

import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,200}$")
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def extract_label(text: str, source: str = "") -> str:
    """Short display label from summary content, falling back to the source domain."""
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        if len(stripped) > 2 and stripped[:2].isdigit() and ":" in stripped[:8]:
            continue
        if stripped.startswith("http") or stripped.startswith("```"):
            continue
        alpha = sum(1 for c in stripped if c.isalpha())
        if len(stripped) > 5 and alpha < len(stripped) * 0.4:
            continue
        label = stripped.replace("**", "").strip().lstrip("#-|>*~`").strip()
        if label.isupper() and len(label) < 20:
            continue
        if label:
            return label
    if source.startswith("http"):
        try:
            return source.split("/")[2].split(".")[-2]
        except (IndexError, ValueError):
            pass
    return ""


def _valid_id(entry_id: str) -> bool:
    return bool(_ID_RE.match(entry_id)) and entry_id not in (".", "..") and not entry_id.startswith(".")


def _parse(path: Path) -> Optional[Dict[str, str]]:
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    lines = content.split("\n")
    source = lines[0][len("# Summary for: "):] if lines and lines[0].startswith("# Summary for: ") else ""
    created = None
    body_start = 0
    if len(lines) > 2 and lines[2].startswith("Generated on: "):
        try:
            created = datetime.strptime(lines[2][len("Generated on: "):].strip(), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            created = None
        body_start = 4
    title = ""
    if len(lines) > body_start and lines[body_start].startswith("Title: "):
        title = lines[body_start][len("Title: "):].strip()
        body_start += 2
    summary = "\n".join(lines[body_start:]).strip() if body_start else content
    if created is None:
        created = datetime.fromtimestamp(path.stat().st_mtime)
    if not title:
        title = extract_label(summary, source) or path.stem.rsplit("_", 2)[0]
    return {
        "id": path.stem,
        "title": title[:120],
        "source": source,
        "created_at": created.isoformat(timespec="seconds"),
        "summary": summary,
    }


class HistoryStore:
    def __init__(self, directory: Path, limit: int = 50):
        self.directory = Path(directory)
        self.limit = limit

    def list(self) -> List[Dict[str, str]]:
        if not self.directory.is_dir():
            return []
        files = sorted(self.directory.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
        entries = []
        for path in files[: self.limit]:
            parsed = _parse(path)
            if not parsed:
                continue
            summary = parsed.pop("summary")
            preview = " ".join(summary.split())[:160]
            parsed["preview"] = preview
            entries.append(parsed)
        return entries

    def get(self, entry_id: str) -> Optional[Dict[str, str]]:
        if not _valid_id(entry_id):
            return None
        path = (self.directory / f"{entry_id}.md").resolve()
        if path.parent != self.directory.resolve() or not path.is_file():
            return None
        return _parse(path)

    def save(self, source: str, title: str, summary: str) -> str:
        self.directory.mkdir(parents=True, exist_ok=True)
        ts = datetime.now()
        base = source.split("?")[0].rstrip("/").split("/")[-1] or "summary"
        base = _SAFE_NAME_RE.sub("-", base).strip(".-")[:60] or "summary"
        stem = f"{base}_{ts.strftime('%Y%m%d_%H%M%S')}"
        path = self.directory / f"{stem}.md"
        n = 1
        while path.exists():
            n += 1
            path = self.directory / f"{stem}-{n}.md"
        clean_title = " ".join((title or "").split())[:120]
        header = f"# Summary for: {source}\n\nGenerated on: {ts.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        if clean_title:
            header += f"Title: {clean_title}\n\n"
        path.write_text(header + summary, encoding="utf-8")
        return path.stem
