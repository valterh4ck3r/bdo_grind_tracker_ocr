"""Persist and reload region coordinates as JSON."""
from __future__ import annotations

import json
from pathlib import Path

_CONFIG_PATH = Path(__file__).parent / "ocr_region.json"


def save(x: int, y: int, w: int, h: int) -> None:
    _CONFIG_PATH.write_text(
        json.dumps({"x": x, "y": y, "w": w, "h": h}, indent=2)
    )


def load() -> tuple[int, int, int, int] | None:
    if not _CONFIG_PATH.exists():
        return None
    try:
        d = json.loads(_CONFIG_PATH.read_text())
        return int(d["x"]), int(d["y"]), int(d["w"]), int(d["h"])
    except Exception:
        return None
