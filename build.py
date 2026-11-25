"""Compilador de clips de video a assets ASCII TrueColor comprimidos."""

import argparse
import json
import subprocess
import tempfile
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

DETAILED_RAMP = (
    " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"
)
CLEAN_RAMP = " .:-=+*#%@"


def frame_to_ansi(
    img: Image.Image,
    cols: int,
    aspect: float,
    gamma: float,
    saturation: float,
    min_boost: float,
    ramp: str = DETAILED_RAMP,
) -> str:
    """Convierte un frame PIL a una cadena ANSI TrueColor con caracteres ASCII.

    Args:
        img: Imagen de entrada correspondiente a un frame del video.
        cols: Ancho objetivo de salida en columnas de caracteres.
        aspect: Factor de corrección de aspecto entre ancho y alto de celda.
        gamma: Exponente de corrección gamma aplicado a los canales normalizados.
        saturation: Factor multiplicador de saturación de color.
        min_boost: Refuerzo mínimo aplicado a canales con color presente.
        ramp: Cadena de caracteres ordenada de menor a mayor densidad visual.

    Returns:
        Cadena con las filas renderizadas en secuencias ANSI de 24 bits.
    """
    w, h = img.size
    if w <= 0 or h <= 0:
        raise ValueError("Dimensiones de frame inválidas.")

    rows = max(1, int((h / w) * cols * aspect))
    rgb_img = img.convert("RGB").resize((cols, rows), Image.Resampling.LANCZOS)

    if saturation != 1.0:
        rgb_img = ImageEnhance.Color(rgb_img).enhance(saturation)

    arr: np.ndarray = np.asarray(rgb_img, dtype=np.float32) / 255.0

    if gamma != 1.0:
        arr = np.power(np.clip(arr, 1e-6, 1.0), gamma, dtype=np.float32)

    if min_boost > 0.0:
        max_c: np.ndarray = np.max(arr, axis=2, keepdims=True)
        boosted: np.ndarray = np.clip(arr * (1.0 + min_boost), 0.0, 1.0)
        arr = np.where(max_c > 0.05, np.maximum(arr, boosted), arr).astype(np.float32)

    lum: np.ndarray = (
        0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    )
    max_idx = len(ramp) - 1
    indices: np.ndarray = np.clip(
        (lum * max_idx).astype(np.int32), 0, max_idx
    )
    rgb: np.ndarray = np.clip(arr * 255.0, 0.0, 255.0).astype(np.uint8)

    lines = []
    for y in range(rows):
        row_chars = []
        last_rgb = None
        for x in range(cols):
            r, g, b = int(rgb[y, x, 0]), int(rgb[y, x, 1]), int(rgb[y, x, 2])
            ch = ramp[indices[y, x]]
            if (r, g, b) != last_rgb:
                row_chars.append(f"\033[38;2;{r};{g};{b}m{ch}")
                last_rgb = (r, g, b)
            else:
                row_chars.append(ch)
        lines.append("".join(row_chars) + "\033[0m")

    return "\n".join(lines)


def build_asset(
    video_path: Path,
    output_path: Path,
    cols: int = 120,
    fps: int = 15,
    aspect: float = 0.46,
    gamma: float = 0.90,
    saturation: float = 1.25,
    min_color_boost: float = 0.15,
    sharpen: bool = True,
    clean_ramp: bool = False,
) -> None:
    """Extrae frames de un video, los renderiza a ASCII y guarda un archivo .ascii.

    Args:
        video_path: Ruta del archivo de video de entrada.
        output_path: Ruta de destino donde se escribirá el payload comprimido.
        cols: Ancho de salida en columnas.
        fps: Cuadros por segundo a extraer del video.
        aspect: Proporción vertical de carácter para ajustar la altura.
        gamma: Corrección gamma para sombras y luces.
        saturation: Nivel de saturación aplicado antes de convertir a arreglo.
        min_color_boost: Incremento relativo de color para tonos apagados.
        sharpen: Si es True, aplica un filtro de nitidez en ffmpeg previo al escalado.
        clean_ramp: Si es True, usa la rampa corta de alto contraste visual.
    """
    if not video_path.exists():
        raise FileNotFoundError(f"No se encontró el video: {video_path}")

    ramp = CLEAN_RAMP if clean_ramp else DETAILED_RAMP
    vf_filters = [f"fps={fps}"]
    if sharpen:
        vf_filters.append("unsharp=5:5:1.0:5:5:0.0")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        print("Extrayendo frames con ffmpeg...")
        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(video_path),
                "-vf",
                ",".join(vf_filters),
                str(tmp_dir / "f_%05d.png"),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            stderr_msg = (result.stderr or "").strip()
            raise RuntimeError(
                f"Error en ffmpeg (código {result.returncode}):\n{stderr_msg}"
            )

        frame_files = sorted(tmp_dir.glob("f_*.png"))
        if not frame_files:
            raise RuntimeError("No se extrajo ningún frame del video.")

        print(f"Renderizando {len(frame_files)} frames a ASCII TrueColor...")
        rendered_frames = []
        for f_path in frame_files:
            with Image.open(f_path) as im:
                rendered_frames.append(
                    frame_to_ansi(
                        im,
                        cols=cols,
                        aspect=aspect,
                        gamma=gamma,
                        saturation=saturation,
                        min_boost=min_color_boost,
                        ramp=ramp,
                    )
                )

    sample_lines = rendered_frames[0].split("\n")
    payload = {
        "fps": fps,
        "cols": cols,
        "rows": len(sample_lines),
        "frames": rendered_frames,
    }

    raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    compressed = zlib.compress(raw_bytes, level=9)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(compressed)
    print(f"Listo: {output_path} ({len(compressed) / 1024:.1f} KB)")


def parse_args() -> argparse.Namespace:
    """Parsea y valida los argumentos de línea de comandos para build.py.

    Returns:
        Espacio de nombres con los argumentos configurados por el usuario.
    """
    parser = argparse.ArgumentParser(
        description="Compila videos MP4 a assets .ascii"
    )
    parser.add_argument("video", help="Ruta al archivo de video de entrada")
    parser.add_argument(
        "-o", "--output", required=True, help="Ruta de salida (.ascii)"
    )
    parser.add_argument(
        "--cols", type=int, default=120, help="Ancho en columnas"
    )
    parser.add_argument(
        "--fps", type=int, default=15, help="Cuadros por segundo"
    )
    parser.add_argument(
        "--aspect",
        type=float,
        default=0.46,
        help="Relación de aspecto de fuente",
    )
    parser.add_argument(
        "--gamma", type=float, default=0.90, help="Corrección gamma"
    )
    parser.add_argument(
        "--saturation",
        type=float,
        default=1.25,
        help="Multiplicador de saturación",
    )
    parser.add_argument(
        "--min-boost",
        type=float,
        default=0.15,
        help="Refuerzo mínimo de color",
    )
    parser.add_argument(
        "--no-sharpen",
        action="store_true",
        help="Desactiva el filtro de nitidez",
    )
    parser.add_argument(
        "--clean-ramp",
        action="store_true",
        help="Usa la rampa ASCII corta de alto contraste",
    )
    return parser.parse_args()


def main() -> None:
    """Punto de entrada principal del script de compilación."""
    args = parse_args()
    build_asset(
        video_path=Path(args.video),
        output_path=Path(args.output),
        cols=args.cols,
        fps=args.fps,
        aspect=args.aspect,
        gamma=args.gamma,
        saturation=args.saturation,
        min_color_boost=args.min_boost,
        sharpen=not args.no_sharpen,
        clean_ramp=args.clean_ramp,
    )


if __name__ == "__main__":
    main()
