from __future__ import annotations

import argparse
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


PAGE_RE = re.compile(r"page-(\d+)\.png$", re.IGNORECASE)


def page_number(path: Path) -> int:
    match = PAGE_RE.search(path.name)
    if not match:
        raise ValueError(f"Unexpected page image name: {path.name}")
    return int(match.group(1))


def main() -> None:
    parser = argparse.ArgumentParser(description="Build labelled contact sheets from rendered DOCX page PNGs.")
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--pages-per-sheet", type=int, default=12)
    parser.add_argument("--columns", type=int, default=3)
    parser.add_argument("--thumb-width", type=int, default=360)
    args = parser.parse_args()

    pages = sorted(args.input_dir.glob("page-*.png"), key=page_number)
    if not pages:
        raise SystemExit(f"No page-*.png files found in {args.input_dir}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = (args.pages_per_sheet + args.columns - 1) // args.columns
    label_height = 30
    gutter = 18

    with Image.open(pages[0]) as first:
        thumb_height = round(args.thumb_width * first.height / first.width)

    cell_width = args.thumb_width + gutter * 2
    cell_height = thumb_height + label_height + gutter * 2
    font = ImageFont.load_default(size=18)

    for sheet_index, start in enumerate(range(0, len(pages), args.pages_per_sheet), start=1):
        chunk = pages[start : start + args.pages_per_sheet]
        canvas = Image.new("RGB", (cell_width * args.columns, cell_height * rows), "#d9d9d9")
        draw = ImageDraw.Draw(canvas)

        for offset, page_path in enumerate(chunk):
            row, column = divmod(offset, args.columns)
            x = column * cell_width + gutter
            y = row * cell_height + gutter
            with Image.open(page_path) as page:
                rendered = page.convert("RGB")
                rendered.thumbnail((args.thumb_width, thumb_height), Image.Resampling.LANCZOS)
                canvas.paste(rendered, (x, y + label_height))
            draw.text((x, y + 3), f"Page {page_number(page_path)}", fill="black", font=font)

        first_page = page_number(chunk[0])
        last_page = page_number(chunk[-1])
        out = args.output_dir / f"contact-{sheet_index:02d}-pages-{first_page:03d}-{last_page:03d}.png"
        canvas.save(out, optimize=True)

    print({"pages": len(pages), "sheets": (len(pages) + args.pages_per_sheet - 1) // args.pages_per_sheet})


if __name__ == "__main__":
    main()
