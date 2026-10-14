"""Source-only review of frame/schema-only four-case retainer successor."""
import ast
import hashlib
import json
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI');H=R/'.runtime/prepared-mix-connected-union-independent'
P=R/'.runtime/retain_prepared_mix_render4_stream.py';B=R/'.runtime/retain_prepared_mix_render11_stream.py'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
b=P.read_bytes();target=ref(P)
assert target['bytes']==5051 and target['sha256']=='3f3bdf68a3e4cfb228dd497551846a6624a3375d9b8778b280e94960d86e36f9'
t=ast.parse(b);compile(t,str(P),'exec')
restored=b.decode().replace('render4','render11').replace('RENDER_FOUR','RENDER_ELEVEN').replace('render-four','render-eleven').replace('1236fdd6279745889e5d7a56ab7e64f7','71a6651bf5e341088e1a68462e28a8d3')
assert restored.encode()==B.read_bytes()
receipt={'schema':'prepared-mix-render-four-retainer-independent-source-review-v1','reviewer':'decoder_review','status':'CLEAR_SOURCE_ONLY','actual_retention_execution':False,
    'references':[target,ref(B)],'checks':{'AST_and_in_memory_compile':'PASS','declared_frame_schema_attempt_reversal_byte_exact_predecessor':'PASS'},
    'source_assessment':['Onlyfourcase frame/schema/capture-attempt strings changed. Original metadata memberships, capacities, original owner/reference joins, ZIP framing/body proofs and outcome-preserving comparisons remain byte identical after string reversal.',
        'Rootretainer permits only four finite core job slots and two fixed order observations,96members/4MiBleaf/32MiBexpanded/raw48MiB. No media/model path or additional collector branch.'],
    'unverified':['Actual four-case stream retention and independent runtime/source/PCM qualification remain pending.',
        'No numerical pass, CI, natural calibration, readiness or merge clearance.']}
assert P.read_bytes()==b
out=H/'RENDER-FOUR-RETAINER-SOURCE-REVIEW.json'
with out.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
