"""Tests for stage 4: output formatting (4-format-output.py)."""
import sys
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


def _load(filename):
    root = Path(__file__).parent.parent
    spec = spec_from_file_location("stage4", root / filename)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

stage4 = _load("4-format-output.py")
process_frames = stage4.process_frames
bucket_frames = stage4.bucket_frames
frame_to_timestamp = stage4.frame_to_timestamp


def _lines(*entries):
    """Build frames.txt lines from (frame_number, speaker) pairs."""
    return [f"{n} {s}\n" for n, s in entries]


# ---------------------------------------------------------------------------
# frame_to_timestamp
# ---------------------------------------------------------------------------

def test_first_frame_is_zero():
    assert frame_to_timestamp(1) == "0:00:00"

def test_timestamp_at_5fps():
    assert frame_to_timestamp(6) == "0:00:01"

def test_timestamp_at_one_minute():
    assert frame_to_timestamp(301) == "0:01:00"

def test_timestamp_at_one_hour():
    assert frame_to_timestamp(18001) == "1:00:00"


# ---------------------------------------------------------------------------
# bucket_frames — 1-second bucketing and majority vote
# ---------------------------------------------------------------------------

def test_bucket_single_frame():
    result = bucket_frames(_lines((1, "Alice")))
    assert result == [(1, "Alice")]

def test_bucket_majority_wins():
    # 3 frames in same second: Alice x2, Bob x1 → Alice wins
    lines = _lines((1, "Alice"), (2, "Bob"), (3, "Alice"))
    first_frame, winner = bucket_frames(lines)[0]
    assert winner == "Alice"

def test_bucket_empty_second_yields_empty():
    lines = _lines((1, ""), (2, ""), (3, ""))
    first_frame, winner = bucket_frames(lines)[0]
    assert winner == ""

def test_bucket_mixed_empty_and_text():
    # 2 empty, 3 with text — text majority wins
    lines = _lines((1, ""), (2, ""), (3, "Alice"), (4, "Alice"), (5, "Alice"))
    _, winner = bucket_frames(lines)[0]
    assert winner == "Alice"

def test_bucket_groups_by_second():
    # frames 1-5 = second 0, frames 6-10 = second 1 (at 5fps)
    lines = _lines(*[(i, "Alice") for i in range(1, 6)] +
                    [(i, "Bob") for i in range(6, 11)])
    buckets = bucket_frames(lines)
    assert len(buckets) == 2
    assert buckets[0][1] == "Alice"
    assert buckets[1][1] == "Bob"

def test_bucket_oscillation_suppressed():
    # Alternating Alice/Alice-Room within one second → majority is the longer name
    lines = _lines((1, "Alice"), (2, "Alice Room"), (3, "Alice"),
                   (4, "Alice Room"), (5, "Alice Room"))
    _, winner = bucket_frames(lines)[0]
    assert winner == "Alice Room"

def test_bucket_partial_read_promoted_to_longest():
    # "Team" wins the vote (3 vs 2) but "Team Room 3" is prefix-consistent →
    # longest prefix-consistent reading should win
    lines = _lines(
        (1, "Team"),
        (2, "Team"),
        (3, "Team"),
        (4, "Team Room"),
        (5, "Team Room 3"),
    )
    _, winner = bucket_frames(lines)[0]
    assert winner == "Team Room 3"

def test_bucket_unrelated_minority_not_promoted():
    # "Alice" wins the vote; "Bob" is not prefix-consistent → Alice retained
    lines = _lines((1, "Alice"), (2, "Alice"), (3, "Alice"), (4, "Bob"))
    _, winner = bucket_frames(lines)[0]
    assert winner == "Alice"


# ---------------------------------------------------------------------------
# process_frames — deduplication on top of bucketed output
# ---------------------------------------------------------------------------

def test_single_speaker_emits_one_line():
    assert process_frames(_lines((1, "Alice"), (2, "Alice"), (3, "Alice"))) == ["0:00:00 Alice"]

def test_speaker_change_emits_new_line():
    # Two separate seconds
    lines = _lines(*[(i, "Alice") for i in range(1, 6)] +
                    [(i, "Bob") for i in range(6, 11)])
    result = process_frames(lines)
    assert result == ["0:00:00 Alice", "0:00:01 Bob"]

def test_timestamp_reflects_frame_number():
    # Alice for 30 frames (6 seconds), then Bob
    lines = _lines(*[(i, "Alice") for i in range(1, 31)] + [(31, "Bob")])
    result = process_frames(lines)
    assert result[0] == "0:00:00 Alice"
    assert result[1] == "0:00:06 Bob"

def test_empty_seconds_suppressed():
    assert process_frames(_lines((1, ""), (2, ""), (3, ""))) == []

def test_empty_after_speaker_does_not_emit():
    lines = _lines(*[(i, "Alice") for i in range(1, 6)] + [(6, "")])
    assert process_frames(lines) == ["0:00:00 Alice"]

def test_speaker_returning_after_gap_emits_again():
    # Alice, then a blank second, then Alice again
    lines = _lines(*[(i, "Alice") for i in range(1, 6)] +
                    [(i, "") for i in range(6, 11)] +
                    [(i, "Alice") for i in range(11, 16)])
    result = process_frames(lines)
    assert result == ["0:00:00 Alice", "0:00:02 Alice"]

def test_empty_input():
    assert process_frames([]) == []

def test_line_with_no_text_field():
    assert process_frames(["5\n"]) == []
