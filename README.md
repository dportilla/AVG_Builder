# AVG — ASCII Video Generator (`AVG_Builder`)

`AVG_Builder` is a modular Python pipeline that compiles video clips into compact, zlib-compressed `.ascii` assets rendered with 24-bit TrueColor ANSI escape sequences for terminal playback. It pairs **FFprobe** and **FFmpeg** (for dimension probing, clip trimming, frame rate adjustment, sharpening, and Lanczos scaling via raw RGB memory pipes) with **NumPy** (for vectorized saturation, gamma, color boost, perceptual luminance mapping, and character density selection).

## Project Structure & Input Placement

To run build commands directly without complex paths, place source videos inside the project directory or pass any valid path to `video`:

```
AVG_Builder/
├── .venv/
├── ansi_renderer.py
├── build.py
├── compiler.py
├── config.py
├── media_io.py
├── README.md
├── requirements.txt
└── your_video.mp4    <-- Optional local source video
```

## Environment & Python Setup

* **Python Version:** Requires Python `3.10+` (`python --version` or `python3 --version`).

* **Create a Virtual Environment (`.venv`):**

  ```bash
  python3 -m venv .venv
  ```

* **Activate the Virtual Environment:**

  ```bash
  source .venv/bin/activate
  ```

* **Install Python Dependencies:**

  ```bash
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
  ```

  *(Note: `requirements.txt` only requires `numpy`; `Pillow` and temporary PNG disk files are no longer used.)*

* **Install FFmpeg & FFprobe:** `AVG_Builder` requires both `ffmpeg` and `ffprobe` on your `PATH` with codec support for your input videos. See [FFmpeg Setup & Filtering](#ffmpeg-setup--filtering) for Fedora instructions.

* **Editor Interpreter & Import Path:** Select `.venv/bin/python` as your editor interpreter, and run commands from the `AVG_Builder` root directory so flat module imports (`config`, `media_io`, `ansi_renderer`, `compiler`) resolve cleanly. If using VS Code/Pylance, adding `"."` to `python.analysis.extraPaths` also avoids editor import warnings.

## Architecture & Asset Format

* **Modular Pipeline:**

  * `config.py`: Holds `RenderPreset`, `OrientationPreset`, `BuildConfig`, character ramps (`DETAILED_RAMP`, `CLEAN_RAMP`), `VISUAL_PRESETS`, and `ORIENTATION_PRESETS`.

  * `media_io.py`: Verifies `ffmpeg`/`ffprobe` availability, probes source dimensions via `ffprobe`, and streams scaled `rgb24` frames directly from `ffmpeg` `stdout` into `numpy` arrays without writing temporary image files to disk.

  * `ansi_renderer.py`: Applies vectorized saturation, gamma correction, and minimum color boost in `numpy`, maps luminance to ASCII characters, and emits `\033[38;2;R;G;Bm` sequences only when RGB values change along a row (terminating each line with `\033[0m`).

  * `compiler.py`: Resolves orientation and cell dimensions (`cols`, `rows`), orchestrates frame rendering, and serializes/compresses the `.ascii` payload.

  * `build.py`: CLI entry point that parses flags, merges `--preset` and `--orientation` defaults with explicit CLI overrides, and invokes `build_asset`.

* **Compressed `.ascii` Payload:** A JSON object serialized without whitespace (`separators=(",", ":")`), encoded as UTF-8, and compressed with `zlib.compress(..., level=9)`:

  ```json
  {
    "fps": 15,
    "cols": 120,
    "rows": 55,
    "frames": ["<ansi_frame_0>", "<ansi_frame_1>"]
  }
  ```

## FFmpeg Setup & Filtering

`media_io.py` checks for `ffmpeg` and `ffprobe` in `PATH`, inspects stream dimensions via `ffprobe`, and streams raw RGB frames from `ffmpeg` (`-hide_banner -loglevel error`), raising a `RuntimeError` with `stderr` output if `ffmpeg` or `ffprobe` exits with a non-zero status.

### Fedora Codec Support (RPM Fusion)

Minimal or restricted builds (such as Fedora's `ffmpeg-free`) may omit decoders or encoders for codecs like **HEVC (H.265)** or **H.264 (`libx264`)**. To enable full codec support on Fedora:

1. Enable the RPM Fusion Free and Nonfree repositories (quote URLs when using `zsh`):

   ```bash
   sudo dnf install -y \
     "https://mirrors.rpmfusion.org/free/fedora/rpmfusion-free-release-$(rpm -E %fedora).noarch.rpm" \
     "https://mirrors.rpmfusion.org/nonfree/fedora/rpmfusion-nonfree-release-$(rpm -E %fedora).noarch.rpm"
   ```

2. Swap `ffmpeg-free` for the full `ffmpeg` package:

   ```bash
   sudo dnf swap -y ffmpeg-free ffmpeg --allowerasing
   ```

3. Verify decoder availability:

   ```bash
   ffmpeg -decoders | grep -i hevc
   ```

### Clip Trimming & Filtering

* **Clip Trimming (`-ss` / `--start` and `-t` / `--duration`):** Pass `--start` (`-ss`) before `-i` for fast seeking and `--duration` (`-t`) to limit clip length using seconds (e.g., `12.5`, `6`) or timestamps (`00:01:14`).

* **Frame Rate, Sharpening & Scaling:** By default, `stream_video_frames` applies `fps={fps}`, `unsharp=5:5:1.0:5:5:0.0` (unless `--no-sharpen` is passed), and `scale={cols}:{rows}:flags=lanczos` directly inside `ffmpeg`.

## Presets & Precedence

* **Visual Presets (`--preset`):**

  * `default`: `gamma=0.90`, `saturation=1.25`, `min_boost=0.15`, `sharpen=True`, `clean_ramp=False`

  * `anime`: `gamma=0.88`, `saturation=1.35`, `min_boost=0.20`, `sharpen=True`, `clean_ramp=False`

  * `movie`: `gamma=0.82`, `saturation=1.15`, `min_boost=0.18`, `sharpen=True`, `clean_ramp=False`

  * `clean`: `gamma=0.92`, `saturation=1.20`, `min_boost=0.12`, `sharpen=True`, `clean_ramp=True`

* **Orientation Framing (`--orientation`):**

  * `auto` (default): Chooses `landscape` when `src_width >= src_height`, otherwise `portrait`.

  * `landscape`: `cols=140`, `aspect=0.45`

  * `portrait`: `cols=72`, `aspect=0.48`

* **Override Precedence:** Explicit CLI flags (`--cols`, `--aspect`, `--gamma`, `--saturation`, `--min-boost`, `--no-sharpen`, `--clean-ramp`, `--detailed-ramp`) always take precedence over `--preset` and `--orientation` defaults.

## CLI Reference

| Flag | Type | Default | Description |
| ----- | ----- | ----- | ----- |
| `video` | `str` | *Required* | Path to the input video file. |
| `-o`, `--output` | `str` | *Required* | Output path for the generated `.ascii` asset. |
| `--preset` | `str` | `default` | Base visual preset: `default`, `anime`, `movie`, or `clean`. |
| `--orientation` | `str` | `auto` | Framing orientation: `auto`, `landscape`, or `portrait`. |
| `-ss`, `--start` | `str` | `None` | Optional clip start offset for `ffmpeg` seeking (e.g., `'12.5'` or `'00:01:20'`). |
| `-t`, `--duration` | `str` | `None` | Optional maximum clip duration to extract (e.g., `'6'` or `'00:00:08'`). |
| `--cols` | `int` | `None` | Output width in character columns (overrides orientation preset). |
| `--fps` | `int` | `15` | Target frames per second extracted by `ffmpeg`. |
| `--aspect` | `float` | `None` | Vertical cell-aspect correction factor (overrides orientation preset). |
| `--gamma` | `float` | `None` | Gamma exponent (overrides visual preset value). |
| `--saturation` | `float` | `None` | Color saturation multiplier (overrides visual preset value). |
| `--min-boost` | `float` | `None` | Minimum color boost applied to non-neutral pixels (`max_c > 0.05`; overrides preset). |
| `--no-sharpen` | `flag` | `False` | Disables the `unsharp` filter in `ffmpeg`. |
| `--clean-ramp` | `flag` | `False` | Forces the compact 10-character ramp (` .:-=+*#%@`). Mutually exclusive with `--detailed-ramp`. |
| `--detailed-ramp` | `flag` | `False` | Forces the 70-character detailed ramp. Mutually exclusive with `--clean-ramp`. |

## Usage Examples

### Vertical Clip with `anime` Preset & Trimming

```bash
python build.py vertical_clip.mp4 -o ../AVG_Player/vertical_clip.ascii \
  --orientation portrait \
  --preset anime \
  -ss 00:00:12 \
  -t 6 \
  --fps 18
```

### Horizontal Clip with `movie` Preset & Custom Width

```bash
python build.py horizontal_clip.mkv -o ../AVG_Player/horizontal_clip.ascii \
  --orientation landscape \
  --preset movie \
  --cols 160 \
  -ss 42.5 \
  -t 8
```

### Clean High-Contrast Preset with Detailed Ramp Override

```bash
python build.py vibrant_scene.mp4 -o ../AVG_Player/vibrant_scene.ascii \
  --preset clean \
  --detailed-ramp \
  --fps 15
```

## Troubleshooting

* **`ModuleNotFoundError` (`numpy` or module imports):** Verify that `.venv` is activated (`source .venv/bin/activate`), `numpy` is installed in that environment, and you run `python build.py` from the `AVG_Builder` directory.

* **Required tools not found in PATH (`ffmpeg` / `ffprobe`):** Install both `ffmpeg` and `ffprobe` and ensure they are accessible in your system `PATH`.

* **`no decoder found for: hevc` / non-zero `ffmpeg` exit code:** Install a full `ffmpeg` build with HEVC/H.265 support (such as via RPM Fusion on Fedora) or transcode the source video to a supported codec first.

* **No frames extracted when using `--start`:** Verify that `--start` does not exceed the total duration of the input clip.

* **Clip height overflows or looks too narrow in terminal:** Switch `--orientation` to `portrait` or `landscape` explicitly, or fine-tune `--cols` and `--aspect`.