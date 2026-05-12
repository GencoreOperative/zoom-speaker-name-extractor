#!/bin/bash
# Pipeline entry point. Reads an mp4 from stdin, runs all four stages.
# Speaker output goes to stdout; everything else to stderr.
# Ctrl+C (SIGINT) or SIGTERM cleanly kills the current stage and exits.
set -euo pipefail

WORK_DIR=$(mktemp -d /tmp/scrum_names_XXXXXX)

cleanup() {
    echo "" >&2
    echo "Interrupted — cleaning up..." >&2
    rm -rf "$WORK_DIR"
    exit 1
}
trap cleanup INT TERM
trap 'rm -rf "$WORK_DIR"' EXIT

VIDEO="$WORK_DIR/input.mp4"
FRAMES_DIR="$WORK_DIR/frames"
CORNER_FILE="$WORK_DIR/corner.txt"
FRAMES_TXT="$WORK_DIR/frames.txt"
mkdir "$FRAMES_DIR"

echo "Reading video from stdin..." >&2
cat > "$VIDEO"

echo "--- Stage 1: extracting frames ---" >&2
/app/1-extract-frames.sh "$VIDEO" "$FRAMES_DIR"

echo "--- Stage 2: detecting overlay corner ---" >&2
python3 /app/2-detect-corner.py "$FRAMES_DIR" "$CORNER_FILE"

echo "--- Stage 3: OCR ---" >&2
python3 /app/3-ocr-frames.py "$FRAMES_DIR" "$CORNER_FILE" "$FRAMES_TXT"

echo "--- Stage 4: formatting output ---" >&2
python3 /app/4-format-output.py "$FRAMES_TXT"
