import re
from pathlib import Path
import numpy as np
from PIL import Image
import easyocr

# Matches any run of non-alphanumeric, non-space characters at start or end
_BORDER_NOISE = re.compile(r'^[^A-Za-z0-9]+|[^A-Za-z0-9]+$')

FRAMES_PER_SECOND = 5
# OCR is run on every Nth frame; derived so we sample at most 1 time per second
OCR_SAMPLES_PER_SECOND = 1
OCR_FRAME_STRIDE = max(1, FRAMES_PER_SECOND // OCR_SAMPLES_PER_SECOND)
CORNER_WIDTH_FRACTION = 0.20
CORNER_HEIGHT_FRACTION = 0.08
# Target number of frames to sample across the full video for corner detection;
# stride is derived as total_frames // target_samples
CORNER_DETECTION_TARGET_SAMPLES = 100

# Module-level reader — loaded once, reused for every frame.
# gpu=False: portable across CPU-only Docker environments.
_reader = easyocr.Reader(["en"], gpu=False, verbose=False)
_CONF_THRESHOLD = 0.4


def corner_boxes(width: int, height: int) -> dict:
    cw = int(width * CORNER_WIDTH_FRACTION)
    ch = int(height * CORNER_HEIGHT_FRACTION)
    return {
        "TL": (0,          0,           cw,    ch),
        "TR": (width - cw, 0,           width, ch),
        "BL": (0,          height - ch, cw,    height),
        "BR": (width - cw, height - ch, width, height),
    }


def _readtext(img: Image.Image) -> str:
    """Run EasyOCR on a Pillow image; return cleaned text or ''."""
    arr = np.array(img)
    results = _reader.readtext(arr, detail=1, paragraph=False)
    words = [text for (_bbox, text, conf) in results if conf >= _CONF_THRESHOLD]
    return _BORDER_NOISE.sub("", " ".join(words)).strip()


def ocr_image(img: Image.Image) -> str:
    """OCR a Pillow image at full size."""
    return _readtext(img)


# Zoom's name overlay is a solid near-black rectangle.
# 10th-percentile brightness per row/column captures the dark background
# while ignoring bright white text pixels.
_OVERLAY_DARK_PERCENTILE = 10
_OVERLAY_DARK_THRESHOLD = 40


def find_overlay_box_in_corner(
    crop: Image.Image,
    anchor_bottom: bool = True,
    anchor_left: bool = True,
) -> tuple | None:
    """Find the Zoom name overlay bounding box within a corner crop.

    Zoom's overlay is a solid near-black rectangle. Detects it by scanning
    rows/columns from the anchor edge and stopping when the 10th-percentile
    brightness (which reflects background colour, ignoring white text) rises
    above the dark threshold. Returns (left, upper, right, lower) relative to
    the crop, or None if no dark region is found.
    """
    arr = np.array(crop.convert('L'))
    h, w = arr.shape

    # --- Height: scan from anchor edge to find contiguous dark rows ---
    dark_rows = []
    for r in (range(h - 1, -1, -1) if anchor_bottom else range(h)):
        if np.percentile(arr[r], _OVERLAY_DARK_PERCENTILE) < _OVERLAY_DARK_THRESHOLD:
            dark_rows.append(r)
        elif dark_rows:
            break  # left the contiguous dark region

    if not dark_rows:
        return None

    overlay_top = min(dark_rows)
    overlay_bottom = max(dark_rows) + 1

    # --- Width: scan from anchor edge within the overlay rows ---
    sub = arr[overlay_top:overlay_bottom, :]
    dark_cols = []
    for c in (range(w) if anchor_left else range(w - 1, -1, -1)):
        if np.percentile(sub[:, c], _OVERLAY_DARK_PERCENTILE) < _OVERLAY_DARK_THRESHOLD:
            dark_cols.append(c)
        elif dark_cols:
            break

    overlay_left = min(dark_cols) if dark_cols else 0
    overlay_right = max(dark_cols) + 1 if dark_cols else w

    return (overlay_left, overlay_top, overlay_right, overlay_bottom)


def sorted_frames(frames_dir: Path) -> list:
    return sorted(frames_dir.glob("frame_*.png"))
