from __future__ import annotations

import re
import unicodedata
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from techbrief.core import Article

WIDTH = 1200
HEIGHT = 627

CATEGORY_LABELS = {
    "artificial_intelligence": "ARTIFICIAL INTELLIGENCE",
    "semiconductors": "SEMICONDUCTORS",
    "healthcare_technology": "HEALTHCARE TECHNOLOGY",
    "automotive_technology": "AUTOMOTIVE TECHNOLOGY",
    "information_technology": "INFORMATION TECHNOLOGY",
    "emerging_technology": "EMERGING TECHNOLOGY",
}

CATEGORY_COLORS = {
    "artificial_intelligence": (67, 220, 205),
    "semiconductors": (102, 183, 255),
    "healthcare_technology": (120, 224, 173),
    "automotive_technology": (255, 183, 105),
    "information_technology": (162, 165, 255),
    "emerging_technology": (200, 150, 255),
}


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ("arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf")
        if bold
        else ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf")
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _plain_text(value: str) -> str:
    value = (
        value.replace("—", ":")
        .replace("–", "-")
        .replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
    )
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    ascii_text = re.sub(r"\s+:", ":", ascii_text)
    return re.sub(r"\s+", " ", ascii_text).strip()


def _wrap(text: str, font: ImageFont.ImageFont, draw: ImageDraw.ImageDraw, width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def render_branded_card(article: Article) -> bytes:
    image = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    accent = CATEGORY_COLORS.get(article.category, (87, 198, 222))

    start = (8, 24, 46)
    end = (17, 57, 84)
    for y in range(HEIGHT):
        ratio = y / (HEIGHT - 1)
        color = tuple(round(start[i] + (end[i] - start[i]) * ratio) for i in range(3))
        draw.line((0, y, WIDTH, y), fill=color)

    draw.rectangle((0, 0, 13, HEIGHT), fill=accent)
    draw.text((72, 46), "TECH BRIEF", fill=(244, 249, 255), font=_font(29, bold=True))
    draw.line((72, 91, 292, 91), fill=accent, width=4)

    category = CATEGORY_LABELS.get(article.category, "TECHNOLOGY")
    category_font = _font(19, bold=True)
    category_width = draw.textbbox((0, 0), category, font=category_font)[2]
    draw.rounded_rectangle(
        (72, 124, 96 + category_width, 166),
        radius=18,
        fill=(24, 75, 101),
        outline=accent,
        width=1,
    )
    draw.text((86, 134), category, fill=accent, font=category_font)

    title = _plain_text(article.title)
    text_width = 735
    title_font: ImageFont.ImageFont = _font(60, bold=True)
    title_lines = _wrap(title, title_font, draw, text_width)
    for size in (56, 50, 44):
        if len(title_lines) <= 3:
            break
        title_font = _font(size, bold=True)
        title_lines = _wrap(title, title_font, draw, text_width)
    if len(title_lines) > 3:
        title_lines = title_lines[:3]
        last_line = title_lines[-1]
        while last_line and draw.textbbox((0, 0), last_line + "...", font=title_font)[2] > text_width:
            last_line = last_line.rsplit(" ", 1)[0] if " " in last_line else last_line[:-1]
        title_lines[-1] = last_line.rstrip(" .") + "..."

    draw.multiline_text(
        (72, 218),
        "\n".join(title_lines),
        fill=(255, 255, 255),
        font=title_font,
        spacing=13,
    )

    center_x, center_y = 1008, 336
    for radius, width in ((150, 2), (112, 2), (76, 2)):
        draw.ellipse(
            (center_x - radius, center_y - radius, center_x + radius, center_y + radius),
            outline=accent,
            width=width,
        )
    chip_left, chip_top, chip_right, chip_bottom = 954, 282, 1062, 390
    draw.rounded_rectangle(
        (chip_left, chip_top, chip_right, chip_bottom),
        radius=14,
        outline=(235, 246, 255),
        width=4,
    )
    draw.rounded_rectangle(
        (chip_left + 22, chip_top + 22, chip_right - 22, chip_bottom - 22),
        radius=7,
        fill=accent,
    )
    for offset in (0, 1, 2, 3):
        x = chip_left + 16 + offset * 25
        draw.line((x, chip_top - 21, x, chip_top), fill=accent, width=3)
        draw.line((x, chip_bottom, x, chip_bottom + 21), fill=accent, width=3)
        y = chip_top + 16 + offset * 25
        draw.line((chip_left - 21, y, chip_left, y), fill=accent, width=3)
        draw.line((chip_right, y, chip_right + 21, y), fill=accent, width=3)

    draw.text(
        (72, 554),
        "TECHNOLOGY  |  INDUSTRY  |  INSIGHT",
        fill=(177, 203, 222),
        font=_font(18, bold=True),
    )
    draw.text((1044, 554), "TECH BRIEF", fill=accent, font=_font(16, bold=True))

    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()
