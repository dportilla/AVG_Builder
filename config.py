"""Configuration models, ramps, and presets for the ASCII asset compiler."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

DETAILED_RAMP = (
    " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"
)
CLEAN_RAMP = " .:-=+*#%@"


@dataclass(frozen=True)
class RenderPreset:
    """Defines the base visual parameters for a rendering preset.

    Attributes:
        gamma: Gamma correction exponent for shadows and highlights.
        saturation: Color saturation multiplier (1.0 = neutral).
        min_boost: Minimum color boost applied to non-neutral pixels.
        sharpen: Whether to apply the unsharp filter in ffmpeg.
        clean_ramp: Whether to use the short high-contrast ASCII ramp.
    """

    gamma: float
    saturation: float
    min_boost: float
    sharpen: bool
    clean_ramp: bool


@dataclass(frozen=True)
class OrientationPreset:
    """Defines default framing parameters for horizontal or vertical videos.

    Attributes:
        cols: Default output width in character columns.
        aspect: Default vertical character cell aspect ratio correction factor.
    """

    cols: int
    aspect: float


VISUAL_PRESETS: dict[str, RenderPreset] = {
    "default": RenderPreset(
        gamma=0.90,
        saturation=1.25,
        min_boost=0.15,
        sharpen=True,
        clean_ramp=False,
    ),
    "anime": RenderPreset(
        gamma=0.88,
        saturation=1.35,
        min_boost=0.20,
        sharpen=True,
        clean_ramp=False,
    ),
    "movie": RenderPreset(
        gamma=0.82,
        saturation=1.15,
        min_boost=0.18,
        sharpen=True,
        clean_ramp=False,
    ),
    "clean": RenderPreset(
        gamma=0.92,
        saturation=1.20,
        min_boost=0.12,
        sharpen=True,
        clean_ramp=True,
    ),
}

ORIENTATION_PRESETS: dict[str, OrientationPreset] = {
    "landscape": OrientationPreset(cols=140, aspect=0.45),
    "portrait": OrientationPreset(cols=72, aspect=0.48),
}


@dataclass(frozen=True)
class BuildConfig:
    """Final resolved configuration for compiling a video into an ASCII asset.

    Attributes:
        video_path: Path to the input video file.
        output_path: Destination path for the compressed .ascii file.
        cols: Target output width in character columns, or None to resolve from
            video orientation.
        fps: Output frames per second.
        aspect: Vertical character cell aspect ratio correction factor, or None
            to resolve from video orientation.
        gamma: Gamma correction exponent.
        saturation: Saturation multiplier.
        min_boost: Minimum color boost for muted tones.
        sharpen: Enables or disables the ffmpeg sharpening filter.
        clean_ramp: Selects the short ramp over the detailed ramp.
        orientation: Framing orientation mode ('auto', 'landscape', or 'portrait').
        start: Optional clip start timestamp (e.g., '12.5' or '00:01:10').
        duration: Optional clip duration (e.g., '5' or '00:00:08').
    """

    video_path: Path
    output_path: Path
    cols: int | None
    fps: int
    aspect: float | None
    gamma: float
    saturation: float
    min_boost: float
    sharpen: bool
    clean_ramp: bool
    orientation: str = "auto"
    start: str | None = None
    duration: str | None = None
