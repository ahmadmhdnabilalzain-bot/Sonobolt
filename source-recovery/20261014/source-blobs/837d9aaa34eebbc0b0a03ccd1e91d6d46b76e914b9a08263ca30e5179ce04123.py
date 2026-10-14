"""Compact read-only model estimates; does not choose or change cues."""
import json
from pathlib import Path

base=Path('/tmp/djai-three-song-demo-20261013')
for track in ('rebound','already-there','the-vagabond'):
    folder=base/'analysis'/track
    row={'track':track}
    for stage in ('separation','beat','structure','lyrics'):
        p=folder/stage/'result.json'
        if not p.is_file():continue
        v=json.loads(p.read_bytes())
        s={'status':v['status'],'elapsed_seconds':v.get('elapsed_seconds')}
        report=v.get('report',{})
        if stage=='beat':
            r=report.get('rhythm',{})
            s.update(model_bpm=r.get('bpm'),beats=len(r.get('beats_seconds',[])),downbeats=len(r.get('downbeats_seconds',[])))
        if stage=='structure':
            s['segments']=[{k:x.get(k) for k in ('start_seconds','end_seconds','candidate_label','raw_label','status')} for x in report.get('segments',[])]
        if stage=='lyrics':
            s['windows']=len(report.get('windows',[]))
            s['accepted_phrases']=sum(len(w.get('segments',[])) for w in report.get('windows',[]))
        row[stage]=s
    print(json.dumps(row))
