from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PAPER = (250, 248, 244)
INK = (28, 26, 23)
MUTED = (110, 103, 93)
LINE = (214, 207, 194)
ACCENT = (180, 69, 31)

_FONTS_DIR = Path(__file__).resolve().parent.parent / "app" / "static" / "fonts"

_SERIF = (
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
)
_SANS = (
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    str(_FONTS_DIR / "jbm-regular.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
)


def _font(candidates: tuple[str, ...], size: int):
    for candidate in candidates:
        path = Path(candidate)
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default(size=size)


def _serif(size: int):
    return _font(_SERIF, size)


def _sans(size: int):
    return _font(_SANS, size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: float) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if not current or draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _fit_title(
    draw: ImageDraw.ImageDraw,
    title: str,
    max_width: float,
    max_lines: int,
    start: int,
    minimum: int,
) -> tuple[object, list[str], int]:
    size = start
    while size > minimum:
        font = _serif(size)
        lines = _wrap(draw, title, font, max_width)
        if len(lines) <= max_lines:
            return font, lines, size
        size -= 2
    font = _serif(minimum)
    lines = _wrap(draw, title, font, max_width)[:max_lines]
    if len(lines) == max_lines:
        lines[-1] = lines[-1].rstrip(".,;:") + "…"
    return font, lines, minimum


def _render(metadata: dict, size: tuple[int, int], output: Path) -> None:
    width, height = size
    landscape = width >= height
    image = Image.new("RGB", size, PAPER)
    draw = ImageDraw.Draw(image)

    margin = int(width * (0.07 if landscape else 0.078))
    content_width = width - 2 * margin

    label_font = _sans(max(15, width // 70))
    top = int(height * 0.08) if landscape else int(height * 0.072)
    post_type = str(metadata.get("type", "tutorial")).replace("_", " ").upper()
    category = str(metadata.get("category", "Notas técnicas")).upper()
    draw.text((margin, top), f"{post_type} · {category}", font=label_font, fill=ACCENT)

    brand = "ENRIQUE SUÁREZ"
    brand_width = draw.textlength(brand, font=label_font)
    draw.text((width - margin - brand_width, top), brand, font=label_font, fill=MUTED)

    rule_y = top + int(label_font.size * 1.9)
    draw.line((margin, rule_y, width - margin, rule_y), fill=LINE, width=1)

    title = str(metadata.get("title", "Guía técnica"))
    start_size = int(width / 16) if landscape else int(width / 11.5)
    minimum_size = max(34, start_size // 2)
    max_lines = 4 if landscape else 5
    font, lines, used_size = _fit_title(
        draw, title, content_width, max_lines, start_size, minimum_size
    )
    line_height = int(used_size * 1.24)
    block_height = line_height * len(lines)

    footer_font = _sans(max(14, width // 75))
    footer_rule_y = height - margin - int(footer_font.size * 2.2)
    available_top = rule_y + int(height * 0.06)
    available_bottom = footer_rule_y - int(height * 0.05)
    y = available_top + max(0, (available_bottom - available_top - block_height) // 2)
    for line in lines:
        draw.text((margin, y), line, font=font, fill=INK)
        y += line_height

    draw.line((margin, footer_rule_y, width - margin, footer_rule_y), fill=LINE, width=1)
    footer_y = footer_rule_y + int(footer_font.size * 0.9)
    tags = " · ".join(str(tag) for tag in metadata.get("tags", [])[:5])
    draw.text((margin, footer_y), tags, font=footer_font, fill=MUTED)
    site = "bi0punk.github.io"
    site_width = draw.textlength(site, font=footer_font)
    draw.text((width - margin - site_width, footer_y), site, font=footer_font, fill=MUTED)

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
