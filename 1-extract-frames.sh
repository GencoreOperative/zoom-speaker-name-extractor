#!/bin/bash
# Usage: extract_frames.sh <video_file> <output_dir>
# Extracts frames at 5 fps from <video_file> into <output_dir>/frame_XXXXXXXX.png
# All ffmpeg output goes to stderr; exits non-zero on failure.
set -euo pipefail

VIDEO="$1"
OUTPUT_DIR="$2"

ffmpeg -i "$VIDEO" -vf "fps=5" "$OUTPUT_DIR/frame_%08d.png"
