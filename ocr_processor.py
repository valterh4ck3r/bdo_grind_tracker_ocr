"""Threaded OCR processor using EasyOCR."""
from __future__ import annotations

import threading
import time

import cv2
import numpy as np

from capture import capture_region

_MIN_CONF = 0.5   # EasyOCR confidence: 0.0–1.0
_MIN_SCALE = 2    # upscale factor for small captures
_LANGS = ["pt", "en"]

# Lazy singleton — EasyOCR Reader init downloads models on first use (~100MB)
_engine = None
_engine_lock = threading.Lock()


def _get_engine():
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                import easyocr
                _engine = easyocr.Reader(_LANGS, gpu=False, verbose=False)
    return _engine


def _preprocess(img: np.ndarray, w: int, h: int) -> np.ndarray:
    if w < 300 or h < 80:
        img = cv2.resize(
            img, None, fx=_MIN_SCALE, fy=_MIN_SCALE, interpolation=cv2.INTER_CUBIC
        )
    return img


def _run_ocr(img: np.ndarray) -> str:
    engine = _get_engine()
    # paragraph=True merges nearby detections into coherent lines
    result = engine.readtext(img, detail=1, paragraph=False)
    lines: list[str] = []
    for (_bbox, text, conf) in result:
        text = str(text).strip()
        if conf >= _MIN_CONF and text:
            lines.append(text)
    return "\n".join(lines)


class OCRProcessor:
    def __init__(self, interval: float = 0.2):
        self._lock = threading.Lock()
        self._region: tuple[int, int, int, int] | None = None
        self._text: str = ""
        self._running = False
        self._thread: threading.Thread | None = None
        self._interval = interval

    def set_region(self, x: int, y: int, w: int, h: int) -> None:
        with self._lock:
            self._region = (x, y, w, h)

    def get_text(self) -> str:
        with self._lock:
            return self._text

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(
            target=self._loop, daemon=True, name="ocr-worker"
        )
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)

    def _loop(self) -> None:
        try:
            _get_engine()
        except Exception:
            pass

        while self._running:
            with self._lock:
                region = self._region

            if region:
                x, y, w, h = region
                try:
                    img = capture_region(x, y, w, h)
                    img = _preprocess(img, w, h)
                    text = _run_ocr(img)
                    with self._lock:
                        self._text = text
                except Exception as exc:
                    with self._lock:
                        self._text = f"[OCR error: {exc}]"

            time.sleep(self._interval)
