"""Independent source-only peer of the explicit renderer-module binding."""
import ast
import hashlib
import json
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI');H=R/'.runtime/prepared-mix-connected-union-independent'
P=R/'.runtime/natural-render-module-binding-successor/SOURCE-PROPOSAL.json'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(row):assert ref(R/row['path'])==row,row
p=json.loads(P.read_bytes());assert ref(P)['sha256']=='fd309c777efc109cf445ccbe81b4af9cad849b20257b947919d855d20f853638'
refs=[ref(P),p['before'],p['after'],p['retained_original'],*p['unchanged_controls']]
for row in refs:check(row)
before=(R/p['before']['path']).read_bytes();after=(R/p['after']['path']).read_bytes()
old='from . import component_deck as D, render_set as R\n'
new="from . import component_deck as D\nfrom importlib import import_module\nR = import_module(__package__ + '.render_set')\n"
assert after.decode().count(new)==1 and after.decode().replace(new,old).encode()==before
bt=ast.parse(before);at=ast.parse(after)
def bodies(t):return {n.name:ast.dump(n) for n in t.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
assert bodies(bt)==bodies(at);compile(at,p['after']['path'],'exec')
init=R/'.runtime/prepared-mix-render-recovery-preparation/corrected-source-successor/packet/src/djai/prepared_set/__init__.py'
tree=ast.parse(init.read_bytes())
assert any(isinstance(n,ast.ImportFrom) and n.module=='render_set' and n.level==1 and any(a.name=='render_set' for a in n.names) for n in tree.body)
receipt={'schema':'natural-renderer-module-binding-independent-source-review-v1','reviewer':'decoder_review','status':'CLEAR_SOURCE_ONLY','actual_target_execution':False,
    'references':refs+[ref(init)],'checks':{'single_import_block_reversal_exact_original':'PASS','every_original_function_and_class_AST':'UNCHANGED',
        'Python_AST_and_in_memory_compile':'PASS','public_package_function_export_retained':'PASS','three_control_file_bodies_exact':'PASS'},
    'source_assessment':['Exact named renderer submodule is obtained from standard-library import_module(__package__ + .render_set), independently of the same-named public package function attribute.',
        'Shared renderer verification, timemap, final PCM, original source/ownership/deadline, natural decision and completion implementations remain unchanged. No validation bypass or fallback introduced.',
        'Four unchanged connected rendered cases are the required regression. No extra import-only control or repeat of seven passed bookkeeping cases is necessary for this narrow binding change.'],
    'unverified':['Actual target module import, four final renders and waveform assertions remain unexecuted for this successor.',
        'Next source/operator union and fresh runtime admission require separate review.',
        'No natural calibration, whole regression, Windows customer flow, CI, readiness or merge clearance.']}
for row in refs:check(row)
out=H/'RENDERER-BINDING-SOURCE-REVIEW.json'
with out.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
