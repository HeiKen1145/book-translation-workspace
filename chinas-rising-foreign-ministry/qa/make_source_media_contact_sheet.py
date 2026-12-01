from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("media_dir", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    paths = sorted(args.media_dir.glob("image*.*"), key=lambda path: int("".join(filter(str.isdigit, path.stem))))
    tile_w, tile_h = 360, 280
    sheet = Image.new("RGB", (tile_w * 3, tile_h * ((len(paths) + 2) // 3)), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, path in enumerate(paths):
        with Image.open(path) as image:
            image = image.convert("RGBA")
            original = image.size
            if image.width < 150 and image.height < 80:
                scale = min(10, max(2, 220 // max(1, image.width)))
                image = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
            background = Image.new("RGBA", image.size, "#666666")
            background.alpha_composite(image)
            image = background.convert("RGB")
            image.thumbnail((tile_w - 24, tile_h - 52))
            x = (index % 3) * tile_w + (tile_w - image.width) // 2
            y = (index // 3) * tile_h + 28 + (tile_h - 52 - image.height) // 2
            sheet.paste(image, (x, y))
            label = f"{path.name}  {original[0]}x{original[1]}"
            draw.text(((index % 3) * tile_w + 8, (index // 3) * tile_h + 8), label, fill="black", font=font)
            draw.rectangle(((index % 3) * tile_w, (index // 3) * tile_h, (index % 3 + 1) * tile_w - 1, (index // 3 + 1) * tile_h - 1), outline="#BBBBBB")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.output, quality=90)


if __name__ == "__main__":
    main()
