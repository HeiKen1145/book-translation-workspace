from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1] / "01-how-china-escaped-shock-therapy"
MANIFEST = ROOT / "work" / "media-manifest.jsonl"
OUTPUT = ROOT / "work" / "media" / "localized"
FONT = Path("C:/Windows/Fonts/msyh.ttc")


def box(x0, y0, x1, y1, text, size=15, anchor="mm", angle=0, align="center"):
    return {"rect": (x0, y0, x1, y1), "text": text, "size": size, "anchor": anchor, "angle": angle, "align": align}


# White boxes cover only typographic regions in the source raster. Plot geometry,
# data marks and numeric tick labels remain byte-for-byte visible in the upscaled
# base layer. Coordinates refer to the original 500px-wide source figures.
OVERLAYS = {
    "fig0.1.jpg": [
        box(0, 58, 24, 226, "占比（%）", 11, angle=90),
        box(205, 296, 302, 328, "年份", 12),
        box(117, 8, 190, 69, "中国\n俄罗斯", 12),
    ],
    "fig0.2.jpg": [
        box(0, 0, 23, 275, "实际美元（2018年，市场汇率）", 8, angle=90),
        box(82, 6, 493, 101, "中国整体　　俄罗斯整体\n中国后99%　　俄罗斯后99%\n中国后50%　　俄罗斯后50%", 9),
        box(180, 286, 320, 314, "年份", 11),
    ],
    "fig0.3.jpg": [
        box(0, 50, 23, 226, "指数（1980=100，对数刻度）", 9, angle=90),
        box(299, 92, 495, 178, "苏联/俄罗斯通胀\n苏联/俄罗斯GDP\n（俄罗斯数据始于1991年）", 10),
        box(180, 280, 320, 307, "年份", 11),
    ],
    "fig0.4.jpg": [
        box(0, 50, 23, 228, "指数（1980=100，线性刻度）", 9, angle=90),
        box(117, 8, 228, 64, "中国通胀\n中国GDP", 11),
        box(180, 286, 320, 314, "年份", 11),
    ],
    "fig0.5.jpg": [
        box(193, 0, 310, 23, "零售商品", 14),
        box(0, 62, 23, 237, "百分比", 11, angle=90),
        box(210, 278, 300, 303, "年份", 11),
        box(338, 25, 493, 108, "市场定价\n政府指导价\n政府定价", 10),
    ],
    "fig0.6.jpg": [
        box(183, 0, 317, 23, "农产品", 14),
        box(0, 62, 23, 240, "百分比", 11, angle=90),
        box(210, 285, 300, 310, "年份", 11),
        box(338, 25, 493, 108, "市场定价\n政府指导价\n政府定价", 10),
    ],
    "fig0.7.jpg": [
        box(176, 0, 327, 23, "生产资料", 14),
        box(0, 62, 23, 237, "百分比", 11, angle=90),
        box(210, 280, 300, 305, "年份", 11),
        box(338, 25, 493, 108, "市场定价\n政府指导价\n政府定价", 10),
    ],
    "fig2.1.jpg": [
        box(95, 0, 430, 22, "消费价格通货膨胀，1940—1950年", 12),
        box(0, 92, 20, 228, "消费价格指数", 9, angle=90),
        box(205, 325, 295, 351, "年份", 11),
    ],
    "fig2.2.jpg": [
        box(35, 0, 210, 36, "第一次世界大战\n52个月", 11),
        box(278, 0, 455, 36, "第二次世界大战\n52个月", 11),
        box(70, 62, 142, 105, "价格", 9),
        box(96, 105, 206, 155, "生产", 9),
        box(310, 62, 420, 108, "生产", 9),
        box(372, 103, 452, 154, "价格", 9),
        box(196, 37, 260, 104, "77.8%\n增幅", 8),
        box(196, 96, 260, 163, "25%\n增幅", 8),
        box(447, 22, 500, 94, "131%\n增幅", 8),
        box(447, 98, 500, 174, "21.8%\n增幅", 8),
        box(0, 157, 82, 206, "1914年7月", 8),
        box(198, 157, 280, 206, "1918年11月", 8),
        box(270, 157, 352, 206, "1939年8月", 8),
        box(423, 157, 500, 206, "1943年12月", 8),
    ],
    "fig2.3.jpg": [
        box(0, 0, 228, 24, "按1940年价格计算（十亿美元）", 9),
        box(342, 0, 500, 24, "按1940年价格计算（十亿美元）", 9),
        box(36, 25, 125, 50, "美国", 10),
        box(380, 25, 482, 72, "国民生产总值", 8),
        box(380, 78, 482, 125, "政府支出", 8),
        box(380, 128, 482, 196, "私人资本形成总额", 8),
        box(380, 202, 482, 248, "消费支出", 8),
    ],
    "fig3.1.jpg": [
        box(90, 0, 495, 40, "中华人民共和国物价指数，1949年12月—1950年12月\n（1949年12月=100）", 10),
        box(0, 85, 18, 210, "指数", 10, angle=90),
        box(145, 260, 495, 295, "总指数　　　　食品　　　　棉布", 10),
    ],
    "fig6.1.jpg": [
        box(0, 0, 84, 26, "利润率\n1980", 7),
        box(166, 0, 250, 26, "利润率\n1985", 7),
        box(333, 0, 417, 26, "利润率\n1986", 7),
        box(52, 156, 118, 174, "工业部门", 7),
        box(218, 156, 286, 174, "工业部门", 7),
        box(385, 156, 453, 174, "工业部门", 7),
        box(0, 176, 84, 204, "利润率\n1987", 7),
        box(166, 176, 250, 204, "利润率\n1988", 7),
        box(333, 176, 417, 204, "利润率\n1989", 7),
        box(52, 338, 118, 357, "工业部门", 7),
        box(218, 338, 286, 357, "工业部门", 7),
        box(385, 338, 453, 357, "工业部门", 7),
    ],
    "fig6.2.jpg": [
        box(92, 0, 495, 22, "1979年国有企业投资利润率", 14),
        box(0, 20, 100, 39, "手表", 9),
        box(0, 39, 100, 59, "工业橡胶", 9),
        box(0, 59, 100, 79, "针织品", 9),
        box(0, 79, 100, 99, "自行车", 9),
        box(0, 99, 100, 119, "燃料与油漆", 9),
        box(0, 119, 100, 139, "石油", 9),
        box(0, 139, 100, 159, "医药", 9),
        box(0, 159, 100, 179, "缝纫机", 9),
        box(0, 179, 100, 199, "木材", 9),
        box(0, 199, 100, 219, "水泥", 9),
        box(0, 219, 100, 239, "化工", 9),
        box(0, 239, 100, 259, "煤炭", 9),
        box(0, 259, 100, 279, "铁矿石", 9),
        box(0, 279, 100, 301, "化肥", 9),
        box(180, 280, 258, 307, "平均", 9),
        box(170, 340, 460, 364, "投资利润率（%）", 11),
    ],
    "fig8.1.jpg": [
        box(170, 0, 430, 23, "中国的通货膨胀，1986—1990年", 13),
        box(0, 75, 20, 225, "百分比", 10, angle=90),
        box(112, 30, 285, 83, "消费价格指数\n零售物价指数", 10),
    ],
}


def fit_font(text: str, width: int, height: int, preferred: int) -> ImageFont.FreeTypeFont:
    size = preferred
    while size >= 7:
        font = ImageFont.truetype(str(FONT), size)
        draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        lines = text.splitlines() or [text]
        boxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
        max_width = max((b[2] - b[0] for b in boxes), default=0)
        total_height = sum(b[3] - b[1] for b in boxes) + max(0, len(lines) - 1) * max(2, size // 4)
        if max_width <= width and total_height <= height:
            return font
        size -= 1
    return ImageFont.truetype(str(FONT), 7)


def overlay(image: Image.Image, spec: dict) -> None:
    x0, y0, x1, y1 = spec["rect"]
    region_w = x1 - x0
    region_h = y1 - y0
    if spec.get("angle"):
        label = Image.new("RGBA", (region_h * 4, region_w * 4), (255, 255, 255, 255))
        font = fit_font(spec["text"], label.width - 8, label.height - 8, spec["size"] * 4)
        draw = ImageDraw.Draw(label)
        draw.multiline_text((label.width / 2, label.height / 2), spec["text"], font=font, fill="black", anchor="mm", align="center", spacing=4)
        label = label.rotate(spec["angle"], expand=True, fillcolor="white").resize((region_w, region_h), Image.Resampling.LANCZOS)
        image.paste(label.convert("RGB"), (x0, y0))
        return
    draw = ImageDraw.Draw(image)
    draw.rectangle((x0, y0, x1, y1), fill="white")
    font = fit_font(spec["text"], region_w - 6, region_h - 4, spec["size"])
    draw.multiline_text(((x0 + x1) / 2, (y0 + y1) / 2), spec["text"], font=font, fill="black", anchor="mm", align="center", spacing=2)


def localize(source: Path, target: Path, specs: list[dict]) -> None:
    with Image.open(source) as opened:
        image = opened.convert("RGB")
    for spec in specs:
        overlay(image, spec)
    image = image.resize((image.width * 4, image.height * 4), Image.Resampling.LANCZOS)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, dpi=(300, 300), optimize=True)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line) for line in MANIFEST.read_text(encoding="utf-8").splitlines() if line.strip()]
    figures = photos = 0
    for row in rows:
        if not str(row.get("disposition", "")).startswith("include:"):
            continue
        source = Path(str(row["extracted_path"]))
        if row["role"] == "photo":
            target = OUTPUT / source.name
            shutil.copy2(source, target)
            row["qa_status"] = "source-photo-preserved"
            photos += 1
        else:
            if source.name not in OVERLAYS:
                raise SystemExit(f"Missing Chinese overlay specification: {source.name}")
            target = OUTPUT / source.with_suffix(".png").name
            localize(source, target, OVERLAYS[source.name])
            row["qa_status"] = "chinese-labels-replaced-plot-geometry-preserved"
            figures += 1
        row["derivative_path"] = str(target)
        row["alt_target"] = row["references"][0].get("caption_source", "")
    MANIFEST.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    report = {"localized_figures": figures, "preserved_photos": photos, "total": figures + photos, "method": "label-region replacement over upscaled source; plot geometry preserved"}
    (ROOT / "qa" / "figure-localization-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
