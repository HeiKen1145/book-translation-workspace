"""Create narrowly-scoped, page-verified cleanup decisions for chapter 18 notes."""
import json
import sys
from pathlib import Path

base = Path(sys.argv[1])
output = Path(sys.argv[2])
rows = [json.loads(line) for line in base.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
by_id = {row["id"]: row for row in rows}
if len(by_id) != len(rows):
    raise ValueError("Duplicate segment IDs")
if output.exists():
    raise FileExistsError(output)

fixes = {
    "p255-s009": [
        ("available online:", "在线版："),
        ("/08/ posadismo-interior/", "/08/posadismo-interior/"),
    ],
    "p255-s011": [
        ("posadismo,’", "posadismo,”"),
        ("available online:", "在线版："),
        ("/08/ posadismo-interior/", "/08/posadismo-interior/"),
    ],
    "p256-s002": [
        ("trans. John Riddell,", "John Riddell译，"),
        ("available from Marxist Internet Archive:", "可在Marxist Internet Archive（马克思主义互联网档案馆）查阅："),
        ("/history/ international/", "/history/international/"),
    ],
    "p256-s004": [
        ("参见： Joshua", "参见：Joshua"),
        ("http:// joshuacitarella.com", "http://joshuacitarella.com"),
    ],
    "p256-s005": [
        ("available from Marx/Engels Internet Archive:", "可在马克思/恩格斯互联网档案馆查阅："),
        ("/manuscripts/ preface.htm", "/manuscripts/preface.htm"),
    ],
    "p256-s006": [
        ("Volume I? trans. Samuel Moore and Edward Aveling,", "Volume I,” Samuel Moore和Edward Aveling译，"),
        ("available from the Marx/Engels Internet Archive:", "可在马克思/恩格斯互联网档案馆查阅："),
        ("https://www. marxists.org/archive/marx/works/1867-c1/chio.htm", "https://www.marxists.org/archive/marx/works/1867-c1/ch01.htm"),
    ],
    "p256-s007": [
        ("Less in Common,’", "Less in Common,”"),
        ("http:// cityobservatory.org", "http://cityobservatory.org"),
        ("CityObservatory_Less_In_ Common.pdf", "CityObservatory_Less_In_Common.pdf"),
    ],
    "p256-s008": [
        ("参见： https://", "参见：https://"),
        ("wfmh_paper_depression_wmhd_2012.pdf and Jamie Ducharme", "wfmh_paper_depression_wmhd_2012.pdf；另见 Jamie Ducharme"),
        ("World War II” Time,", "World War II,” Time,"),
    ],
    "p256-s009": [
        ("Charco,’", "Charco,”"),
        ("accessed online:", "在线访问："),
        ("http:// posadiststoday.com", "http://posadiststoday.com"),
    ],
    "p256-s010": [
        ("available online:", "在线版："),
        ("https://libcom. org", "https://libcom.org"),
    ],
    "p256-s011": [
        ("KarlMarx,", "Karl Marx,"),
        ("available from Marx/Engels Internet Archive:", "可在马克思/恩格斯互联网档案馆查阅："),
        ("https://www.marxists. org/archive/marx/works/1847/poverty-philosophy/choz.htm", "https://www.marxists.org/archive/marx/works/1847/poverty-philosophy/ch02.htm"),
    ],
    "p256-s012": [
        ("20. 同上,", "20. 同上，"),
        ("povertyphilosophy/choze.htm", "poverty-philosophy/ch02e.htm"),
    ],
    "p256-s013": [
        ("trans. Richard Dixon,", "Richard Dixon译，"),
        ("available from Marx/Engels Internet Archive:", "可在马克思/恩格斯互联网档案馆查阅："),
        ("/archive/ marx/works/1845/holy-family/cho4.htm", "/archive/marx/works/1845/holy-family/ch04.htm"),
    ],
    "p256-s014": [
        ("/1844/ manuscripts/comm.htm", "/1844/manuscripts/comm.htm"),
    ],
    "p257-s003": [
        ("American Family Foundation website, archived online:", "American Family Foundation网站，网页存档："),
        ("20010208133657/ http://", "20010208133657/http://"),
    ],
    "p257-s004": [
        ("Case Study,’", "Case Study,”"),
        ("available online:", "在线版："),
    ],
    "p257-s006": [
        ("Bonaparte,’ trans. Progress Publishers,", "Bonaparte,” Progress Publishers译，"),
        ("available from the Marx/Engels Internet Archive:", "可在马克思/恩格斯互联网档案馆查阅："),
        ("/archive/ marx/works/1852/18th-brumaire/cho1.htm", "/archive/marx/works/1852/18th-brumaire/ch01.htm"),
    ],
    "p257-s007": [
        ("trans. Dennis Redmond,", "Dennis Redmond译，"),
        ("/benjamin/ 1940/", "/benjamin/1940/"),
    ],
    "p257-s009": [
        ("Cookies,’", "Cookies,”"),
        ("/2009/04/ 427707-html?c=on", "/2009/04/427707.html?c=on"),
    ],
}

decisions = []
for segment_id, replacements in fixes.items():
    row = by_id[segment_id]
    text = row.get("target_text", "")
    if not text:
        raise ValueError("Empty note target: " + segment_id)
    for old, new in replacements:
        count = text.count(old)
        if count != 1:
            raise ValueError(f"Expected one occurrence of {old!r} in {segment_id}; got {count}")
        text = text.replace(old, new, 1)
    decisions.append({
        "id": segment_id,
        "target_text": text,
        "status": "draft",
        "notes": ["对照PDF255–257页注释图修正OCR误识、行末断行空格与未译定位语；出版信息保持原样，引用网址按原图和可访问的权威档案链接核定。"],
    })

output.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in decisions), encoding="utf-8")
print(json.dumps({"note_segments": len(decisions), "output": str(output)}, ensure_ascii=False))
