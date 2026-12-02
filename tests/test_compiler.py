"""Tests for orientation detection and framing parameter resolution."""

from pathlib import Path
import pytest

from compiler import resolve_orientation_params
from config import BuildConfig, ORIENTATION_PRESETS


def _make_config(**overrides: object) -> BuildConfig:
    """Builds a default BuildConfig instance for testing."""
    defaults: dict[str, object] = {
        "video_path": Path("clip.mp4"),
        "output_path": Path("clip.ascii"),
        "cols": None,
        "fps": 15,
        "aspect": None,
        "gamma": 0.90,
        "saturation": 1.25,
        "min_boost": 0.15,
        "sharpen": True,
        "clean_ramp": False,
        "orientation": "auto",
    }
    defaults.update(overrides)
    return BuildConfig(**defaults)  # type: ignore[arg-type]


def test_auto_orientation_detects_landscape_and_portrait() -> None:
    """Verifies automatic orientation inference from source dimensions."""
    cfg = _make_config(orientation="auto")

    assert resolve_orientation_params(cfg, 1920, 1080) == (
        "landscape",
        ORIENTATION_PRESETS["landscape"].cols,
        ORIENTATION_PRESETS["landscape"].aspect,
    )
    assert resolve_orientation_params(cfg, 1080, 1920) == (
        "portrait",
        ORIENTATION_PRESETS["portrait"].cols,
        ORIENTATION_PRESETS["portrait"].aspect,
    )


def test_explicit_cols_and_aspect_override_orientation_preset() -> None:
    """Ensures explicit cols and aspect override orientation preset defaults."""
    cfg = _make_config(orientation="portrait", cols=90, aspect=0.44)
    orientation, cols, aspect = resolve_orientation_params(cfg, 1080, 1920)

    assert orientation == "portrait"
    assert cols == 90
    assert aspect == 0.44


@pytest.mark.parametrize("bad_cols", [0, -10])
def test_non_positive_cols_raises_value_error(bad_cols: int) -> None:
    """Rejects zero or negative column counts."""
    cfg = _make_config(orientation="landscape", cols=bad_cols)
    with pytest.raises(ValueError):
        resolve_orientation_params(cfg, 1280, 720)
