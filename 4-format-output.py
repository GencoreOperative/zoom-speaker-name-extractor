#!/usr/bin/env python3
# Usage: 4-format-output.py <frames_txt>
# Reads frames.txt and writes deduplicated "HH:MM:SS speaker" lines to stdout.
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import FRAMES_PER_SECOND


def frame_to_timestamp(frame_number: int) -> str:
    seconds = (frame_number - 1) / FRAMES_PER_SECOND
    return str(timedelta(seconds=int(seconds)))


def bucket_frames(lines) -> list:
    """Group frames into 1-second buckets and return (first_frame, majority_text)
    for each bucket. The majority vote within the bucket suppresses single-frame
    OCR noise. An all-empty bucket yields (first_frame, '').
    """
    buckets = {}  # second_index -> {first_frame, texts[]}
    for line in lines:
        parts = line.rstrip("\n").split(" ", 1)
        frame_number = int(parts[0])
        text = parts[1].strip() if len(parts) > 1 else ""
        second = (frame_number - 1) // FRAMES_PER_SECOND
        if second not in buckets:
            buckets[second] = {"first_frame": frame_number, "texts": []}
        if text:
            buckets[second]["texts"].append(text)

    result = []
    for second in sorted(buckets):
        b = buckets[second]
        texts = b["texts"]
        majority = Counter(texts).most_common(1)[0][0] if texts else ""
        if majority:
            # Prefer the longest prefix-consistent reading over a partial one.
            # e.g. "Team" wins the vote but "Team Room 3" is also present →
            # use "Team Room 3" because it is a superset of the majority.
            consistent = [t for t in texts if t.startswith(majority) or majority.startswith(t)]
            majority = max(consistent, key=len)
        result.append((b["first_frame"], majority))
    return result


def process_frames(lines) -> list:
    """Convert frames.txt lines into deduplicated 'HH:MM:SS speaker' strings."""
    output = []
    current_speaker = None
    for frame_number, speaker in bucket_frames(lines):
        if not speaker:
            current_speaker = None
        elif speaker != current_speaker:
            current_speaker = speaker
            output.append(f"{frame_to_timestamp(frame_number)} {speaker}")
    return output


def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <frames_txt>", file=sys.stderr)
        sys.exit(1)

    with open(sys.argv[1]) as f:
        for line in process_frames(f):
            print(line, flush=True)


if __name__ == "__main__":
    main()
