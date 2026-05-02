"""
OCR Region Tracker
==================
Real-time screen OCR on a user-defined, draggable/resizable region.

Quick-start
-----------
1. Install Tesseract:
   Windows: https://github.com/UB-Mannheim/tesseract/wiki
   After install, add Tesseract to PATH  *or* set the path below:

       pytesseract.pytesseract.tesseract_cmd = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"

2. Install Python deps:
       pip install -r requirements.txt

3. Run:
       python main.py

Controls
--------
  Drag inside rect   → move
  Drag corner handle → resize
  S                  → lock region and start OCR
  R                  → return to region selection
  Q / ESC            → quit

Config
------
  Selected region is auto-saved to ocr_region.json and reloaded on next run.
"""

import sys

import capture
import config
from ocr_processor import OCRProcessor
from overlay import Overlay
from results_window import ResultsWindow

# Uncomment and set if Tesseract is not on PATH:
# import pytesseract
# pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

_DEFAULT_RECT = [100, 100, 400, 200]


def _clamp_rect(rect: list[int], sw: int, sh: int) -> list[int]:
    x, y, w, h = rect
    x = max(0, min(x, sw - 20))
    y = max(0, min(y, sh - 20))
    w = min(w, sw - x)
    h = min(h, sh - y)
    return [x, y, w, h]


def main() -> None:
    saved = config.load()
    rect = list(saved) if saved else list(_DEFAULT_RECT)

    while True:
        print("[ocr-tracker] Capturing screen snapshot for overlay...")
        bg = capture.capture_full_screen()
        sw, sh = capture.screen_size()
        rect = _clamp_rect(rect, sw, sh)

        overlay = Overlay(bg, rect)
        rect, outcome = overlay.run()

        if outcome == "reset":
            rect = list(_DEFAULT_RECT)
            continue

        if outcome == "quit":
            print("[ocr-tracker] Bye.")
            sys.exit(0)

        # outcome == "locked"
        config.save(*rect)
        print(f"[ocr-tracker] Region locked: {rect}  — starting OCR (5 FPS)...")

        ocr = OCRProcessor(interval=0.2)
        ocr.set_region(*rect)
        ocr.start()

        action = ResultsWindow(ocr, rect).run()
        ocr.stop()

        if action == "reselect":
            continue
        break


if __name__ == "__main__":
    main()
