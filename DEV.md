# Speaker Name Extractor — Developer Notes

## Architecture

```
stdin (mp4)
    │
    ▼
Stage 1: Frame extraction          1-extract-frames.sh
    ffmpeg → /tmp/<run>/frames/    5 fps, PNG
    │
    ▼
Stage 2: Corner detection          2-detect-corner.py
    Sample ~100 frames, vote for which corner (TL/TR/BL/BR)
    has the dark Zoom overlay → corner.txt
    │
    ▼
Stage 3: OCR                       3-ocr-frames.py
    For each 5th frame:
      - Crop to corner search box (20% wide × 8% tall)
      - Find dark overlay rectangle by pixel brightness
      - OCR the tight crop with EasyOCR
    → frames.txt   (<frame_number> <text>)
    │
    ▼
Stage 4: Formatting                4-format-output.py
    1-second buckets → majority vote → longest-prefix promotion
    → stdout   (HH:MM:SS Speaker Name)
```

Shared utilities live in `common.py`.

## Tech stack

| Concern | Choice |
|---|---|
| Frame extraction | `ffmpeg` at 5 fps |
| OCR | EasyOCR 1.7.2, CPU-only |
| PyTorch | `torch==2.3.1+cpu` (CPU wheel, avoids 2 GB CUDA build) |
| Image work | Pillow + NumPy |
| Base image | `python:3.11-slim` |

## Key constants (`common.py`)

| Name | Value | Meaning |
|---|---|---|
| `FRAMES_PER_SECOND` | 5 | ffmpeg extraction rate |
| `OCR_FRAME_STRIDE` | 5 | OCR 1 in every 5 frames (1 fps) |
| `CORNER_WIDTH_FRACTION` | 0.20 | Corner search box: 20% of frame width |
| `CORNER_HEIGHT_FRACTION` | 0.08 | Corner search box: 8% of frame height |
| `CORNER_DETECTION_TARGET_SAMPLES` | 100 | Frames sampled for corner voting |
| `_OVERLAY_DARK_PERCENTILE` | 10 | Row/column brightness percentile used for overlay detection |
| `_OVERLAY_DARK_THRESHOLD` | 40 | Brightness below this = Zoom overlay (0–255) |
| `_CONF_THRESHOLD` | 0.4 | Minimum EasyOCR confidence to accept a word |

## Overlay detection

Each OCR frame is first cropped to the corner search box, then
`find_overlay_box_in_corner()` scans rows from the anchor edge inward,
stopping at the first row whose 10th-percentile brightness is ≥ 40.
The same scan runs column-wise on the dark rows to find the right/left edge.
This produces a tight bounding box around Zoom's semi-transparent overlay,
excluding wallpaper and virtual background content.

## Stage 4 bucketing

Frames are grouped into 1-second buckets (5 frames each). Within each bucket:
1. Majority vote selects the most frequent non-empty read.
2. If any reads are prefix-consistent with the majority (one starts the other),
   the longest such read is promoted — handles partial OCR reads like
   "Team" vs "Team Room 3".
3. Consecutive identical speakers are collapsed into one output line.

## Running tests

```bash
pytest tests/ -v
```

Tests that require EasyOCR are skipped if it is not installed.
Tests that require `short.mp4` are skipped if that file is absent.

Tests also run during `docker build` — a failure aborts the image build.

## Docker build notes

EasyOCR is installed with `--no-deps` after CPU-only torch/torchvision to
prevent pip from replacing the CPU build with the default CUDA build.
The EasyOCR English model is pre-downloaded into the image so the container
works without internet access at runtime.
