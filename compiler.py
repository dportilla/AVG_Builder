"""Orchestrates orientation resolution, frame rendering, and .ascii packaging."""

from __future__ import annotations

import json
import zlib

import numpy as np

from ansi_renderer import frame_to_ansi
from config import BuildConfig, CLEAN_RAMP, DETAILED_RAMP, ORIENTATION_PRESETS
from media_io import check_ffmpeg_tools, probe_video_dimensions, stream_video_frames


def resolve_orientation_params(
    config: BuildConfig,
    src_width: int,
    src_height: int,
) -> tuple[str, int, float]:
    """Resolves effective orientation, column count, and cell aspect ratio.

    Args:
        config: Build configuration containing optional explicit overrides.
        src_width: Source video width in pixels.
        src_height: Source video height in pixels.

    Returns:
        A tuple of (resolved_orientation, cols, aspect).

    Raises:
        ValueError: If resolved cols or aspect is non-positive.
    """
    if config.orientation == "auto":
        effective_orientation = (
            "landscape" if src_width >= src_height else "portrait"
        )
    else:
        effective_orientation = config.orientation

    orientation_preset = ORIENTATION_PRESETS[effective_orientation]
    cols = config.cols if config.cols is not None else orientation_preset.cols
    aspect = (
        config.aspect if config.aspect is not None else orientation_preset.aspect
    )

    if cols <= 0 or aspect <= 0:
        raise ValueError("cols and aspect must be greater than zero.")

    return effective_orientation, cols, aspect


def build_asset(config: BuildConfig) -> None:
    """Compiles a video clip into a zlib-compressed .ascii asset file.

    Args:
        config: Complete configuration for input, output, and visual settings.

    Raises:
        FileNotFoundError: If the input video file does not exist.
        ValueError: If FPS or resolved resolution parameters are non-positive.
        RuntimeError: If ffmpeg/ffprobe fail or no frames are extracted.
    """
    if not config.video_path.exists():
        raise FileNotFoundError(f"Video file not found: {config.video_path}")
    if config.fps <= 0:
        raise ValueError("fps must be greater than zero.")

    check_ffmpeg_tools()
    src_width, src_height = probe_video_dimensions(config.video_path)
    effective_orientation, cols, aspect = resolve_orientation_params(
        config, src_width, src_height
    )
    rows = max(1, int((src_height / src_width) * cols * aspect))

    ramp_str = CLEAN_RAMP if config.clean_ramp else DETAILED_RAMP
    ramp_array = np.array(list(ramp_str), dtype="<U1")

    print(
        f"Processing {config.video_path.name} [{effective_orientation}] -> "
        f"{cols}x{rows} @ {config.fps} FPS..."
    )

    rendered_frames: list[str] = [
        frame_to_ansi(
            frame_rgb=frame,
            gamma=config.gamma,
            saturation=config.saturation,
            min_boost=config.min_boost,
            ramp_array=ramp_array,
        )
        for frame in stream_video_frames(config, cols=cols, rows=rows)
    ]

    if not rendered_frames:
        raise RuntimeError(
            "No frames were extracted from the video. "
            "Check that --start does not exceed the file duration."
        )

    payload = {
        "fps": config.fps,
        "cols": cols,
        "rows": rows,
        "frames": rendered_frames,
    }

    raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    compressed = zlib.compress(raw_bytes, level=9)
    config.output_path.parent.mkdir(parents=True, exist_ok=True)
    config.output_path.write_bytes(compressed)
    print(
        f"Done: {config.output_path} "
        f"({len(rendered_frames)} frames, {len(compressed) / 1024:.1f} KB)"
    )
