from __future__ import annotations

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PALETTES = {
    "ia": (180, 108, 255),
    "devops": (91, 255, 178),
    "seguridad": (255, 92, 116),
    "datos": (85, 223, 255),
    "iot": (255, 190, 85),
    "python": (85, 223, 255),
}


_FONTS_DIR = Path(__file__).resolve().parent.parent / "app" / "static" / "fonts"


def _font(size: int, bold: bool = False):
    suffix = "-semibold.ttf" if bold else "-regular.ttf"
    dejavu = "/usr/share/fonts/truetype/dejavu"
    for candidate in (
        _FONTS_DIR / f"jbm{suffix}",
        Path(dejavu) / ("DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"),
    ):
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default(size=size)


def _accent_for(category: str) -> tuple[int, int, int]:
    category = category.lower()
    return next((color for key, color in PALETTES.items() if key in category), (91, 255, 178))


def _render(metadata: dict, size: tuple[int, int], output: Path) -> None:
    width, height = size
    accent = _accent_for(str(metadata.get("category", "")))
    image = Image.new("RGB", size, (4, 9, 11))
    draw = ImageDraw.Draw(image)
    step = max(40, width // 24)
    grid_color = tuple(max(8, channel // 12) for channel in accent)
    for x in range(0, width, step):
        draw.line((x, 0, x, height), fill=grid_color, width=1)
    for y in range(0, height, step):
        draw.line((0, y, width, y), fill=grid_color, width=1)

    margin = int(width * 0.065)
    draw.rectangle((margin, margin, width - margin, height - margin), outline=accent, width=2)
    label_font = _font(max(18, width // 55), bold=True)
    title_font = _font(max(38, width // 22), bold=True)
    small_font = _font(max(16, width // 65))
    post_type = str(metadata.get("type", "TUTORIAL")).upper()
    category = str(metadata.get("category", "ENGINEERING")).upper()
    label = f"{post_type} / {category}"
    draw.text((margin + 35, margin + 30), label, font=label_font, fill=accent)

    max_chars = 30 if width > height else 22
    title_lines = textwrap.wrap(str(metadata.get("title", "Guía técnica")), width=max_chars)[:4]
    y = margin + int(height * 0.22)
    for line in title_lines:
        draw.text((margin + 35, y), line, font=title_font, fill=(222, 242, 235))
        y += int(title_font.size * 1.22)

    tags = "  ".join(f"#{tag}" for tag in metadata.get("tags", [])[:5])
    draw.text((margin + 35, height - margin - 78), tags, font=small_font, fill=(130, 160, 151))
    draw.text(
        (width - margin - 240, height - margin - 42), "enrique.dev >_", font=small_font, fill=accent
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG", optimize=True)


def generate_social_cards(metadata: dict, slug: str, output_root: Path) -> list[Path]:
    directory = output_root / slug
    outputs = [
        directory / "cover-1200x630.png",
        directory / "cover-1080x1080.png",
    ]
    _render(metadata, (1200, 630), outputs[0])
    _render(metadata, (1080, 1080), outputs[1])
    return outputs
