"""Full-screen interactive overlay for region selection."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto

import cv2
import numpy as np

_WIN = "Select OCR Region"
_HANDLE_PX = 14
_MIN_SIZE = 20
_DIM_ALPHA = 0.55
_BORDER = (50, 220, 50)    # green BGR
_HANDLE_COL = (0, 200, 255)  # cyan BGR
_WHITE = (255, 255, 255)
_TEXT_COL = (50, 220, 50)


class _Mode(Enum):
    IDLE = auto()
    MOVE = auto()
    TL = auto()
    TR = auto()
    BL = auto()
    BR = auto()


@dataclass
class _Drag:
    mode: _Mode = _Mode.IDLE
    mouse0: tuple[int, int] = (0, 0)
    rect0: list[int] = field(default_factory=lambda: [0, 0, 0, 0])


def _precompute_dimmed(bg: np.ndarray) -> np.ndarray:
    return cv2.addWeighted(bg, 1.0 - _DIM_ALPHA, np.zeros_like(bg), _DIM_ALPHA, 0)


def _set_topmost(win_name: str) -> None:
    try:
        import win32con
        import win32gui
        hwnd = win32gui.FindWindow(None, win_name)
        if hwnd:
            win32gui.SetWindowPos(
                hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE,
            )
    except ImportError:
        pass


class Overlay:
    """Shows a dimmed full-screen snapshot; user moves/resizes selection rect."""

    def __init__(self, background: np.ndarray, rect: list[int]):
        self._bg = background
        self._dimmed = _precompute_dimmed(background)
        self._h, self._w = background.shape[:2]
        self._rect = list(rect)
        self._drag = _Drag()

    # ------------------------------------------------------------------
    # Mouse
    # ------------------------------------------------------------------

    def _handles(self) -> dict[_Mode, tuple[int, int, int, int]]:
        x, y, w, h = (int(v) for v in self._rect)
        s = _HANDLE_PX
        return {
            _Mode.TL: (x,         y,         x + s,     y + s),
            _Mode.TR: (x + w - s, y,         x + w,     y + s),
            _Mode.BL: (x,         y + h - s, x + s,     y + h),
            _Mode.BR: (x + w - s, y + h - s, x + w,     y + h),
        }

    def _hit(self, mx: int, my: int) -> _Mode:
        for mode, (x1, y1, x2, y2) in self._handles().items():
            if x1 <= mx <= x2 and y1 <= my <= y2:
                return mode
        x, y, w, h = (int(v) for v in self._rect)
        if x <= mx <= x + w and y <= my <= y + h:
            return _Mode.MOVE
        return _Mode.IDLE

    def _on_mouse(self, event: int, mx: int, my: int, _f, _p) -> None:
        d = self._drag

        if event == cv2.EVENT_LBUTTONDOWN:
            mode = self._hit(mx, my)
            if mode != _Mode.IDLE:
                d.mode = mode
                d.mouse0 = (mx, my)
                d.rect0 = list(self._rect)

        elif event == cv2.EVENT_MOUSEMOVE and d.mode != _Mode.IDLE:
            dx = mx - d.mouse0[0]
            dy = my - d.mouse0[1]
            ox, oy, ow, oh = d.rect0
            M = _MIN_SIZE

            if d.mode == _Mode.MOVE:
                nx = max(0, min(self._w - ow, ox + dx))
                ny = max(0, min(self._h - oh, oy + dy))
                self._rect = [nx, ny, ow, oh]
            elif d.mode == _Mode.BR:
                self._rect = [ox, oy, max(M, ow + dx), max(M, oh + dy)]
            elif d.mode == _Mode.TL:
                nw, nh = max(M, ow - dx), max(M, oh - dy)
                self._rect = [ox + ow - nw, oy + oh - nh, nw, nh]
            elif d.mode == _Mode.TR:
                nh = max(M, oh - dy)
                self._rect = [ox, oy + oh - nh, max(M, ow + dx), nh]
            elif d.mode == _Mode.BL:
                nw = max(M, ow - dx)
                self._rect = [ox + ow - nw, oy, nw, max(M, oh + dy)]

        elif event == cv2.EVENT_LBUTTONUP:
            d.mode = _Mode.IDLE

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def _render(self) -> np.ndarray:
        frame = self._dimmed.copy()
        x, y, w, h = (int(v) for v in self._rect)
        x2 = min(x + w, self._w)
        y2 = min(y + h, self._h)

        # Restore clear view of selected region
        frame[y:y2, x:x2] = self._bg[y:y2, x:x2]

        # Border
        cv2.rectangle(frame, (x, y), (x + w, y + h), _BORDER, 2)

        # Corner handles
        for _, (hx1, hy1, hx2, hy2) in self._handles().items():
            cv2.rectangle(frame, (hx1, hy1), (hx2, hy2), _HANDLE_COL, -1)

        # Dimension label above rect
        label = f"{w} x {h} px  @  ({x}, {y})"
        cv2.putText(frame, label, (x, max(y - 6, 14)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, _BORDER, 1, cv2.LINE_AA)

        # HUD instructions
        hud = [
            "Drag INSIDE = move  |  Drag CORNERS = resize",
            "S = lock & start OCR  |  R = reset  |  Q/ESC = quit",
        ]
        for i, line in enumerate(hud):
            cv2.putText(frame, line, (12, 30 + i * 28),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, _WHITE, 2, cv2.LINE_AA)

        return frame

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def run(self) -> tuple[list[int], str]:
        """Blocks until S / R / Q pressed. Returns (rect, outcome)."""
        cv2.namedWindow(_WIN, cv2.WINDOW_NORMAL)
        cv2.setWindowProperty(_WIN, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        cv2.setMouseCallback(_WIN, self._on_mouse)

        # Show first frame, then set topmost
        cv2.imshow(_WIN, self._render())
        cv2.waitKey(1)
        _set_topmost(_WIN)

        outcome = "quit"
        while True:
            cv2.imshow(_WIN, self._render())
            key = cv2.waitKey(16) & 0xFF

            if key in (ord("s"), ord("S")):
                outcome = "locked"
                break
            elif key in (ord("r"), ord("R")):
                outcome = "reset"
                break
            elif key in (ord("q"), ord("Q"), 27):
                outcome = "quit"
                break

        cv2.destroyWindow(_WIN)
        return list(self._rect), outcome
