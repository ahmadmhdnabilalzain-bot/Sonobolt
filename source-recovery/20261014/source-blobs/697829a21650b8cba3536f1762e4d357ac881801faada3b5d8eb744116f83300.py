"""Bind missing probe metadata digest after verifying every observed input."""
from pathlib import Path
import json,sys
ROOT=Path('/tmp/djai-aaliyah-intro-20261014');sys.path.insert(0,str(ROOT/'src'))
from djai.cache import atomic_json,file_hash
from djai.intro_preparation import grid_from_report
old=ROOT/'ALLINONE-RHYTHM.json'
r=json.loads(old.read_text())
assert r['source_sha256']==file_hash(ROOT/'source.mp3')=='53c648f797a75004e3ed932a22690ede1c4f02c2245fba5ae866ec6bd10b6e47'
assert 'sha256' not in r['source']
for p,h in r['dependencies_sha256'].items():assert file_hash(Path(p))==h
old_identity=file_hash(old)
r['source']['sha256']=r['source_sha256']
r['source_metadata_digest_binding']={'prior_report_sha256':old_identity,'binding':'Verified original file SHA256 and all measured dependencies; rhythm predictions unchanged.'}
atomic_json(ROOT/'ALLINONE-RHYTHM-BOUND.json',r)
g=grid_from_report(r,44100)
assert g['status']=='estimated' and g['source_sha256']==r['source_sha256']
atomic_json(ROOT/'ALLINONE-GRID-BOUND.json',g)
print(json.dumps({'status':'passed_source_binding','prediction_bytes_unchanged':True,'grid_status':g['status'],'beats_per_bar':g['beats_per_bar']}))
