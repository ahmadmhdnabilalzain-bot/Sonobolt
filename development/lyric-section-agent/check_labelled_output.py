"""Metadata contract reproduction; no audio or application imports."""
import json,sys
from pathlib import Path
q=json.loads(Path(sys.argv[1]).read_bytes())
sections=q.get('sections')
if not isinstance(sections,list) or not sections:
    print(json.dumps({'result':'failed','reason':'labelled_sections_missing','raw_anchor_count':len(q.get('anchors',[]))}));raise SystemExit(1)
labels={s.get('label') for s in sections}
if not {'verse','chorus'}<=labels:
    print(json.dumps({'result':'failed','reason':'verse_and_chorus_labels_missing','labels':sorted(x for x in labels if x)}));raise SystemExit(1)
verse=[s for s in sections if s.get('label')=='verse' and s.get('occurrence')==1]
choruses=sorted([s for s in sections if s.get('label')=='chorus'],key=lambda s:s.get('occurrence',0))
required=verse+choruses
if len(verse)!=1 or [s.get('occurrence')for s in choruses]!=[1,2,3] or any(not s.get('selected_candidate')for s in required):
    print(json.dumps({'result':'failed','reason':'actual_verse_or_three_chorus_starts_unresolved'}));raise SystemExit(1)
starts=[s['selected_candidate']['start_word_interval_frames'][0]for s in required]
if any(type(x)is not int for x in starts)or any(y<=x for x,y in zip(starts,starts[1:])):
    print(json.dumps({'result':'failed','reason':'actual_section_start_order_invalid'}));raise SystemExit(1)
print(json.dumps({'result':'passed','section_count':len(sections),'labels':sorted(x for x in labels if x),'selected_verse_and_chorus_start_frames':starts}))
