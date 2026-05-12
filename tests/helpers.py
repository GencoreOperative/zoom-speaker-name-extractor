"""Shared test helpers: synthetic frame generation and sample frame extraction."""
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent.parent))
from common import corner_boxes

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE_FRAMES = FIXTURES / "sample_frames"
SAMPLE_VIDEO = Path(__file__).parent.parent / "short.mp4"


def make_frame(width: int, height: int, text: str, corner: str) -> Image.Image:
    """Synthetic frame: white text on a pure-black background in one corner.

    Pure black background ensures the threshold step produces no hallucinations
    outside the text region.
    """
    img = Image.new("RGB", (width, height), color=(0, 0, 0))
    box = corner_boxes(width, height)[corner]
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=18)
    draw.text((box[0] + 6, box[1] + 8), text, fill=(255, 255, 255), font=font)
    return img


def make_frame_with_wallpaper(width: int, height: int, text: str, corner: str) -> Image.Image:
    """Synthetic frame simulating a virtual-background wallpaper with text
    bleeding into the upper portion of the corner crop.

    The corner crop region is split: the top half is a bright area with
    distracting text (simulating a wallpaper), and the bottom half is a dark
    overlay with the real name in white.
    """
    img = Image.new("RGB", (width, height), color=(30, 30, 30))
    box = corner_boxes(width, height)[corner]
    left, upper, right, lower = box
    crop_h = lower - upper
    overlay_top = upper + crop_h // 2  # dark overlay starts halfway down

    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=18)

    # Bright wallpaper region with distracting text in upper half of crop
    draw.rectangle([left, upper, right, overlay_top], fill=(160, 160, 160))
    draw.text((left + 4, upper + 4), "BACKGROUND", fill=(200, 220, 255), font=font)

    # Dark name overlay in the bottom half
    draw.rectangle([left, overlay_top, right, lower], fill=(20, 20, 20))
    draw.text((left + 6, overlay_top + 4), text, fill=(255, 255, 255), font=font)

    return img


def write_frames(directory: Path, images: list) -> None:
    for i, img in enumerate(images, start=1):
        img.save(directory / f"frame_{i:08d}.png")


def ensure_sample_frames() -> bool:
    """Extract frames from short.mp4 into tests/fixtures/sample_frames/ if needed."""
    if not SAMPLE_VIDEO.exists():
        return False
    if SAMPLE_FRAMES.exists() and any(SAMPLE_FRAMES.glob("frame_*.png")):
        return True
    SAMPLE_FRAMES.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["ffmpeg", "-i", str(SAMPLE_VIDEO), "-vf", "fps=5",
         str(SAMPLE_FRAMES / "frame_%08d.png"), "-hide_banner", "-loglevel", "error"],
        check=False,
    )
    return result.returncode == 0
