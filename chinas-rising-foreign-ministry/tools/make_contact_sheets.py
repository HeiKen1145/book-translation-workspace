from __future__ import annotations

import argparse
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def page_number(path: Path) -> int:
    match = re.search(r"(\d+)$", path.stem)
    return int(match.group(1)) if match else 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--per-sheet", type=int, default=20)
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--thumb-width", type=int, default=240)
    args = parser.parse_args()

    pages = sorted(args.input.glob("page-*.png"), key=page_number)
    if not pages:
        raise SystemExit(f"no page PNGs found in {args.input}")
    args.output.mkdir(parents=True, exist_ok=True)
    rows = math.ceil(args.per_sheet / args.columns)
    label_height = 24
    sample = Image.open(pages[0])
    thumb_height = round(sample.height * args.thumb_width / sample.width)
    sample.close()
    cell_width = args.thumb_width + 16
    cell_height = thumb_height + label_height + 16
    font = ImageFont.load_default()

    for offset in range(0, len(pages), args.per_sheet):
        group = pages[offset : offset + args.per_sheet]
        sheet = Image.new("RGB", (cell_width * args.columns, cell_height * rows), "white")
        draw = ImageDraw.Draw(sheet)
        for index, path in enumerate(group):
            row, column = divmod(index, args.columns)
            x = column * cell_width + 8
            y = row * cell_height + 8
            with Image.open(path) as image:
                thumb = image.convert("RGB")
                thumb.thumbnail((args.thumb_width, thumb_height))
                sheet.paste(thumb, (x, y))
            draw.text((x, y + thumb_height + 4), f"page {page_number(path)}", fill="black", font=font)
        first = page_number(group[0])
        last = page_number(group[-1])
        sheet.save(args.output / f"contact-{first:03d}-{last:03d}.jpg", quality=88, optimize=True)


if __name__ == "__main__":
    main()
