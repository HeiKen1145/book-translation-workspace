from __future__ import annotations

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("images", nargs="+", type=Path)
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--thumb-width", type=int, default=430)
    args = parser.parse_args()

    label_height = 42
    gap = 18
    prepared: list[tuple[Image.Image, str]] = []
    for path in args.images:
        image = Image.open(path).convert("RGB")
        ratio = args.thumb_width / image.width
        thumb = image.resize((args.thumb_width, round(image.height * ratio)))
        prepared.append((thumb, path.stem))

    cell_height = max(image.height for image, _ in prepared) + label_height
    rows = math.ceil(len(prepared) / args.columns)
    sheet = Image.new(
        "RGB",
        (
            args.columns * args.thumb_width + (args.columns + 1) * gap,
            rows * cell_height + (rows + 1) * gap,
        ),
        "#d9d9d9",
    )
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=22)
    for index, (image, label) in enumerate(prepared):
        row, col = divmod(index, args.columns)
        x = gap + col * (args.thumb_width + gap)
        y = gap + row * (cell_height + gap)
        sheet.paste(image, (x, y))
        draw.text((x, y + image.height + 8), label, fill="black", font=font)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.output, quality=92)


if __name__ == "__main__":
    main()
