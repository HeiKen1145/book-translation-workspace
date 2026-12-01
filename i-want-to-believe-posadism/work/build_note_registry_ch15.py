import hashlib, json, re, sys
from pathlib import Path
snapshot, output = Path(sys.argv[1]), Path(sys.argv[2])
rows = [json.loads(x) for x in snapshot.read_text(encoding="utf-8").splitlines() if x.strip()]
by = {r["id"]: r for r in rows}
source = snapshot.parent.parent / "source/I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf"
source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
expected_hash = "5f54ba8f29a7557a95b959ad5092a7c7d7d917fb6f5b11d16ce8fb14c8163f0c"
if source_hash != expected_hash: raise ValueError("Source hash mismatch")
sup = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
body = [r for r in rows if r.get("chapter")=="ch15" and 174 <= r.get("source_locator",{}).get("page",0) <= 178 and r.get("status")!="excluded"]
markers=[]
for r in body:
    for m in re.finditer("[⁰¹²³⁴⁵⁶⁷⁸⁹]+", r.get("target_text", "")):
        markers.append((int(m.group().translate(sup)),r,m))
if [n for n,_,_ in markers] != list(range(1,25)): raise ValueError(f"Marker mismatch: {[n for n,_,_ in markers]}")
note_ids=["p249-s023","p249-s024","p249-s025","p249-s026","p249-s027","p249-s028","p249-s029","p250-s001","p250-s001","p250-s002","p250-s003","p250-s004","p250-s005","p250-s006","p250-s007","p250-s008","p250-s009","p250-s010","p250-s011","p250-s012","p250-s013","p250-s014","p251-s001","p251-s001"]
marker_pages=[174,174,174,174,175,175,175,175,175,175,175,176,176,176,176,176,176,176,177,177,177,177,177,178]
records=[]
for (n,row,marker), note_id, marker_page in zip(markers,note_ids,marker_pages):
    note=by[note_id]
    entries=note.get("note_entries",[])
    entry=next((e for e in entries if e["number"]==n),None)
    if entry: note_text=entry["text"]
    else:
        m=re.search(rf"(?:^|\n\n){n}\. [^\n]*(?:\n(?!\d+\. ).*)*",note.get("target_text",""))
        note_text=m.group(0).strip() if m else note.get("target_text","")
    if not re.match(rf"^{n}\.",note_text): raise ValueError(f"Note mismatch {n}: {note_id}: {note_text[:80]}")
    note_pages=[251] if n in (23,24) else ([250] if note["source_locator"]["page"]==250 else [note["source_locator"]["page"]])
    records.append({"id":f"ch15-n{n:03}","chapter":"ch15","source_note_number":n,"source_sha256":source_hash,"segment_snapshot":snapshot.name,"segment_snapshot_sha256":hashlib.sha256(snapshot.read_bytes()).hexdigest(),"body_segment_id":row["id"],"body_source_locator":row["source_locator"],"body_marker_source_page":marker_page,"body_marker":marker.group(),"body_marker_offset":marker.start(),"body_context":row["target_text"][max(0,marker.start()-60):marker.end()+35],"note_segment_id":note_id,"note_source_locator":note["source_locator"],"note_source_pages":note_pages,"note_target_text":note_text,"evidence":{"body_image":f"work/pages-160dpi/page-{marker_page:03}.png","note_images":[f"work/pages-160dpi/page-{p:03}.png" for p in note_pages],"method":"page-image collation and exact sequence checks","date":"2026-11-13"},"status":"linked_source_collation_recorded_final_review_pending","unresolved_issue_ids":[],"final_note_number":None,"native_ooxml_validated":False,"url_availability_checked":False})
if output.exists(): raise FileExistsError(output)
output.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in records),encoding="utf-8")
print(json.dumps({"entries":len(records),"numbers": [r["source_note_number"] for r in records],"source_hash_verified":True},ensure_ascii=False))
