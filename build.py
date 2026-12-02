"""CLI entrypoint for compiling video clips into compressed ASCII assets."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from compiler import build_asset
from config import BuildConfig, ORIENTATION_PRESETS, VISUAL_PRESETS


def resolve_config(args: argparse.Namespace) -> BuildConfig:
    """Merges the selected visual preset with explicit CLI overrides.

    Args:
        args: Parsed command-line arguments from argparse.

    Returns:
        An immutable BuildConfig instance ready for execution.
    """
    preset = VISUAL_PRESETS[args.preset]

    if args.clean_ramp:
        clean_ramp = True
    elif args.detailed_ramp:
        clean_ramp = False
    else:
        clean_ramp = preset.clean_ramp

    sharpen = False if args.no_sharpen else preset.sharpen

    return BuildConfig(
        video_path=Path(args.video),
        output_path=Path(args.output),
        cols=args.cols,
        fps=args.fps,
        aspect=args.aspect,
        gamma=args.gamma if args.gamma is not None else preset.gamma,
        saturation=(
            args.saturation if args.saturation is not None else preset.saturation
        ),
        min_boost=(
            args.min_boost if args.min_boost is not None else preset.min_boost
        ),
        sharpen=sharpen,
        clean_ramp=clean_ramp,
        orientation=args.orientation,
        start=args.start,
        duration=args.duration,
    )


def parse_args() -> argparse.Namespace:
    """Defines and parses command-line arguments for build.py.

    Returns:
        A Namespace object containing the user-provided CLI options.
    """
    parser = argparse.ArgumentParser(
        description="Compiles video clips into ANSI TrueColor .ascii assets."
    )
    parser.add_argument("video", help="Path to the input video file.")
    parser.add_argument(
        "-o", "--output", required=True, help="Path to the output (.ascii) file."
    )
    parser.add_argument(
        "--preset",
        choices=tuple(VISUAL_PRESETS.keys()),
        default="default",
        help="Base visual preset: default, anime, movie, or clean (default: default).",
    )
    parser.add_argument(
        "--orientation",
        choices=("auto", *tuple(ORIENTATION_PRESETS.keys())),
        default="auto",
        help="Framing orientation: auto, landscape, or portrait (default: auto).",
    )
    parser.add_argument(
        "-ss",
        "--start",
        default=None,
        help="Clip start offset for ffmpeg seeking (e.g., '12.5' or '00:01:20').",
    )
    parser.add_argument(
        "-t",
        "--duration",
        default=None,
        help="Maximum clip duration to extract (e.g., '6' or '00:00:08').",
    )
    parser.add_argument(
        "--cols",
        type=int,
        default=None,
        help="Output width in character columns (overrides orientation preset).",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=15,
        help="Animation frames per second (default: 15).",
    )
    parser.add_argument(
        "--aspect",
        type=float,
        default=None,
        help="Vertical character cell aspect ratio (overrides orientation preset).",
    )
    parser.add_argument(
        "--gamma",
        type=float,
        default=None,
        help="Gamma correction exponent (overrides preset value).",
    )
    parser.add_argument(
        "--saturation",
        type=float,
        default=None,
        help="Color saturation multiplier (overrides preset value).",
    )
    parser.add_argument(
        "--min-boost",
        type=float,
        default=None,
        help="Minimum color boost factor (overrides preset value).",
    )
    parser.add_argument(
        "--no-sharpen",
        action="store_true",
        help="Disable the ffmpeg unsharp filter.",
    )

    ramp_group = parser.add_mutually_exclusive_group()
    ramp_group.add_argument(
        "--clean-ramp",
        action="store_true",
        help="Force the short high-contrast ASCII ramp.",
    )
    ramp_group.add_argument(
        "--detailed-ramp",
        action="store_true",
        help="Force the detailed 70-character ASCII ramp.",
    )

    return parser.parse_args()


def main() -> None:
    """Main entry point for the ASCII asset compiler CLI."""
    args = parse_args()
    config = resolve_config(args)
    try:
        build_asset(config)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
