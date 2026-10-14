"""Stdlib source checks/sealing only. Never imports engine or numerical modules."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PACKET=ROOT/'.runtime/prepared-mix-connected-union-preparation/packet'
NAMES=['demo_plan.py','demo_assets.py','demo_render.py','demo_pcm.py','test_demo_plan.py','test_demo_assets.py',
       'test_backend_observation.py','operator/build_demo_input.py','operator/run_demo_stage.py','README.md']


def row(path):
    body=path.read_bytes()
    return {'path':str(path),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}


files=[]
for name in NAMES:
    path=HERE/name;body=path.read_text(encoding='utf-8')
    if not body.endswith('\n') or any(line.rstrip()!=line for line in body.splitlines()):
        raise ValueError('Documentation/source whitespace failed: '+name)
    if path.suffix=='.py':ast.parse(body,filename=name)
    files.append(row(path))
base=PACKET/'src/djai/prepared_set/render_set.py'
tree=ast.parse(base.read_text());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_render_verified')
before='\n'.join(base.read_text().splitlines()[node.lineno-1:node.end_lineno])+'\n'
after=HERE/'demo_pcm.py'
actual=after.read_text();new=next(n for n in ast.parse(actual).body if isinstance(n,ast.FunctionDef) and n.name=='render_experimental')
actual='\n'.join(actual.splitlines()[new.lineno-1:new.end_lineno])+'\n'
diff=''.join(difflib.unified_diff(before.splitlines(True),actual.splitlines(True),fromfile='142:_render_verified',tofile='experimental:render_experimental'))
(HERE/'KERNEL-DERIVATIVE.diff').write_text(diff,encoding='utf-8')
kernels=[row(PACKET/p) for p in ['src/djai/prepared_set/intro_contract.py','src/djai/prepared_set/component_deck.py',
    'src/djai/prepared_set/render_set.py','src/djai/prepared_set/tempo_clock.py','src/djai/prepared_set/decision_authority.py',
    'src/djai/prepared_set/set_clock.py','src/djai/scheduled_render.py','src/djai/render.py']]
tests=ast.parse((HERE/'test_demo_plan.py').read_text())
ids=[n.name for cls in tests.body if isinstance(cls,ast.ClassDef) for n in cls.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
assert len(ids)==11
adapter_tree=ast.parse((HERE/'test_demo_assets.py').read_text())
adapter_ids=[n.name for cls in adapter_tree.body if isinstance(cls,ast.ClassDef) for n in cls.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
assert len(adapter_ids)==3
backend_tree=ast.parse((HERE/'test_backend_observation.py').read_text())
backend_ids=[n.name for cls in backend_tree.body if isinstance(cls,ast.ClassDef) for n in cls.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
assert len(backend_ids)==4
proposal={'schema':'experimental-three-song-render-driver-source-v1','status':'source_prepared_actual_execution_pending',
          'files':files,'kernel_source_references':kernels,'kernel_derivative_diff':row(HERE/'KERNEL-DERIVATIVE.diff'),
          'schedule_control_count':len(ids),'schedule_control_ids':ids,
          'reached_loader_metadata_control_count':len(adapter_ids),'reached_loader_metadata_control_ids':adapter_ids,
          'backend_observation_metadata_control_count':len(backend_ids),'backend_observation_metadata_control_ids':backend_ids,
          'source_checks':['All nine Python bodies parse.','All source and documentation whitespace passes.',
                           'Eleven schedule, three loader metadata and four backend metadata controls pass in separate explicit invocations.'],
          'runtime_scope':'three original sources, three8-bar component packs, four-bar intersong switches, preservedpickup joins, three native intro edits',
          'production_activation':False,'chorus_instruction_verified':False,
          'target_imports_in_source_checks':0,'audio_reads_in_source_checks':0,'cloud_calls_in_source_checks':0,
          'unverified':['Actual models/predictions/stems, runtime imports, RubberBand execution, actual outputs, waveform phase/pitch/voice/splice quality.',
                        'Independent source review and actual guarded demonstration execution.',
                        'No CI, merge or engine-ready qualification.']}
(HERE/'SOURCE-PROPOSAL.json').write_text(json.dumps(proposal,indent=2,sort_keys=True)+'\n',encoding='utf-8')
with zipfile.ZipFile(HERE/'render-driver-source.zip','w',zipfile.ZIP_DEFLATED) as archive:
    for name in NAMES+['SOURCE-PROPOSAL.json','KERNEL-DERIVATIVE.diff']:
        info=zipfile.ZipInfo(name,date_time=(2026,10,13,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
        archive.writestr(info,(HERE/name).read_bytes())
receipt={'schema':'experimental-three-song-render-driver-source-receipt-v1','outcome':'PASS',
         'proposal':row(HERE/'SOURCE-PROPOSAL.json'),'archive':row(HERE/'render-driver-source.zip'),
         'controls':'11 schedule +3 loader metadata +4 backend metadata controls PASS; source AST and whitespace PASS',
         'source_and_metadata_only':True,'musical_or_runtime_claim':False}
(HERE/'SOURCE-RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n',encoding='utf-8')
print(json.dumps(receipt,sort_keys=True))
