"""Deduplicating log writer — appends new OCR lines with timestamps."""
from __future__ import annotations

import re
from collections import deque
from datetime import datetime
from pathlib import Path

# Minimum fraction of alphanumeric+space chars for a line to be "valid"
_ALPHA_RATIO = 0.55
_MIN_WORDS = 2
_MIN_CHARS = 6

# Patterns that are clearly garbage (mostly symbols / single chars repeated)
_GARBAGE_RE = re.compile(r"^[\W\d_]{3,}$|(.)\1{4,}")

# Keep last N unique lines to avoid re-logging duplicates that scroll back
_DEDUP_WINDOW = 200


def _is_valid(line: str) -> bool:
    line = line.strip()
    if len(line) < _MIN_CHARS:
        return False
    if _GARBAGE_RE.search(line):
        return False
    alpha = sum(c.isalpha() or c == " " for c in line)
    if alpha / len(line) < _ALPHA_RATIO:
        return False
    if len(line.split()) < _MIN_WORDS:
        return False
    return True


class LogWriter:
    def __init__(self, path: str | Path):
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._seen: deque[str] = deque(maxlen=_DEDUP_WINDOW)
        self._total = 0

    @property
    def total(self) -> int:
        return self._total

    def update(self, text: str) -> list[str]:
        """Filter + deduplicate lines from OCR text. Append new ones to file."""
        new_lines: list[str] = []
        for raw in text.splitlines():
            line = raw.strip()
            if not _is_valid(line):
                continue
            if line in self._seen:
                continue
            self._seen.append(line)
            new_lines.append(line)

        if new_lines:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with self._path.open("a", encoding="utf-8") as f:
                for line in new_lines:
                    f.write(f"[{ts}] {line}\n")
            self._total += len(new_lines)

        return new_lines
