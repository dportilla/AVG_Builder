"""Media inspection and raw frame streaming helpers powered by ffprobe/ffmpeg."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
from typing import Iterator

import numpy as np

from config import BuildConfig


def check_ffmpeg_tools() -> None:
    """Verifies that ffmpeg and ffprobe are installed and available in PATH.

    Raises:
        RuntimeError: If any of the required binaries are missing from PATH.
    """
    missing = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    if missing:
        tools_str = ", ".join(missing)
        raise RuntimeError(
            f"Required tools not found in PATH: {tools_str}. "
            "Install ffmpeg to continue."
        )


def probe_video_dimensions(video_path: Path) -> tuple[int, int]:
    """Retrieves the width and height of the primary video stream using ffprobe.

    Args:
        video_path: Path to the video file to inspect.

    Returns:
        A (width, height) tuple in pixels.

    Raises:
        RuntimeError: If ffprobe fails or stream dimensions cannot be parsed.
    """
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height",
        "-of",
        "json",
        str(video_path),
    ]
    result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        stderr_msg = (result.stderr or "").strip()
        raise RuntimeError(f"Failed to probe video with ffprobe:\n{stderr_msg}")

    try:
        data = json.loads(result.stdout)
        stream = data["streams"][0]
        width, height = int(stream["width"]), int(stream["height"])
    except (KeyError, IndexError, ValueError, TypeError) as exc:
        raise RuntimeError(
            f"Could not read video stream dimensions from {video_path}."
        ) from exc

    if width <= 0 or height <= 0:
        raise RuntimeError(f"Invalid video dimensions: {width}x{height}")

    return width, height


def stream_video_frames(
    config: BuildConfig,
    cols: int,
    rows: int,
) -> Iterator[np.ndarray]:
    """Decodes and scales video frames in memory via an ffmpeg rawvideo pipe.

    Args:
        config: Compilation configuration with paths, filters, and trim options.
        cols: Target width in columns/pixels.
        rows: Target height in rows/pixels.

    Yields:
        Uint8 NumPy arrays of shape (rows, cols, 3) for each decoded frame.

    Raises:
        RuntimeError: If ffmpeg exits with a non-zero return code.
    """
    vf_filters = [f"fps={config.fps}"]
    if config.sharpen:
        vf_filters.append("unsharp=5:5:1.0:5:5:0.0")
    vf_filters.append(f"scale={cols}:{rows}:flags=lanczos")

    cmd: list[str] = ["ffmpeg", "-hide_banner", "-loglevel", "error"]
    if config.start is not None:
        cmd.extend(["-ss", config.start])
    cmd.extend(["-i", str(config.video_path)])
    if config.duration is not None:
        cmd.extend(["-t", config.duration])

    cmd.extend(
        [
            "-vf",
            ",".join(vf_filters),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "pipe:1",
        ]
    )

    frame_bytes = cols * rows * 3
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert proc.stdout is not None
    assert proc.stderr is not None

    try:
        while True:
            raw = proc.stdout.read(frame_bytes)
            if not raw:
                break
            if len(raw) < frame_bytes:
                # Discard incomplete trailing bytes if the stream truncates early
                break
            yield np.frombuffer(raw, dtype=np.uint8).reshape((rows, cols, 3))
    finally:
        proc.stdout.close()
        stderr_output = proc.stderr.read().decode("utf-8", errors="replace").strip()
        proc.stderr.close()
        return_code = proc.wait()

    if return_code != 0:
        raise RuntimeError(
            f"ffmpeg error (exit code {return_code}):\n{stderr_output}"
        )
