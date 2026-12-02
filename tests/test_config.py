"""Tests for visual presets and CLI configuration resolution."""

from argparse import Namespace
from pathlib import Path

from build import resolve_config
from config import VISUAL_PRESETS


def _make_args(**overrides: object) -> Namespace:
    """Builds a base Namespace with default CLI values and optional overrides."""
    defaults: dict[str, object] = {
        "video": "input.mp4",
        "output": "out.ascii",
        "preset": "default",
        "orientation": "auto",
        "start": None,
        "duration": None,
        "cols": None,
        "fps": 15,
        "aspect": None,
        "gamma": None,
        "saturation": None,
        "min_boost": None,
        "no_sharpen": False,
        "clean_ramp": False,
        "detailed_ramp": False,
    }
    defaults.update(overrides)
    return Namespace(**defaults)


def test_preset_applies_visual_defaults() -> None:
    """Ensures a selected preset populates visual parameters when not overridden."""
    config = resolve_config(_make_args(preset="anime"))
    anime = VISUAL_PRESETS["anime"]

    assert config.video_path == Path("input.mp4")
    assert config.output_path == Path("out.ascii")
    assert config.gamma == anime.gamma
    assert config.saturation == anime.saturation
    assert config.min_boost == anime.min_boost
    assert config.sharpen is anime.sharpen
    assert config.clean_ramp is anime.clean_ramp


def test_explicit_cli_flags_override_preset() -> None:
    """Ensures explicit CLI arguments take precedence over preset values."""
    config = resolve_config(
        _make_args(
            preset="movie",
            gamma=1.05,
            saturation=1.40,
            min_boost=0.05,
            no_sharpen=True,
            clean_ramp=True,
        )
    )

    assert config.gamma == 1.05
    assert config.saturation == 1.40
    assert config.min_boost == 0.05
    assert config.sharpen is False
    assert config.clean_ramp is True
