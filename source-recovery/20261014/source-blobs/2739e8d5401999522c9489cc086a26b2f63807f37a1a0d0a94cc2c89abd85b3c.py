"""Source-only peer of root's bounded original-stream retainer."""
import ast
import hashlib
import json
from pathlib import Path
import re

R=Path('C:/Users/Opera/Projects/DJAI')
H=R/'.runtime/prepared-mix-connected-union-independent'
P=R/'.runtime/retain_prepared_mix_connected110_stream.py'
B=R/'.runtime/retain_pulse_natural_seventeen_stream.py'
def ref(p):
    body=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
target=ref(P)
assert target['bytes']==5400 and target['sha256']=='4382d3b1c8124928dc2a1c85c240827fe2fb7c95c2ad70c9a1314ef3e7948e97'
body=P.read_bytes();tree=ast.parse(body);compile(tree,str(P),'exec')
patterns={}
for node in tree.body:
    if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('job_name','producer_name','decoder_name'):
        patterns[node.targets[0].id]=re.compile(ast.literal_eval(node.value.args[0]))
assert len(patterns)==3
jobs=['result.json','request.json','map-0.json','map-1.json','map-2.json','planning.json','ORDER-CONNECTED-RESULT.json','ORDER-CONNECTED-PCM-OBSERVATION.json','prepared/natural-result.json','prepared/unsupported.json','prepared/planning.json']
for i in range(5):
    for leaf in jobs:assert patterns['job_name'].fullmatch('jobs/'+str(i)+'/'+leaf)
producer=['NOT-A-MODEL.json','NOT-A-RUNTIME.json','learned-0.json','learned-1.json',
    'producer/native-identity-0.json','producer/native-identity-1.json',
    'producer/residual-worker-0/voice-activity.json','producer/residual-worker-0/job-status.json',
    'producer/residual-worker-1/voice-activity.json','producer/residual-worker-1/job-status.json']
for leaf in producer:assert patterns['producer_name'].fullmatch('producer/'+leaf)
for i in range(6):assert patterns['decoder_name'].fullmatch('decoder/'+str(i)+'/normalized-pcm.json')
for bad in ('jobs/5/result.json','jobs/0/map-3.json','jobs/0/../../outside.json','producer/producer/residual-worker-2/job-status.json','decoder/6/normalized-pcm.json','decoder/0/render-source.wav','jobs/0/recording.mp3','/jobs/0/result.json'):
    assert not any(p.fullmatch(bad) for p in patterns.values()),bad
receipt={'schema':'prepared-mix-connected110-retainer-independent-source-review-v1','reviewer':'decoder_review','status':'CLEAR_SOURCE_ONLY',
    'references':[target,ref(B)],'actual_retention_execution':False,
    'checks':{'Python_AST_and_in_memory_compile':'PASS','fixed_regex_positive_and_negative_metadata_controls':'PASS',
        'original_transport_returncode_guard_status_terminal_returncode_unchanged':'PASS',
        'maximum_members':96,'maximum_leaf_bytes':4194304,'maximum_expanded_bytes':33554432,'maximum_raw_stream_bytes':50331648},
    'source_assessment':['Direct diff against original5009 retainer is limited to attempt/frame/schema/source counts and explicitly bounded union metadata memberships.',
        'Strict sole first/last begin/end framing, base64 validation, declared ZIP byte count and SHA, unique bounded exact metadata paths, CRC, regular-file mode and expanded bytes precede exclusive local retention.',
        'Every original record is paired with original declared bytes/hash; distinct original paths retained. Guard status and returncode, terminal returncode and source-postflight are preserved rather than reclassified.',
        'No media/model paths allowed. Exclusive original ZIP, individual metadata files and root retention receipt; body reread equals original captured stream.',
        'Schema limits admit five finite core jobs with two fixed order observations, ten producer leaves and six direct decoder result JSONs.'],
    'unverified':['Retainer was not executed on an actual110 stream. Actual outcome and source/case/guard qualification require a separate independent review.',
        'No runtime pass, natural quality, CI, readiness or merge clearance.']}
assert P.read_bytes()==body
out=H/'RETAINER-SOURCE-REVIEW.json'
with out.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
