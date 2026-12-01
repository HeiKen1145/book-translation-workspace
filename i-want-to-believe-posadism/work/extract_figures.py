"""Extract verified figure regions without altering immutable source pages."""
import hashlib
import json
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
FIGURES = [
    (1, 131, (300, 361, 1052, 818), "1968年12月10日《红旗》选页：伯特兰·罗素为26名托洛茨基主义者辩护的声明。"),
    (2, 132, (311, 528, 1060, 1113), "安赫尔·范胡尔参加法国人权游行，1978年。由Factor el Blog提供。"),
    (3, 139, (278, 667, 1075, 1172), "波萨达斯派第四国际意大利支部革命共产党（托洛茨基主义），1973年。"),
    (4, 160, (520, 283, 851, 776), "J.波萨达斯。刊于2003年8月《福尔特现象时报》（Fortean Times）。"),
    (5, 180, (457, 808, 912, 1502), "但丁·米纳佐利，1994年。"),
    (6, 198, (264, 166, 1118, 1464), "网络迷因。均由星际工人联盟—波萨达斯派的传播员同志提供。"),
]
def main():
    out = ROOT / "work" / "assets" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    manifest=[]
    for number, page, box, caption in FIGURES:
        source = ROOT / "work" / "pages-160dpi" / f"page-{page:03d}.png"
        target = out / f"figure-{number:02d}.png"
        im = Image.open(source)
        if im.size != (1360,1760):
            raise ValueError((str(source),im.size,"crop coordinates require 1360x1760"))
        region = im.crop(box)
        region.save(target)
        manifest.append({"id":f"fig-{number:02d}","source_pdf_page":page,"source_printed_page":page-13,"source_page_image":str(source.relative_to(ROOT)),"crop_px":box,"image":str(target.relative_to(ROOT)),"width":region.width,"height":region.height,"sha256":hashlib.sha256(target.read_bytes()).hexdigest(),"caption_zh":caption,"status":"extracted;page_region_checked;output_placement_pending","image_text_translation":"pending for figures 1, 2 and 6; other photographs contain no substantive legible textual labels"})
    (out / "manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"figures":len(manifest),"output":str(out)},ensure_ascii=False))
if __name__ == "__main__": main()

