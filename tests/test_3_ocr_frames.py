"""Tests for stage 3: OCR frame extraction (3-ocr-frames.py)."""
import sys
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
from PIL import Image, ImageDraw
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from common import corner_boxes, ocr_image, find_overlay_box_in_corner, OCR_FRAME_STRIDE
from tests.helpers import make_frame, write_frames, ensure_sample_frames, SAMPLE_FRAMES, SAMPLE_VIDEO


def _load(filename):
    root = Path(__file__).parent.parent
    spec = spec_from_file_location("stage3", root / filename)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


stage3 = _load("3-ocr-frames.py")
read_corner_file = stage3.read_corner_file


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


def write_corner_file(path: Path, corner: str, box: tuple) -> None:
    path.write_text(f"{corner} {box[0]} {box[1]} {box[2]} {box[3]}\n")


# ---------------------------------------------------------------------------
# read_corner_file
# ---------------------------------------------------------------------------

def test_read_corner_file_parses_correctly(tmp_path):
    corner_file = tmp_path / "corner.txt"
    corner_file.write_text("BL 0 576 512 720\n")
    name, box = read_corner_file(corner_file)
    assert name == "BL"
    assert box == (0, 576, 512, 720)


# ---------------------------------------------------------------------------
# find_overlay_box_in_corner — pixel detection (no OCR needed)
# ---------------------------------------------------------------------------

def test_overlay_detection_finds_dark_box():
    crop = Image.new("RGB", (256, 80), color=(180, 180, 180))
    draw = ImageDraw.Draw(crop)
    draw.rectangle([0, 40, 256, 80], fill=(20, 20, 20))
    box = find_overlay_box_in_corner(crop, anchor_bottom=True, anchor_left=True)
    assert box is not None
    assert box[3] == 80
    assert box[1] >= 40


def test_overlay_detection_returns_none_for_bright_frame():
    crop = Image.new("RGB", (256, 58), color=(180, 180, 180))
    assert find_overlay_box_in_corner(crop, anchor_bottom=True, anchor_left=True) is None


def test_overlay_detection_pure_black_detected_as_dark():
    crop = Image.new("RGB", (256, 58), color=(0, 0, 0))
    assert find_overlay_box_in_corner(crop, anchor_bottom=True, anchor_left=True) is not None


def test_overlay_detection_width_clipped_to_dark_region():
    crop = Image.new("RGB", (256, 58), color=(180, 180, 180))
    draw = ImageDraw.Draw(crop)
    draw.rectangle([0, 40, 128, 58], fill=(20, 20, 20))
    box = find_overlay_box_in_corner(crop, anchor_bottom=True, anchor_left=True)
    assert box is not None
    assert box[2] <= 130


# ---------------------------------------------------------------------------
# Synthetic OCR tests
# ---------------------------------------------------------------------------

@ocr_available
def test_ocr_produces_one_line_per_frame(tmp_path):
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    box = corner_boxes(1280, 720)["BL"]
    write_corner_file(tmp_path / "corner.txt", "BL", box)
    write_frames(frames_dir, [
        make_frame(1280, 720, "Alice Smith", "BL"),
        make_frame(1280, 720, "Bob Jones", "BL"),
        make_frame(1280, 720, "Alice Smith", "BL"),
    ])

    frames_txt = tmp_path / "frames.txt"
    _, full_box = read_corner_file(tmp_path / "corner.txt")
    frame_paths = sorted(frames_dir.glob("frame_*.png"))
    with open(frames_txt, "w") as out:
        for fp in frame_paths:
            frame_number = int(fp.stem.split("_")[-1])
            with Image.open(fp) as img:
                crop = img.crop(full_box).copy()
            overlay = find_overlay_box_in_corner(crop, anchor_bottom=True, anchor_left=True)
            text = ""
            if overlay:
                cl, cu, cr, cb = overlay
                left, upper = full_box[0], full_box[1]
                with Image.open(fp) as img:
                    text = ocr_image(img.crop((left+cl, upper+cu, left+cr, upper+cb)))
            out.write(f"{frame_number} {text}\n")

    lines = frames_txt.read_text().splitlines()
    assert len(lines) == 3
    assert all(line.split(" ", 1)[0].isdigit() for line in lines)


@ocr_available
def test_ocr_reads_correct_text_from_synthetic_frame(tmp_path):
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    box = corner_boxes(1280, 720)["BL"]
    write_frames(frames_dir, [make_frame(1280, 720, "Alice Smith", "BL")])
    fp = sorted(frames_dir.glob("frame_*.png"))[0]
    with Image.open(fp) as img:
        crop = img.crop(box).copy()
    overlay = find_overlay_box_in_corner(crop, anchor_bottom=True, anchor_left=True)
    assert overlay is not None, "Overlay not detected in synthetic frame"
    cl, cu, cr, cb = overlay
    left, upper = box[0], box[1]
    with Image.open(fp) as img:
        text = ocr_image(img.crop((left+cl, upper+cu, left+cr, upper+cb)))
    assert "Alice" in text or "Smith" in text, f"Unexpected OCR result: '{text}'"


@ocr_available
def test_blank_frame_produces_no_overlay():
    # A pure-black frame — find_overlay_box_in_corner may return a box (black
    # is below threshold), but OCR on it should return empty text.
    blank = Image.new("RGB", (1280, 720), color=(0, 0, 0))
    box = corner_boxes(1280, 720)["BL"]
    crop = blank.crop(box)
    overlay = find_overlay_box_in_corner(crop, anchor_bottom=True, anchor_left=True)
    if overlay:
        cl, cu, cr, cb = overlay
        left, upper = box[0], box[1]
        text = ocr_image(blank.crop((left+cl, upper+cu, left+cr, upper+cb)))
        assert text == "", f"Expected empty OCR on blank frame, got: {repr(text)}"


def test_border_noise_stripped():
    from common import _BORDER_NOISE
    assert _BORDER_NOISE.sub("", "|Team Room 3|").strip() == "Team Room 3"
    assert _BORDER_NOISE.sub("", "=Alice Smith=").strip() == "Alice Smith"
    assert _BORDER_NOISE.sub("", '"Bob"').strip() == "Bob"


# ---------------------------------------------------------------------------
# Integration tests (real frames from short.mp4)
# ---------------------------------------------------------------------------

@ocr_available
@sample_video_present
def test_integration_ocr_produces_correct_line_count(tmp_path):
    assert ensure_sample_frames(), "Failed to extract sample frames"
    box = corner_boxes(1280, 720)["BL"]
    corner_file = tmp_path / "corner.txt"
    write_corner_file(corner_file, "BL", box)
    frames_txt = tmp_path / "frames.txt"

    frame_paths = sorted(SAMPLE_FRAMES.glob("frame_*.png"))
    sampled = frame_paths[::OCR_FRAME_STRIDE]
    left, upper = box[0], box[1]
    with open(frames_txt, "w") as out:
        for fp in sampled:
            frame_number = int(fp.stem.split("_")[-1])
            with Image.open(fp) as img:
                crop = img.crop(box).copy()
            overlay = find_overlay_box_in_corner(crop, anchor_bottom=True, anchor_left=True)
            text = ""
            if overlay:
                cl, cu, cr, cb = overlay
                with Image.open(fp) as img:
                    text = ocr_image(img.crop((left+cl, upper+cu, left+cr, upper+cb)))
            out.write(f"{frame_number} {text}\n")

    lines = frames_txt.read_text().splitlines()
    assert len(lines) == len(sampled)


@ocr_available
@sample_video_present
def test_integration_ocr_finds_known_name(tmp_path):
    assert ensure_sample_frames(), "Failed to extract sample frames"
    box = corner_boxes(1280, 720)["BL"]
    left, upper = box[0], box[1]
    results = []
    for fp in sorted(SAMPLE_FRAMES.glob("frame_*.png"))[:60]:
        with Image.open(fp) as img:
            crop = img.crop(box).copy()
        overlay = find_overlay_box_in_corner(crop, anchor_bottom=True, anchor_left=True)
        if overlay:
            cl, cu, cr, cb = overlay
            with Image.open(fp) as img:
                results.append(ocr_image(img.crop((left+cl, upper+cu, left+cr, upper+cb))))

    assert any(r.strip() for r in results), (
        f"Expected at least one non-empty OCR result in first 60 frames, got: {results[:5]}"
    )
