#!/usr/bin/env python3
# Usage: 3-ocr-frames.py <frames_dir> <corner_file> <frames_txt>
# For each sampled frame, detects the Zoom overlay box by pixel brightness
# and OCRs it. Frames where no overlay is detected are written as blank lines.
# Output format: one line per sampled frame: "<frame_number> <ocr_text>"
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from common import find_overlay_box_in_corner, ocr_image, sorted_frames, OCR_FRAME_STRIDE


def read_corner_file(corner_file: Path) -> tuple:
    parts = corner_file.read_text().split()
    # parts: corner_name left upper right lower
    return parts[0], (int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4]))


def main() -> None:
    if len(sys.argv) != 4:
        print(f"Usage: {sys.argv[0]} <frames_dir> <corner_file> <frames_txt>", file=sys.stderr)
        sys.exit(1)

    frames_dir = Path(sys.argv[1])
    corner_file = Path(sys.argv[2])
    frames_txt = Path(sys.argv[3])

    corner_name, full_box = read_corner_file(corner_file)
    anchor_bottom = corner_name.startswith("B")
    anchor_left = corner_name.endswith("L")
    print(f"Using corner {corner_name}, search box {full_box}", file=sys.stderr)

    all_frames = sorted_frames(frames_dir)
    sampled = all_frames[::OCR_FRAME_STRIDE]
    print(
        f"OCR-ing {len(sampled)} of {len(all_frames)} frames "
        f"(every {OCR_FRAME_STRIDE})...",
        file=sys.stderr,
    )

    left, upper, right, lower = full_box
    try:
        with open(frames_txt, "w") as out:
            for i, frame_path in enumerate(sampled, start=1):
                frame_number = int(frame_path.stem.split("_")[-1])
                text = ""
                with Image.open(frame_path) as img:
                    crop = img.crop(full_box).copy()
                overlay = find_overlay_box_in_corner(crop, anchor_bottom, anchor_left)
                if overlay:
                    cl, cu, cr, cb = overlay
                    tight_box = (left + cl, upper + cu, left + cr, upper + cb)
                    with Image.open(frame_path) as img:
                        text = ocr_image(img.crop(tight_box))
                out.write(f"{frame_number} {text}\n")
                if i % 100 == 0 or i == len(sampled):
                    print(f"  {i}/{len(sampled)}", file=sys.stderr)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        sys.exit(1)

    print(f"Written to {frames_txt}", file=sys.stderr)


if __name__ == "__main__":
    main()
