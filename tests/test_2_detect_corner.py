"""Tests for stage 2: corner detection (2-detect-corner.py)."""
import sys
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
from PIL import Image
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from common import corner_boxes, ocr_image
from tests.helpers import make_frame, write_frames, ensure_sample_frames, SAMPLE_FRAMES, SAMPLE_VIDEO


def _load(filename):
    root = Path(__file__).parent.parent
    spec = spec_from_file_location("stage2", root / filename)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

detect_corner = _load("2-detect-corner.py").detect_corner

def _easyocr_available():
    try:
        import easyocr  # noqa: F401
        return True
    except ImportError:
        return False

ocr_available = pytest.mark.skipif(
    not _easyocr_available(),
    reason="easyocr not installed",
)
sample_video_present = pytest.mark.skipif(
    not SAMPLE_VIDEO.exists(), reason="short.mp4 not present",
)


# ---------------------------------------------------------------------------
# Synthetic tests
# Small frame counts (< target_samples) get stride=1 automatically, so no
# parameter overrides needed.
# ---------------------------------------------------------------------------

@ocr_available
@pytest.mark.parametrize("corner", ["TL", "TR", "BL", "BR"])
def test_detects_correct_corner(tmp_path, corner):
    write_frames(tmp_path, [make_frame(1280, 720, "Alice Smith", corner)])
    detected, _ = detect_corner(tmp_path)
    assert detected == corner


@ocr_available
def test_returns_correct_crop_box(tmp_path):
    write_frames(tmp_path, [make_frame(1280, 720, "Carol White", "TR")])
    _, box = detect_corner(tmp_path)
    assert box == corner_boxes(1280, 720)["TR"]


@ocr_available
def test_voting_picks_majority_corner(tmp_path):
    # BL appears twice, TL once — BL should win the vote
    write_frames(tmp_path, [
        make_frame(1280, 720, "Alice Smith", "TL"),
        make_frame(1280, 720, "Alice Smith", "BL"),
        make_frame(1280, 720, "Alice Smith", "BL"),
    ])
    detected, _ = detect_corner(tmp_path)
    assert detected == "BL"


@ocr_available
def test_exits_when_no_overlay_found(tmp_path):
    write_frames(tmp_path, [Image.new("RGB", (1280, 720))] * 5)
    with pytest.raises(SystemExit) as exc_info:
        detect_corner(tmp_path)
    assert exc_info.value.code != 0


def test_exits_on_empty_frames_dir(tmp_path):
    with pytest.raises(SystemExit) as exc_info:
        detect_corner(tmp_path)
    assert exc_info.value.code != 0


def test_stride_derivation():
    # 1000 frames, target 100 → stride 10; 50 frames, target 100 → stride 1
    from common import CORNER_DETECTION_TARGET_SAMPLES
    assert max(1, 1000 // CORNER_DETECTION_TARGET_SAMPLES) == 10
    assert max(1,   50 // CORNER_DETECTION_TARGET_SAMPLES) == 1


# ---------------------------------------------------------------------------
# Integration tests (real frames from short.mp4)
# 300 frames total, target 100 → stride 3 → ~100 samples across the full video.
# ---------------------------------------------------------------------------

@ocr_available
@sample_video_present
def test_integration_detects_bl_corner():
    assert ensure_sample_frames(), "Failed to extract sample frames"
    corner, _ = detect_corner(SAMPLE_FRAMES)
    assert corner == "BL", f"Expected BL, got {corner}"


@ocr_available
@sample_video_present
def test_integration_ocr_reads_name():
    assert ensure_sample_frames(), "Failed to extract sample frames"
    _, box = detect_corner(SAMPLE_FRAMES)
    results = [ocr_image(Image.open(fp).crop(box)) for fp in sorted(SAMPLE_FRAMES.glob("frame_*.png"))[:60]]
    non_empty = [r for r in results if r]
    assert non_empty, "No OCR text found in first 60 frames"
    assert non_empty, f"Expected at least one OCR result in first 60 frames, got nothing"
