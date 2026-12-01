from __future__ import annotations

import argparse
import json
from pathlib import Path


REPLACEMENTS = [
    ("California州Stanford的Hoover Institution Archives", "加利福尼亚州斯坦福大学胡佛研究所档案馆"),
    ("Harvard University John F. Kennedy School of Government", "哈佛大学约翰·F.肯尼迪政府学院"),
    ("Organization for Economic Cooperation and Development", "经济合作与发展组织"),
    ("European Bank for Reconstruction and Development", "欧洲复兴开发银行"),
    ("Universities’ China Committee in London", "伦敦大学中国委员会"),
    ("Cambridge Political Economy Trust", "剑桥政治经济学信托基金"),
    ("New School for Social Research", "社会研究新学院"),
    ("University of Massachusetts Amherst", "马萨诸塞大学阿默斯特分校"),
    ("International Monetary Fund", "国际货币基金组织"),
    ("University of Cambridge", "剑桥大学"),
    ("University of Zürich", "苏黎世大学"),
    ("European Recovery Program", "欧洲复兴计划"),
    ("New School Economics", "新学院经济学系"),
    ("Political Economy Research Institute", "政治经济学研究所"),
    ("Harvard University economics faculty", "哈佛大学经济学系"),
    ("Harvard University", "哈佛大学"),
    ("Cambridge Trust", "剑桥信托基金"),
    ("Suzy Paine Fund", "苏齐·佩恩基金"),
    ("Greta Burkill Fund", "格蕾塔·伯基尔基金"),
    ("Bruckmann Fund", "布鲁克曼基金"),
    ("Mont Pelerin Society", "蒙佩勒兰学会"),
    ("Oxford经济学家", "牛津大学经济学家"),
    ("Kiel世界经济研究所", "基尔世界经济研究所"),
    ("Peter Nolan and Dong Fureng", "彼得·诺兰和董辅礽"),
    ("Wilhelm（Willy）Linder", "威廉（威利）·林德尔"),
    ("Leonid Kantorovich", "列昂尼德·康托罗维奇"),
    ("Włodzimierz Brus", "弗沃齐米日·布鲁斯"),
    ("Mikhail Gorbachev", "米哈伊尔·戈尔巴乔夫"),
    ("Boris Yeltsin", "鲍里斯·叶利钦"),
    ("Milton Friedman", "米尔顿·弗里德曼"),
    ("Rose Friedman", "罗斯·弗里德曼"),
    ("Friedman and Friedman", "弗里德曼夫妇"),
    ("Friedman and Schwartz", "弗里德曼和施瓦茨"),
    ("Friedman and Hayek", "弗里德曼和哈耶克"),
    ("Sachs and Lipton", "萨克斯和利普顿"),
    ("Lipton and Sachs", "利普顿和萨克斯"),
    ("Kornai et al.", "科尔奈等"),
    ("Sir John Hicks", "约翰·希克斯爵士"),
    ("Herbert Giersch", "赫伯特·吉尔施"),
    ("James Tobin", "詹姆斯·托宾"),
    ("Otmar Emminger", "奥特玛·埃明格"),
    ("Aleksander Bajt", "亚历山大·巴伊特"),
    ("Márton Tardos", "马顿·陶尔多什"),
    ("George Soros", "乔治·索罗斯"),
    ("Walter Eucken", "瓦尔特·欧肯"),
    ("Ludwig Erhard", "路德维希·艾哈德"),
    ("Delfim Netto", "德尔芬·内图"),
    ("Salvador Allende", "萨尔瓦多·阿连德"),
    ("David Lipton", "戴维·利普顿"),
    ("Jeffrey Sachs", "杰弗里·萨克斯"),
    ("Dwight Perkins", "德怀特·珀金斯"),
    ("Peter Nolan", "彼得·诺兰"),
    ("Edwin Lim", "林重庚"),
    ("Joseph Stiglitz", "约瑟夫·斯蒂格利茨"),
    ("Clement Attlee", "克莱门特·艾德礼"),
    ("Ota Šik", "奥塔·锡克"),
    ("Bretton Woods", "布雷顿森林"),
    ("World Bank", "世界银行"),
    ("Soviet Union", "苏联"),
    ("Virginia学派", "弗吉尼亚学派"),
    ("Chicago boys", "芝加哥男孩"),
    ("Kornai", "科尔奈"),
    ("Friedman", "弗里德曼"),
    ("Erhard", "艾哈德"),
    ("Tobin", "托宾"),
    ("Hayek", "哈耶克"),
    ("Brus", "布鲁斯"),
    ("Šik", "锡克"),
    ("Stalin", "斯大林"),
    ("Marx", "马克思"),
    ("Pinochet", "皮诺切特"),
    ("János 科尔奈", "亚诺什·科尔奈"),
    ("Giersch", "吉尔施"),
    ("Schneider", "施奈德"),
    ("Linder", "林德尔"),
    ("Cairncross", "凯恩克罗斯"),
    ("Emminger", "埃明格"),
    ("Tardos", "陶尔多什"),
    ("Soros", "索罗斯"),
    ("Balcerowicz", "巴尔采罗维奇"),
    ("Sachs", "萨克斯"),
    ("Nobel", "诺贝尔"),
    ("Moscow", "莫斯科"),
    ("Athens", "雅典"),
    ("Berlin", "柏林"),
    ("Cambridge", "剑桥"),
    ("London", "伦敦"),
    ("New York", "纽约"),
    ("Nuremberg", "纽伦堡"),
    ("Amherst", "阿默斯特"),
    ("Hong Kong", "香港"),
    ("Harvard", "哈佛"),
    ("Brazil", "巴西"),
    ("Venezuela", "委内瑞拉"),
    ("Chile", "智利"),
    ("Mexico", "墨西哥"),
    ("Argentina", "阿根廷"),
    ("Henan", "河南"),
]


ACKNOWLEDGEMENT_PLACES = {
    "preface-s0005": [("Peter", "彼得·诺兰")],
    "preface-s0009": [
        ("Berlin", "柏林"),
        ("Cambridge", "剑桥"),
        ("London", "伦敦"),
        ("New York", "纽约"),
        ("Nuremberg", "纽伦堡"),
        ("Amherst", "阿默斯特"),
    ]
}


def normalize(text: str, segment_id: str) -> str:
    for source, target in REPLACEMENTS:
        text = text.replace(source, target)
    for source, target in ACKNOWLEDGEMENT_PLACES.get(segment_id, []):
        text = text.replace(source, target)
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize narrative proper nouns to mainland Chinese scholarly usage")
    parser.add_argument("translation_dir", type=Path)
    args = parser.parse_args()

    changed_files = 0
    changed_rows = 0
    replacements = 0
    for path in sorted(args.translation_dir.glob("*.jsonl")):
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        file_changed = False
        for row in rows:
            if row.get("status") not in {"reviewed", "approved"} or str(row.get("id", "")).startswith("fn-"):
                continue
            before = str(row.get("target_text", ""))
            after = normalize(before, str(row.get("id", "")))
            if after != before:
                row["target_text"] = after
                file_changed = True
                changed_rows += 1
                replacements += sum(before.count(source) for source, _ in REPLACEMENTS)
                replacements += sum(before.count(source) for source, _ in ACKNOWLEDGEMENT_PLACES.get(str(row.get("id", "")), []))
        if file_changed:
            path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                encoding="utf-8",
            )
            changed_files += 1
    print(json.dumps({"changed_files": changed_files, "changed_rows": changed_rows, "replacements": replacements}, ensure_ascii=False))


if __name__ == "__main__":
    main()
