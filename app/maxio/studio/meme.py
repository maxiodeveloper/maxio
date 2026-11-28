"""Put meme captions on an image. Three layouts, text always fitted to the picture.

- "classic": white capitals with a black outline, at the top and the bottom.
- "bar": a white bar above the picture with black text, like a posted screenshot.
- "subtitle": one line at the bottom on a dark strip.
"""

from __future__ import annotations

from PIL import Image, ImageDraw, ImageFont

LAYOUTS = {"classic": "Top and bottom", "bar": "Caption bar", "subtitle": "Subtitle"}
_BOLD = ("impact.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf")
_PLAIN = ("arialbd.ttf", "arial.ttf", "DejaVuSans.ttf")


def _font(names: tuple[str, ...], size: int) -> ImageFont.ImageFont:
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        line = ""
        for word in paragraph.split():
            trial = f"{line} {word}".strip()
            if line and draw.textlength(trial, font=font) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return lines


def fit(draw: ImageDraw.ImageDraw, text: str, names: tuple[str, ...], width: int, max_height: int,
        start: int) -> tuple[ImageFont.ImageFont, list[str], int]:
    """The largest font (from ``start`` down) whose wrapped text fits the box. Returns (font, lines, line height)."""
    size = start
    while True:
        font = _font(names, size)
        lines = wrap(draw, text, font, width)
        line_height = int(size * 1.15)
        widest = max((draw.textlength(ln, font=font) for ln in lines), default=0)
        if (len(lines) * line_height <= max_height and widest <= width) or size <= 12:
            return font, lines, line_height
        size = int(size * 0.9)


def _centered(draw: ImageDraw.ImageDraw, lines: list[str], font, line_height: int, width: int, top: int,
              fill, stroke: int = 0, stroke_fill=None) -> None:
    for i, line in enumerate(lines):
        x = (width - draw.textlength(line, font=font)) / 2
        draw.text((x, top + i * line_height), line, font=font, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)


def caption(img: Image.Image, top: str = "", bottom: str = "", layout: str = "classic") -> Image.Image:
    """A new image with the captions drawn in ``layout``. Empty texts leave the picture alone."""
    img = img.convert("RGB")
    top, bottom = top.strip(), bottom.strip()
    w, h = img.size
    margin = int(w * 0.04)
    if layout == "bar":
        text = "\n".join(t for t in (top, bottom) if t)
        if not text:
            return img
        probe = ImageDraw.Draw(img)
        font, lines, line_height = fit(probe, text, _PLAIN, w - 2 * margin, int(h * 0.45), int(w * 0.055))
        bar = len(lines) * line_height + 2 * margin
        out = Image.new("RGB", (w, h + bar), "white")
        out.paste(img, (0, bar))
        draw = ImageDraw.Draw(out)
        for i, line in enumerate(lines):
            draw.text((margin, margin + i * line_height), line, font=font, fill="black")
        return out
    out = img.copy()
    draw = ImageDraw.Draw(out, "RGBA")
    if layout == "subtitle":
        text = bottom or top
        if not text:
            return out
        font, lines, line_height = fit(draw, text, _PLAIN, w - 2 * margin, int(h * 0.25), int(w * 0.045))
        block = len(lines) * line_height + margin
        draw.rectangle([0, h - block - margin // 2, w, h], fill=(0, 0, 0, 150))
        _centered(draw, lines, font, line_height, w, h - block, "white")
        return out
    # classic
    for text, at_top in ((top, True), (bottom, False)):
        if not text:
            continue
        font, lines, line_height = fit(draw, text.upper(), _BOLD, w - 2 * margin, int(h * 0.3), int(w * 0.1))
        y = margin if at_top else h - margin - len(lines) * line_height
        stroke = max(2, font.size // 14)
        _centered(draw, lines, font, line_height, w, y, "white", stroke, "black")
    return out
