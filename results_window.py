"""Small always-on-top floating window that shows live OCR output."""
from __future__ import annotations

import textwrap
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from log_writer import LogWriter
from ocr_processor import OCRProcessor

_WIN = "OCR Output"
_W, _H = 520, 420
_BG = (22, 22, 22)
_GREEN = (50, 220, 50)
_YELLOW = (40, 210, 210)
_GRAY = (130, 130, 130)
_WHITE = (220, 220, 220)
_DIVIDER = (65, 65, 65)
_FONT = cv2.FONT_HERSHEY_SIMPLEX

_LOG_PATH = Path(__file__).parent.parent / "grind_log.txt"
_RECENT_LINES = 18  # max lines shown in window


def _set_topmost(x: int = 10, y: int = 10) -> None:
    try:
        import win32con
        import win32gui
        hwnd = win32gui.FindWindow(None, _WIN)
        if hwnd:
            win32gui.SetWindowPos(
                hwnd, win32con.HWND_TOPMOST, x, y, _W, _H,
                win32con.SWP_SHOWWINDOW,
            )
    except ImportError:
        pass


class ResultsWindow:
    def __init__(self, ocr: OCRProcessor, region: list[int]):
        self._ocr = ocr
        self._region = region
        self._logger = LogWriter(_LOG_PATH)
        # Ring buffer of valid lines to display (newest at end)
        self._display: deque[str] = deque(maxlen=_RECENT_LINES)

    def _draw(self) -> np.ndarray:
        img = np.full((_H, _W, 3), _BG, dtype=np.uint8)

        # Header
        cv2.putText(img, "BDO Grind Log   [R = reselect   Q/ESC = quit]",
                    (8, 20), _FONT, 0.42, _GRAY, 1, cv2.LINE_AA)
        cv2.line(img, (0, 27), (_W, 27), _DIVIDER, 1)

        # Region + log path info
        x, y, w, h = self._region
        cv2.putText(img, f"Region ({x},{y}) {w}x{h}px   logged: {self._logger.total}",
                    (8, 46), _FONT, 0.40, _GREEN, 1, cv2.LINE_AA)
        cv2.putText(img, str(_LOG_PATH),
                    (8, 62), _FONT, 0.35, _GRAY, 1, cv2.LINE_AA)
        cv2.line(img, (0, 70), (_W, 70), _DIVIDER, 1)

        # Valid log lines (newest at bottom)
        lines = list(self._display)
        if not lines:
            cv2.putText(img, "(aguardando texto...)", (8, 92),
                        _FONT, 0.45, _GRAY, 1, cv2.LINE_AA)
        else:
            ypos = 88
            for raw_line in lines:
                for wrapped in textwrap.wrap(raw_line, width=65) or [raw_line]:
                    cv2.putText(img, wrapped, (8, ypos), _FONT, 0.42, _WHITE, 1, cv2.LINE_AA)
                    ypos += 18
                    if ypos > _H - 10:
                        break
                if ypos > _H - 10:
                    break

        return img

    def run(self) -> str:
        """Blocks until Q or R pressed. Returns 'reselect' or 'quit'."""
        cv2.namedWindow(_WIN, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(_WIN, _W, _H)
        cv2.imshow(_WIN, self._draw())
        cv2.waitKey(1)
        _set_topmost()

        result = "quit"
        while True:
            raw_text = self._ocr.get_text()
            new_lines = self._logger.update(raw_text)
            for line in new_lines:
                self._display.append(line)

            frame = self._draw()
            cv2.imshow(_WIN, frame)
            key = cv2.waitKey(100) & 0xFF

            if key in (ord("q"), ord("Q"), 27):
                result = "quit"
                break
            elif key in (ord("r"), ord("R")):
                result = "reselect"
                break

        cv2.destroyWindow(_WIN)
        return result
