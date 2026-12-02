"""Tests for ffmpeg stream arguments and end-to-end .ascii asset packaging."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import zlib

import numpy as np
import pytest

from build import resolve_config
from compiler import build_asset
from config import BuildConfig, CLEAN_RAMP
from media_io import stream_video_frames


@dataclass
class _DummyPipe:
    """In-memory byte stream stand-in for subprocess pipes."""

    data: bytes
    offset: int = 0

    def read(self, size: int = -1) -> bytes:
        """Reads up to `size` bytes from the internal buffer."""
        if self.offset >= len(self.data):
            return b""
        if size < 0:
            chunk = self.data[self.offset :]
            self.offset = len(self.data)
            return chunk
        chunk = self.data[self.offset : self.offset + size]
        self.offset += len(chunk)
        return chunk

    def close(self) -> None:
        """No-op close hook matching file-like pipe interfaces."""


@dataclass
class _DummyProcess:
    """Simulated subprocess.Popen object for testing stream_video_frames."""

    cmd: list[str]
    raw_frames: bytes
    returncode: int = 0
    stderr_bytes: bytes = b""
    stdout: _DummyPipe = field(init=False)
    stderr: _DummyPipe = field(init=False)

    def __post_init__(self) -> None:
        self.stdout = _DummyPipe(self.raw_frames)
        self.stderr = _DummyPipe(self.stderr_bytes)

    def wait(self) -> int:
        """Returns the configured exit code."""
        return self.returncode


def test_stream_video_frames_passes_trim_and_sharpen_flags(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verifies -ss, -t, and sharpen filter flags passed to ffmpeg."""
    video_file = tmp_path / "clip.mp4"
    video_file.write_bytes(b"fake-video")

    cols, rows = 4, 2
    frame_a = np.full((rows, cols, 3), 50, dtype=np.uint8)
    frame_b = np.full((rows, cols, 3), 200, dtype=np.uint8)
    captured: dict[str, list[str]] = {}

    def _fake_popen(cmd: list[str], **_: object) -> _DummyProcess:
        captured["cmd"] = cmd
        return _DummyProcess(cmd=cmd, raw_frames=frame_a.tobytes() + frame_b.tobytes())

    monkeypatch.setattr("media_io.subprocess.Popen", _fake_popen)

    cfg = BuildConfig(
        video_path=video_file,
        output_path=tmp_path / "out.ascii",
        cols=cols,
        fps=12,
        aspect=0.5,
        gamma=1.0,
        saturation=1.0,
        min_boost=0.0,
        sharpen=False,
        clean_ramp=False,
        start="00:00:10",
        duration="4.5",
    )

    frames = list(stream_video_frames(cfg, cols=cols, rows=rows))

    assert len(frames) == 2
    assert np.array_equal(frames[0], frame_a)
    assert np.array_equal(frames[1], frame_b)

    cmd = captured["cmd"]
    assert cmd[cmd.index("-ss") + 1] == "00:00:10"
    assert cmd[cmd.index("-t") + 1] == "4.5"
    assert cmd.index("-ss") < cmd.index("-i")

    vf_arg = cmd[cmd.index("-vf") + 1]
    assert "fps=12" in vf_arg
    assert f"scale={cols}:{rows}:flags=lanczos" in vf_arg
    assert "unsharp" not in vf_arg


def test_build_asset_writes_valid_zlib_json_payload(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verifies build_asset outputs a zlib-compressed payload compatible with play.py."""
    video_file = tmp_path / "anime_clip.mp4"
    video_file.write_bytes(b"fake-video")
    output_file = tmp_path / "nested" / "anime_clip.ascii"

    cols = 6
    src_w, src_h = 12, 6
    aspect = 0.5
    expected_rows = max(1, int((src_h / src_w) * cols * aspect))

    dummy_frame = np.full((expected_rows, cols, 3), 180, dtype=np.uint8)

    monkeypatch.setattr("compiler.check_ffmpeg_tools", lambda: None)
    monkeypatch.setattr(
        "compiler.probe_video_dimensions",
        lambda _: (src_w, src_h),
    )
    monkeypatch.setattr(
        "compiler.stream_video_frames",
        lambda *_, **__: iter([dummy_frame, dummy_frame]),
    )

    cfg = BuildConfig(
        video_path=video_file,
        output_path=output_file,
        cols=cols,
        fps=20,
        aspect=aspect,
        gamma=0.9,
        saturation=1.2,
        min_boost=0.1,
        sharpen=True,
        clean_ramp=True,
        orientation="landscape",
        start="1.0",
        duration="2.0",
    )

    build_asset(cfg)

    assert output_file.exists()
    raw_bytes = output_file.read_bytes()
    assert len(raw_bytes) > 0

    decompressed = zlib.decompress(raw_bytes).decode("utf-8")
    payload = json.loads(decompressed)

    assert payload["fps"] == 20
    assert payload["cols"] == cols
    assert payload["rows"] == expected_rows
    assert len(payload["frames"]) == 2
    assert all(len(frame.split("\n")) == expected_rows for frame in payload["frames"])
    assert any(ch in CLEAN_RAMP for ch in payload["frames"][0])


def test_resolve_config_preserves_trim_and_orientation_fields() -> None:
    """Ensures CLI trim and orientation options map cleanly into BuildConfig."""
    from argparse import Namespace

    args = Namespace(
        video="movie.mkv",
        output="movie.ascii",
        preset="movie",
        orientation="portrait",
        start="00:02:15",
        duration="10",
        cols=80,
        fps=24,
        aspect=0.47,
        gamma=None,
        saturation=None,
        min_boost=None,
        no_sharpen=False,
        clean_ramp=False,
        detailed_ramp=False,
    )

    cfg = resolve_config(args)
    assert cfg.orientation == "portrait"
    assert cfg.start == "00:02:15"
    assert cfg.duration == "10"
    assert cfg.cols == 80
    assert cfg.fps == 24
    assert cfg.aspect == 0.47
    