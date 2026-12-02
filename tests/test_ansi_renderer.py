"""Tests for vectorized RGB-to-ANSI TrueColor frame rendering."""

import numpy as np

from ansi_renderer import frame_to_ansi
from config import CLEAN_RAMP


def test_frame_to_ansi_renders_rows_and_resets_each_line() -> None:
    """Verifies row count, TrueColor SGR prefix, and per-line reset sequence."""
    frame = np.full((4, 6, 3), 128, dtype=np.uint8)
    ramp = np.array(list(CLEAN_RAMP), dtype="<U1")

    rendered = frame_to_ansi(
        frame_rgb=frame,
        gamma=1.0,
        saturation=1.0,
        min_boost=0.0,
        ramp_array=ramp,
    )
    lines = rendered.split("\n")

    assert len(lines) == 4
    assert all(line.startswith("\033[38;2;128;128;128m") for line in lines)
    assert all(line.endswith("\033[0m") for line in lines)
    # Identical adjacent pixels in a solid frame should emit only one color tag per row
    assert all(line.count("\033[38;2;") == 1 for line in lines)
