#!/usr/bin/env python3
# Usage: 2-detect-corner.py <frames_dir> <corner_file>
# Votes across ~100 evenly-spaced samples drawn from all frames to find the
# corner that most consistently holds the name overlay.
# Writes "<corner_name> <left> <upper> <right> <lower>" to <corner_file>.
import sys
from collections import Counter
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from common import (
    corner_boxes, ocr_image, sorted_frames,
    CORNER_DETECTION_TARGET_SAMPLES,
)


def detect_corner(
    frames_dir: Path,
    target_samples: int = CORNER_DETECTION_TARGET_SAMPLES,
) -> tuple:
    """Vote across ~target_samples evenly-spaced frames from the full video
    to find the stable overlay corner.

    Stride is derived as total_frames // target_samples, so sample density
    is consistent regardless of video length. Short videos (where total frames
    < target_samples) get stride=1 and are fully sampled.

    Returns (corner_name, crop_box). Exits non-zero if no corner gets any votes.
    """
    all_frames = sorted_frames(frames_dir)
    if not all_frames:
        print("No frames found in frames directory", file=sys.stderr)
        sys.exit(1)

    with Image.open(all_frames[0]) as first:
        width, height = first.size
    boxes = corner_boxes(width, height)

    stride = max(1, len(all_frames) // target_samples)
    candidates = all_frames[::stride]

    print(
        f"Scanning {len(candidates)} sample frames "
        f"({len(all_frames)} total, stride {stride})...",
        file=sys.stderr,
    )

    votes: Counter = Counter()
    try:
        for i, frame_path in enumerate(candidates, start=1):
            with Image.open(frame_path) as img:
                for corner_name, box in boxes.items():
                    if ocr_image(img.crop(box)):
                        votes[corner_name] += 1
            if i % 10 == 0 or i == len(candidates):
                print(f"  {i}/{len(candidates)} frames scanned, votes so far: {dict(votes)}", file=sys.stderr)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        sys.exit(1)

    if not votes:
        print(
            f"Could not detect name overlay in {len(candidates)} sampled frames",
            file=sys.stderr,
        )
        sys.exit(1)

    winner = votes.most_common(1)[0][0]
    print(f"Corner votes: {dict(votes)} → winner: {winner}", file=sys.stderr)
    return winner, boxes[winner]


def main() -> None:
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} <frames_dir> <corner_file>", file=sys.stderr)
        sys.exit(1)

    frames_dir = Path(sys.argv[1])
    corner_file = Path(sys.argv[2])

    corner_name, box = detect_corner(frames_dir)
    corner_file.write_text(f"{corner_name} {box[0]} {box[1]} {box[2]} {box[3]}\n")
    print(f"Written to {corner_file}", file=sys.stderr)


if __name__ == "__main__":
    main()
