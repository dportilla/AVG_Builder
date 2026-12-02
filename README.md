# AVG — ASCII Video Generator (`build.py`)

`AVG` is a Python pipeline that compiles video clips into compact, zlib-compressed `.ascii` assets rendered with 24-bit TrueColor ANSI escape sequences for terminal playback. It pairs **FFmpeg** (for frame extraction, decoding, and optional edge sharpening) with **NumPy** and **Pillow** (for color adjustment, perceptual luminance mapping, and character density selection).

Project Structure & Input Placement

To run the build commands directly without specifying complex paths, place your source video files in the same directory as build.py:

```
build/
├── .venv/
├── build.py
├── README.md
└── your_video.mp4    <-- Place your source video here
```

## Environment & Python Setup

- **Python Version:** Requires Python `3.10+`; the development environment currently uses Python `3.15.2` (`python --version`, `python3 --version`, or `py --version` on Windows).
- **Create a Virtual Environment (`.venv`):**

  Linux / macOS:
  ```sh
  python3 -m venv .venv
  ```

  Windows (PowerShell or Command Prompt):
  ```powershell
  py -m venv .venv
  ```

- **Activate the Virtual Environment:**

  Linux / macOS:
  ```sh
  source .venv/bin/activate
  ```

  Windows (PowerShell):
  ```powershell
  .venv\Scripts\Activate.ps1
  ```

  Windows (Command Prompt):
  ```bat
  .venv\Scripts\activate.bat
  ```

- **Install Python Dependencies:**
  ```sh
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
  ```
- **Install FFmpeg:** `build.py` uses the `ffmpeg` executable to extract video frames. Install FFmpeg with support for your source video's codecs and make sure `ffmpeg` is available on your `PATH`. See [FFmpeg Setup & Filtering](#ffmpeg-setup--filtering) for Fedora instructions.
- **Editor Interpreter Selection:** If your editor or linter inspects `build.py`, select the Python interpreter inside `.venv` (`.venv/bin/python` on Linux/macOS or `.venv\Scripts\python.exe` on Windows) so type checkers and linters resolve `numpy` and `PIL` cleanly.

## Architecture & Asset Format

- **Compilation Pipeline (`build.py`):** Extracts frames to a temporary directory via `ffmpeg`, resizes each frame according to target column width and terminal cell aspect ratio, applies color and gamma adjustments, maps luminance to an ASCII character ramp, and writes a compressed payload.

- **Compressed `.ascii` Payload:** A JSON object serialized without whitespace (`separators=(",", ":")`), encoded as UTF-8, and compressed with `zlib.compress(..., level=9)`:

  ```json
  {
    "fps": 15,
    "cols": 120,
    "rows": 55,
    "frames": ["<ansi_frame_0>", "<ansi_frame_1>"]
  }
  ```

- **TrueColor ANSI Output:** Emits `\033[38;2;R;G;Bm` foreground sequences only when RGB values change across adjacent columns, terminating each line with `\033[0m` to prevent color bleeding.

## FFmpeg Setup & Filtering

`build.py` runs `ffmpeg` via `subprocess.run(..., check=False, capture_output=True, text=True)` and surfaces `stderr` when decoding or filtering fails (such as exit code `234` on unsupported codecs or malformed inputs).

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

### Pre-Processing & Cropping

- **Frame Rate & Sharpening:** By default, `build.py` applies `fps={fps}` and `unsharp=5:5:1.0:5:5:0.0` (unless `--no-sharpen` is passed) to preserve facial features, outlines, and fine details before scaling down to character cells.

- **Manual Cropping:** If a vertical or widescreen clip has unwanted borders, subtitles, or excess background, crop it with `ffmpeg` before compiling:

  ```bash
  # Example: center crop a 720x720 square from a 720x1278 vertical clip
  ffmpeg -y -i input.mp4 -vf "crop=720:720:0:279" -c:v libx264 -crf 16 -an cropped.mp4
  ```

## CLI Reference

| Flag             | Type    | Default    | Description                                                                                     |
| ---------------- | ------- | ---------- | ----------------------------------------------------------------------------------------------- |
| `video`          | `str`   | _Required_ | Path to the input video file.                                                                   |
| `-o`, `--output` | `str`   | _Required_ | Output path for the generated `.ascii` asset.                                                   |
| `--cols`         | `int`   | `120`      | Output width in terminal character columns.                                                     |
| `--fps`          | `int`   | `15`       | Target frames per second extracted by `ffmpeg`.                                                 |
| `--aspect`       | `float` | `0.46`     | Vertical cell-aspect correction factor (`rows = int((h / w) * cols * aspect)`).                 |
| `--gamma`        | `float` | `0.90`     | Gamma exponent (`< 1.0` lifts shadows/midtones; `> 1.0` darkens and tames highlights).          |
| `--saturation`   | `float` | `1.25`     | Color saturation multiplier applied via `Pillow.ImageEnhance.Color`.                            |
| `--min-boost`    | `float` | `0.15`     | Relative color boost applied to non-neutral pixels (`max_c > 0.05`) to prevent washed-out hues. |
| `--no-sharpen`   | `flag`  | `False`    | Disables the `unsharp` filter in `ffmpeg`.                                                      |
| `--clean-ramp`   | `flag`  | `False`    | Uses the compact 10-character ramp (` .:-=+*#%@`) instead of the 70-character detailed ramp.    |

## Usage Examples

### Vertical Clips (9:16)

Vertical clips are typically limited by terminal row count. Keep `--cols` moderate (around `75–95`), lower `--aspect` slightly (`~0.43`) to avoid vertical stretching, and zoom out the terminal (`Ctrl` + `-`) if more vertical lines are needed:

```bash
python build.py vertical_clip.mp4 -o ../AVG_Player/vertical_clip.ascii \
  --cols 85 \
  --fps 18 \
  --aspect 0.43 \
  --gamma 0.88 \
  --saturation 1.30 \
  --min-boost 0.18
```

### Horizontal Clips (16:9)

Widescreen clips take advantage of horizontal terminal width, allowing higher `--cols` for finer scene detail:

```bash
python build.py horizontal_clip.mp4 -o ../AVG_Player/horizontal_clip.ascii \
  --cols 150 \
  --fps 18 \
  --aspect 0.46 \
  --gamma 0.92 \
  --saturation 1.25 \
  --min-boost 0.15
```

### High-Brightness / Vibrant Anime Scenes

For bright, high-chroma scenes where dense characters or high saturation cause visual clutter or harsh contrast, pair `--clean-ramp` with restrained `--saturation` and `--min-boost`:

```bash
python build.py vibrant_scene.mp4 -o ../AVG_Player/vibrant_scene.ascii \
  --cols 110 \
  --fps 15 \
  --aspect 0.46 \
  --gamma 0.88 \
  --saturation 1.10 \
  --min-boost 0.05 \
  --clean-ramp
```

## Troubleshooting

- **`ModuleNotFoundError` (`numpy` or `PIL`):** Verify that `.venv` is activated (`source .venv/bin/activate`) and that dependencies are installed inside that virtual environment.

- **`no decoder found for: hevc` / exit code `234`:** Install a full `ffmpeg` build with HEVC/H.265 support (such as via RPM Fusion on Fedora) or transcode the source video to a supported codec first.

- **Cluttered or noisy character textures on bright art:** Enable `--clean-ramp`, lower `--cols` slightly so each character has breathing room, and reduce `--saturation` and `--min-boost`.

- **Crushed shadows or blown-out highlights:** Lower `--gamma` (e.g., `0.78–0.85`) to open dark scenes, or raise `--gamma` (e.g., `1.00–1.10`) to keep bright areas from clipping.
