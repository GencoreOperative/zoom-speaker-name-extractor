# Speaker Name Extractor

Reads a Zoom meeting recording (MP4) from stdin and writes a timestamped speaker list to stdout.

```
00:00:00 Jane Smith
00:04:32 Engineering Team
01:35:00 Product Team Room 3
```

## Requirements

- Docker

## Build

```bash
make build
```

The first build takes several minutes — it downloads CPU-only PyTorch and pre-bakes the EasyOCR English model into the image so the container works offline.

## Run

```bash
cat meeting.mp4 | docker run -i speaker-extractor
```

Progress messages go to stderr; only the speaker list goes to stdout.

```bash
# Save to a file
cat meeting.mp4 | docker run -i speaker-extractor > speakers.txt

# Suppress progress
cat meeting.mp4 | docker run -i speaker-extractor 2>/dev/null
```

The Makefile has a convenience target that runs against `short.mp4`:

```bash
make run-short
```

## Assumptions

- **Zoom speaker view** — one active speaker fills the frame.
- **Name overlay** — Zoom's near-black semi-transparent name bar appears in one corner of the video (typically bottom-left). The pipeline auto-detects which corner.
- **1280 × 720 video** — the corner search box is sized as a fraction of the frame, so other resolutions work but 1280 × 720 has been tested.
- **Standard frame rates** — the pipeline extracts at 5 fps and OCRs 1 in every 5 frames (1 fps effective OCR rate).

## How it works

The pipeline has four stages, all running inside the container:

| Stage | Script | What it does |
|---|---|---|
| 1 | `1-extract-frames.sh` | Runs `ffmpeg` to extract frames at 5 fps into PNG files |
| 2 | `2-detect-corner.py` | Samples ~100 frames, votes on which corner has the name overlay |
| 3 | `3-ocr-frames.py` | For each sampled frame, detects the dark overlay rectangle by pixel brightness, then OCRs it with EasyOCR |
| 4 | `4-format-output.py` | Groups frames into 1-second buckets, picks the majority read per bucket, deduplicates consecutive identical speakers |

Stage 3 uses a pixel-brightness test to find the exact bounds of Zoom's near-black overlay on each frame. This prevents wallpaper or virtual background images from leaking into the OCR crop.

## Development

Run the test suite on the host (requires `easyocr` installed locally):

```bash
pip install easyocr Pillow
pytest tests/ -v
```

Tests that require `easyocr` are automatically skipped when it is not installed. Integration tests that require `short.mp4` are skipped when that file is absent.

Tests also run automatically during `make build` — a failing test aborts the image build.
