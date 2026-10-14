"""Metadata-only source peer of root's focused11 stream retainer."""
import ast
import hashlib
import json
from pathlib import Path
import re
R=Path('C:/Users/Opera/Projects/DJAI');H=R/'.runtime/prepared-mix-connected-union-independent'
P=R/'.runtime/retain_prepared_mix_render11_stream.py'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
b=P.read_bytes();target=ref(P)
assert target['bytes']==5060 and target['sha256']=='ef2ef8cf608307a246de2c172b17264f96f29a12e346fc464dae40fbb5e29d23'
t=ast.parse(b);compile(t,str(P),'exec')
assign=next(n for n in t.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='job_name')
pattern=re.compile(ast.literal_eval(assign.value.args[0]))
for i in range(4):
    for leaf in ('result.json','request.json','map-0.json','map-1.json','map-2.json','planning.json','ORDER-CONNECTED-RESULT.json','ORDER-CONNECTED-PCM-OBSERVATION.json','prepared/natural-result.json','prepared/unsupported.json','prepared/planning.json'):
        assert pattern.fullmatch('jobs/'+str(i)+'/'+leaf)
for invalid in ('jobs/4/result.json','jobs/0/map-3.json','jobs/0/../../outside.json','jobs/0/render.wav','producer/learned-0.json','decoder/0/normalized-pcm.json'):
    assert not pattern.fullmatch(invalid)
receipt={'schema':'prepared-mix-render-eleven-retainer-independent-source-review-v1','reviewer':'decoder_review','status':'CLEAR_SOURCE_ONLY','actual_retention_execution':False,
    'references':[target,ref(R/'.runtime/retain_prepared_mix_connected110_stream.py')],
    'checks':{'AST_and_in_memory_compile':'PASS','fixed_metadata_allowlist_positive_negative_controls':'PASS',
        'maximum_members':96,'maximum_leaf_bytes':4194304,'maximum_expanded_bytes':33554432,'maximum_raw_stream_bytes':50331648},
    'source_assessment':['Direct diff against reviewed5400 retainer is restricted to focused11 frame/schema/attempt path, candidate rows159, four core slots and removed producer/decoder paths.',
        'Sole complete begin/end frame, validated base64/ZIP SHA/byte count, CRC, unique exact metadata membership, original record bytes/hash/path joins and exclusive publication remain unchanged.',
        'Guard status, original SSH/terminal/collection return codes and source postflight preserved; no outcome reclassification. Two fixed order observation leaf patterns retained; media/model paths refused.'],
    'unverified':['No actual11 stream retained by reviewer; source/case/guard/PCM evidence requires separate original actual qualification.',
        'No numerical pass, CI, natural calibration, readiness or merge clearance.']}
assert P.read_bytes()==b
out=H/'RENDER-ELEVEN-RETAINER-SOURCE-REVIEW.json'
with out.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
