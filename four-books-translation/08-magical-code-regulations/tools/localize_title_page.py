from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SOURCE = Path(
    r"F:\学习资料\待翻译文件\four-books-translation\08-magical-code-regulations\work\assets\source-title-page.png"
)
OUTPUT = SOURCE.with_name("source-title-page-localized.png")

# Noto Serif SC contains the full Simplified Chinese set in a single file;
# SimSun Bold on some Windows installations has no CJK glyphs and renders tofu.
FONT_SERIF = Path(r"C:\Windows\Fonts\NotoSerifSC-VF.ttf")
FONT_SERIF_BOLD = Path(r"C:\Windows\Fonts\NotoSerifSC-VF.ttf")


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_SERIF_BOLD if bold else FONT_SERIF), size)


def centered_text(draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, fnt, *, fill="black") -> None:
    draw.text(xy, text, font=fnt, fill=fill, anchor="mm")


def draw_star(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float) -> None:
    points = []
    for i in range(10):
        angle = -math.pi / 2 + i * math.pi / 5
        r = radius if i % 2 == 0 else radius * 0.42
        points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    draw.polygon(points, fill="black")


def arc_text(
    image: Image.Image,
    text: str,
    center: tuple[float, float],
    radius: float,
    start_deg: float,
    end_deg: float,
    fnt,
    *,
    clockwise: bool = True,
) -> None:
    """Draw upright Chinese glyphs along a circular arc."""
    draw = ImageDraw.Draw(image)
    # Slightly generous tracking makes short Chinese labels balance the source ring.
    advances = []
    for ch in text:
        box = draw.textbbox((0, 0), ch, font=fnt)
        advances.append(max(box[2] - box[0], box[3] - box[1]))
    tracking = max(10.0, min(28.0, sum(advances) * 0.16 / max(1, len(text))))
    total = sum(advances) + tracking * (len(text) - 1)
    arc_span = math.radians(abs(end_deg - start_deg)) * radius
    scale = min(1.0, arc_span / max(total, 1.0))
    if scale < 0.98:
        tracking *= scale
        total = sum(advances) + tracking * (len(text) - 1)
    start_rad = math.radians(start_deg)
    direction = 1.0 if clockwise else -1.0
    angle_cursor = start_rad + direction * (math.radians(abs(end_deg - start_deg)) - total / radius) / 2
    for ch, advance in zip(text, advances):
        angle = angle_cursor + direction * (advance / 2) / radius
        cx = center[0] + radius * math.cos(angle)
        cy = center[1] + radius * math.sin(angle)
        # Tangent direction.  Top arc uses clockwise order; bottom arc reads left-to-right.
        tangent = math.degrees(angle) + (90 if clockwise else -90)
        pad = int(max(advance, fnt.size) * 1.5)
        tile = Image.new("RGBA", (pad, pad), (255, 255, 255, 0))
        td = ImageDraw.Draw(tile)
        td.text((pad / 2, pad / 2), ch, font=fnt, fill="black", anchor="mm")
        tile = tile.rotate(-tangent, resample=Image.Resampling.BICUBIC, expand=True)
        image.alpha_composite(tile, (int(cx - tile.width / 2), int(cy - tile.height / 2)))
        angle_cursor += direction * (advance + tracking) / radius


def main() -> None:
    image = Image.open(SOURCE).convert("RGBA")
    original = image.copy()
    draw = ImageDraw.Draw(image)

    # Replace the four English title lines while keeping the original page geometry.
    draw.rectangle((180, 230, 1400, 840), fill="white")
    centered_text(draw, (792, 360), "魔法", font(126, bold=True))
    centered_text(draw, (792, 515), "监管", font(126, bold=True))
    centered_text(draw, (792, 670), "法典", font(126, bold=True))

    # Replace the circular seal wording.  The artwork and all non-text marks remain.
    cx, cy = 792, 1347
    outer_r, inner_r = 412, 350
    # Clear only the text band; restore the original emblem artwork inside it.
    draw.ellipse((cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r), fill="white")
    interior_mask = Image.new("L", image.size, 0)
    # The source ring lettering descends slightly into the inner side of the
    # band; stop the restore just inside the innermost rule so no English
    # fragments survive around the localized wording.
    restore_r = 325
    ImageDraw.Draw(interior_mask).ellipse(
        (cx - restore_r, cy - restore_r, cx + restore_r, cy + restore_r),
        fill=255,
    )
    image.paste(original, (0, 0), interior_mask)
    # Restore the ring geometry and the two side stars.
    for r, width in ((outer_r, 5), (392, 3), (inner_r, 4), (334, 2)):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline="black", width=width)
    draw_star(draw, cx - 367, cy, 18)
    draw_star(draw, cx + 367, cy, 18)
    # Keep glyphs inside the text band (between the r=350 and r=392 rules).
    arc_text(image, "魔法事务部", (cx, cy), 371, 185, 355, font(43, bold=True), clockwise=True)
    arc_text(image, "执法维持公平", (cx, cy), 371, 175, 5, font(40, bold=True), clockwise=False)
    # Crisp rule lines over the anti-aliased glyph edges preserve the seal geometry.
    for r, width in ((outer_r, 5), (392, 3), (inner_r, 4), (334, 2)):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline="black", width=width)

    # Replace the author name beneath the seal.
    draw.rectangle((350, 1840, 1235, 2020), fill="white")
    draw.line((405, 1864, 1178, 1864), fill="black", width=3)
    draw.line((405, 1999, 1178, 1999), fill="black", width=3)
    centered_text(draw, (792, 1930), "克里斯托弗·弗里戈", font(72, bold=True))

    image.save(OUTPUT, format="PNG", optimize=True)
    print(OUTPUT)


if __name__ == "__main__":
    main()
