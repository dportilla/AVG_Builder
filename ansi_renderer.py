"""Vectorized RGB-to-ANSI TrueColor frame renderer using NumPy."""

from __future__ import annotations

import numpy as np


def adjust_saturation(arr: np.ndarray, saturation: float) -> np.ndarray:
    """Adjusts the saturation of a normalized [0.0, 1.0] RGB array.

    Args:
        arr: Float32 array of shape (rows, cols, 3) with values in [0, 1].
        saturation: Saturation multiplier factor.

    Returns:
        Float32 array with adjusted saturation clipped to [0.0, 1.0].
    """
    if saturation == 1.0:
        return arr

    lum = (
        0.2126 * arr[:, :, 0]
        + 0.7152 * arr[:, :, 1]
        + 0.0722 * arr[:, :, 2]
    )[..., np.newaxis]
    return np.clip(lum + (arr - lum) * saturation, 0.0, 1.0).astype(np.float32)


def frame_to_ansi(
    frame_rgb: np.ndarray,
    gamma: float,
    saturation: float,
    min_boost: float,
    ramp_array: np.ndarray,
) -> str:
    """Converts a pre-scaled RGB frame into an ANSI TrueColor string.

    Applies vectorized saturation, gamma correction, and minimum color boost,
    emitting 24-bit ANSI escape sequences only when the RGB color changes
    relative to the preceding character in the same row.

    Args:
        frame_rgb: Uint8 array of shape (rows, cols, 3) in RGB color space.
        gamma: Gamma correction exponent applied to normalized channels.
        saturation: Color saturation multiplier.
        min_boost: Minimum boost applied to pixels with color presence.
        ramp_array: 1D array of Unicode characters ordered by visual density.

    Returns:
        Multiline string representing the frame rendered in ANSI TrueColor.
    """
    arr = frame_rgb.astype(np.float32) * (1.0 / 255.0)

    if saturation != 1.0:
        arr = adjust_saturation(arr, saturation)

    if gamma != 1.0:
        arr = np.power(np.clip(arr, 1e-6, 1.0), gamma, dtype=np.float32)

    if min_boost > 0.0:
        max_c = np.max(arr, axis=2, keepdims=True)
        boosted = np.clip(arr * (1.0 + min_boost), 0.0, 1.0)
        arr = np.where(max_c > 0.05, np.maximum(arr, boosted), arr)

    lum = (
        0.2126 * arr[:, :, 0]
        + 0.7152 * arr[:, :, 1]
        + 0.0722 * arr[:, :, 2]
    )
    max_idx = len(ramp_array) - 1
    indices = np.clip((lum * max_idx).astype(np.int32), 0, max_idx)
    chars = ramp_array[indices]

    rgb = np.clip(arr * 255.0, 0.0, 255.0).astype(np.uint8)
    r_ch = rgb[:, :, 0]
    g_ch = rgb[:, :, 1]
    b_ch = rgb[:, :, 2]

    # Detect per-row color transitions to avoid redundant ANSI escape codes
    color_changed = np.ones((rgb.shape[0], rgb.shape[1]), dtype=bool)
    if rgb.shape[1] > 1:
        color_changed[:, 1:] = (
            (r_ch[:, 1:] != r_ch[:, :-1])
            | (g_ch[:, 1:] != g_ch[:, :-1])
            | (b_ch[:, 1:] != b_ch[:, :-1])
        )

    lines: list[str] = []
    for y in range(rgb.shape[0]):
        row_chars = chars[y].tolist()
        changed_cols = np.flatnonzero(color_changed[y])
        row_r = r_ch[y]
        row_g = g_ch[y]
        row_b = b_ch[y]

        for x in changed_cols:
            row_chars[x] = f"\033[38;2;{row_r[x]};{row_g[x]};{row_b[x]}m{row_chars[x]}"

        lines.append("".join(row_chars) + "\033[0m")

    return "\n".join(lines)
