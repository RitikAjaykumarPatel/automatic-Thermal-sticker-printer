"""Generate a multi-resolution Windows .ico file for SmartLabel."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw

ICON_SIZES = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
DEFAULT_ICON_PATH = Path(__file__).resolve().parent.parent / "assets" / "smartlabel.ico"


def render_app_icon_image(size: int = 256) -> Image.Image:
    """Render a crisp thermal sticker printer label badge icon at the given square size."""
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    pad = max(1, round(size * 0.06))
    radius = max(2, round(size * 0.18))

    # Outer dark slate rounded badge
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=(15, 23, 42, 255),  # #0F172A
    )

    # Inner white sticker label card
    card_left = round(size * 0.17)
    card_top = round(size * 0.18)
    card_right = round(size * 0.83)
    card_bottom = round(size * 0.82)
    card_radius = max(2, round(size * 0.08))
    draw.rounded_rectangle(
        [card_left, card_top, card_right, card_bottom],
        radius=card_radius,
        fill=(248, 250, 252, 255),  # #F8FAFC
    )

    # Zone A coloured thermal header bar (Blue/Teal accent)
    header_bottom = round(size * 0.36)
    draw.rounded_rectangle(
        [card_left, card_top, card_right, header_bottom],
        radius=card_radius,
        fill=(37, 99, 235, 255),  # #2563EB
    )
    # Square off bottom corners of header bar so it meets Zone B cleanly
    draw.rectangle(
        [card_left, round((card_top + header_bottom) / 2), card_right, header_bottom],
        fill=(37, 99, 235, 255),
    )

    # Zone B horizontal text lines on sticker
    line_left = round(size * 0.25)
    line_h = max(2, round(size * 0.055))
    line_r = max(1, line_h // 2)

    lines = [
        (0.45, 0.72, (30, 41, 59, 255)),
        (0.56, 0.64, (71, 85, 105, 255)),
        (0.67, 0.52, (100, 116, 139, 255)),
    ]
    for y_frac, x_end_frac, colour in lines:
        y0 = round(size * y_frac)
        x1 = round(size * x_end_frac)
        draw.rounded_rectangle(
            [line_left, y0, x1, y0 + line_h],
            radius=line_r,
            fill=colour,
        )

    # Small red thermal indicator dot on header
    dot_r = max(2, round(size * 0.045))
    dot_cx = round(size * 0.73)
    dot_cy = round((card_top + header_bottom) / 2)
    draw.ellipse(
        [dot_cx - dot_r, dot_cy - dot_r, dot_cx + dot_r, dot_cy + dot_r],
        fill=(250, 204, 21, 255),  # #FACC15
    )

    return canvas


def create_app_icon(
    output_path: Optional[Path] = None,
    overwrite: bool = True,
    source_image: Optional[Path] = None,
) -> Path:
    """Create or install the multi-resolution SmartLabel .ico file and return its path."""
    target = Path(output_path) if output_path else DEFAULT_ICON_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not overwrite and source_image is None:
        return target

    if source_image is not None:
        src = Path(source_image).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Source icon/image not found: {src}")
        if src.suffix.lower() == ".ico":
            if src != target.resolve():
                shutil.copy2(src, target)
            return target
        with Image.open(src) as img:
            rgba = img.convert("RGBA")
            rgba.save(target, format="ICO", sizes=ICON_SIZES)
        return target

    base = render_app_icon_image(256)
    base.save(target, format="ICO", sizes=ICON_SIZES)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or install SmartLabel Windows .ico asset.")
    parser.add_argument("--output", type=Path, default=None, help="Output .ico file path.")
    parser.add_argument(
        "--source",
        type=Path,
        default=None,
        help="Optional custom .ico, .png, or .jpg image to convert/install as the app icon.",
    )
    parser.add_argument(
        "--no-overwrite",
        action="store_true",
        help="Do not overwrite an existing icon file.",
    )
    args = parser.parse_args()
    path = create_app_icon(
        output_path=args.output,
        overwrite=not args.no_overwrite,
        source_image=args.source,
    )
    print(f"Generated app icon at: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
