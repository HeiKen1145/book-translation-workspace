from __future__ import annotations
import argparse,json,re,hashlib
from pathlib import Path
CHAPTER_ORDER=['introduction']+[f'ch{i:02d}' for i in range(1,19)]+['timeline','index']
MARKER_RE=re.compile(r'[⁰¹²³⁴⁵⁶⁷⁸⁹]+|\[\^[^\]]+\]')
def load_jsonl(p): return [json.loads(x) for x in Path(p).read_text(encoding='utf-8').splitlines() if x.strip()]
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--segments',required=True); ap.add_argument('--registry-dir',required=True); ap.add_argument('--output-segments',required=True); ap.add_argument('--output-notes',required=True); ap.add_argument('--report',required=True); a=ap.parse_args()
 rows=load_jsonl(Path(a.segments)); root=Path(a.registry_dir)
 regs={}
 for p in sorted(root.glob('note-registry-*.jsonl')):
  for r in load_jsonl(p):
   ch=r.get('chapter'); n=r.get('source_note_number')
   if ch in CHAPTER_ORDER and isinstance(n,int): regs[(ch,n)]=r
 body_order=[]
 for ch in CHAPTER_ORDER:
  body_order.extend((ch,n) for ch,n in sorted((key for key in regs if key[0]==ch),key=lambda k:k[1]))
 global_id={key:i+1 for i,key in enumerate(body_order)}
 by_ch={ch:{'keys':[key for key in body_order if key[0]==ch],'idx':0} for ch in CHAPTER_ORDER}
 transformed=[]; replaced=[]; missing=[]; warnings=[]
 for row in rows:
  row=dict(row); ch=row.get('chapter'); text=str(row.get('target_text') or '')
  if ch in by_ch:
   info=by_ch[ch]
   used=info.setdefault('used',set())
   for m in list(MARKER_RE.finditer(text)):
    raw=m.group(); nums=re.findall(r'\d+',raw.translate(str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹','0123456789')))
    n=int(nums[-1]) if nums else None
    key=(ch,n) if n is not None else None
    if key not in global_id or key in used:
     text=text.replace(raw,'',1)
     warnings.append({'segment_id':row.get('id'),'marker':raw,'reason':'duplicate-or-unmapped marker'})
     continue
    used.add(key); gid=global_id[key]
    text=text.replace(raw,f'[[FN{gid:04d}]]',1)
    replaced.append({'segment_id':row.get('id'),'global_id':gid,'marker':raw})
   row['target_text']=text
  transformed.append(row)
 for ch,info in by_ch.items():
  if len(info.get('used',set()))!=len(info['keys']): missing.append({'chapter':ch,'remaining':len(info['keys'])-len(info.get('used',set())),'reason':'missing markers'})
 if missing: raise SystemExit(json.dumps({'missing':missing[:30],'missing_count':len(missing),'duplicate_warnings':len(warnings)},ensure_ascii=False))
 notes=[]
 for ch,n in body_order:
  r=regs[(ch,n)]; txt=str(r.get('note_target_text') or '').strip()
  if not txt:
   sid=r.get('note_segment_id'); src=next((x for x in rows if x.get('id')==sid),None); txt=str(src.get('target_text') if src else '').strip()
  txt=re.sub(r'^\d+[\.．、\s]*','',txt).strip()
  notes.append({'id':global_id[(ch,n)],'chapter':ch,'source_note_number':n,'note_segment_id':r.get('note_segment_id'),'text':txt,'body_segment_id':r.get('body_segment_id'),'body_marker':r.get('body_marker')})
 out=Path(a.output_segments); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in transformed),encoding='utf-8')
 on=Path(a.output_notes); on.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in notes),encoding='utf-8')
 rep={'source_segments':str(a.segments),'source_sha256':hashlib.sha256(Path(a.segments).read_bytes()).hexdigest(),'output_segments':str(out),'output_notes':str(on),'registry_entries':len(regs),'body_marker_replacements':len(replaced),'missing':len(missing),'duplicate_marker_warnings':len(warnings),'notes':len(notes)}
 Path(a.report).write_text(json.dumps(rep,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps(rep,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
