"""Build chapter 12/13 note registry from manually page-collated positions."""
import argparse, hashlib, json, re
from pathlib import Path

SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
SOURCE_HASH = "5f54ba8f29a7557a95b959ad5092a7c7d7d917fb6f5b11d16ce8fb14c8163f0c"
NOTE_IDS = {
    "ch12": ([f"p243-s{n:03}" for n in range(8,22)] +
             [f"p244-s{n:03}" for n in range(2,17)] +
             [f"p245-s{n:03}" for n in range(2,9)]),
    "ch13": ([f"p245-s{n:03}" for n in range(10,19)] +
             [f"p246-s{n:03}" for n in range(2,26)]),
}
MARKER_SOURCE_PAGES = {
    "ch12": [(1,1,142),(2,3,143),(4,6,144),(7,11,145),(12,16,146),
             (17,24,147),(25,31,148),(32,36,149)],
    "ch13": [(1,3,150),(4,6,151),(7,11,152),(12,14,153),(15,18,154),
             (19,23,155),(24,28,156),(29,31,157),(32,33,158)],
}
ISSUES = {
    ("ch12",2):["IWB12-SOURCE-16TH"],
    ("ch12",8):["IWB12-N008-IBID"],
    ("ch12",29):["IWB12-SOURCE-COUP-DATE"],
    ("ch12",31):["IWB12-N031-MISSING-YEAR"],
    ("ch13",33):["IWB13-N033-DATE"],
}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("snapshot",type=Path)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    root=args.snapshot.parent.parent
    rows=[json.loads(line) for line in args.snapshot.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_id={r["id"]:r for r in rows}
    if len(by_id)!=len(rows):
        raise ValueError("Duplicate segment IDs")
    source=root/"source/I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf"
    if hashlib.sha256(source.read_bytes()).hexdigest()!=SOURCE_HASH:
        raise ValueError("Authority source changed")
    records=[]
    for chapter,note_ids in NOTE_IDS.items():
        markers=[]
        for row in rows:
            if row.get("chapter")!=chapter or row.get("status")=="excluded":
                continue
            if row.get("content_blocks"):
                block_text="\n\n".join(b.get("text","") for b in row["content_blocks"] if "text" in b)
                if block_text!=row.get("target_text",""):
                    raise ValueError("Content-block/target mismatch: "+row["id"])
            for m in re.finditer("[⁰¹²³⁴⁵⁶⁷⁸⁹]+",row.get("target_text","")):
                markers.append((int(m.group().translate(SUPERSCRIPTS)),row,m))
        if [n for n,_,_ in markers]!=list(range(1,len(note_ids)+1)):
            raise ValueError("Missing/duplicate/out-of-order markers: "+chapter)
        for (number,row,marker),note_id in zip(markers,note_ids):
            note=by_id[note_id]
            entry=re.match(r"\s*(\d+)\.",note.get("target_text",""))
            if not entry or int(entry.group(1))!=number:
                raise ValueError("Note number mismatch: "+note_id)
            marker_page=next(page for start,end,page in MARKER_SOURCE_PAGES[chapter] if start<=number<=end)
            note_pages=[note["source_locator"]["page"]]
            if chapter=="ch12" and number==29:
                note_pages=[244,245]
            records.append({
                "id":f"{chapter}-n{number:03}","chapter":chapter,"source_note_number":number,
                "source_sha256":SOURCE_HASH,"segment_snapshot":args.snapshot.name,
                "body_segment_id":row["id"],"body_source_locator":row["source_locator"],
                "body_marker_source_page":marker_page,"body_marker":marker.group(),
                "body_marker_offset":marker.start(),
                "body_context":row["target_text"][max(0,marker.start()-80):marker.end()+40],
                "note_segment_id":note_id,"note_source_locator":note["source_locator"],
                "note_source_pages":note_pages,"note_target_text":note["target_text"],
                "evidence":{"body_image":f"work/pages-160dpi/page-{marker_page:03}.png",
                            "note_images":[f"work/pages-160dpi/page-{p:03}.png" for p in note_pages],
                            "method":"manual page-image collation plus exact marker/entry sequence checks",
                            "date":"2026-11-13"},
                "status":"linked_source_collation_recorded_final_review_pending",
                "unresolved_issue_ids":ISSUES.get((chapter,number),[]),
                "final_note_number":None,"native_ooxml_validated":False,
                "url_availability_checked":False})
    args.output.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in records),encoding="utf-8")
    print(json.dumps({"entries":len(records),"counts":{c:len(v) for c,v in NOTE_IDS.items()},
                      "source_hash_verified":True,"registry":str(args.output)},ensure_ascii=False))

if __name__=="__main__":
    main()
