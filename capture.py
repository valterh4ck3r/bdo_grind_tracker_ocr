"""Screen and region capture via mss."""
from __future__ import annotations

import cv2
import mss
import numpy as np

_sct: mss.mss | None = None


def _get_sct() -> mss.mss:
    global _sct
    if _sct is None:
        _sct = mss.mss()
    return _sct


def capture_full_screen(monitor_idx: int = 1) -> np.ndarray:
    sct = _get_sct()
    raw = sct.grab(sct.monitors[monitor_idx])
    return cv2.cvtColor(np.array(raw), cv2.COLOR_BGRA2BGR)


def capture_region(x: int, y: int, w: int, h: int) -> np.ndarray:
    sct = _get_sct()
    raw = sct.grab({"top": y, "left": x, "width": w, "height": h})
    return cv2.cvtColor(np.array(raw), cv2.COLOR_BGRA2BGR)


def screen_size(monitor_idx: int = 1) -> tuple[int, int]:
    sct = _get_sct()
    m = sct.monitors[monitor_idx]
    return m["width"], m["height"]
