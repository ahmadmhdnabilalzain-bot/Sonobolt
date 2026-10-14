"""Metadata/source-only packet construction; no target import or execution."""
import ast,hashlib,json,shutil,difflib,zipfile
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI');D=Path(__file__).resolve().parent
OUT=D.parent/'natural-production-kernels-first-connected-retained-refusal-successor'
assert not OUT.exists()
BASE=D.parent/'canonical128-projection/proposed/src/djai'
def dump(p,value):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False).encode()+b'\n')
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def funcs(p):return {n.name:n for n in ast.parse(p.read_text()).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
def same(x,y):return ast.dump(x,include_attributes=False)==ast.dump(y,include_attributes=False)
checks=[]
old=funcs(D/'original/component_deck.py.txt');new=funcs(D/'proposed/component_deck.py')
oldtry=next(n for n in old['prepare_clock_asset'].body if isinstance(n,ast.Try))
newtry=next(n for n in new['_execute_clock_asset'].body if isinstance(n,ast.Try))
assert same(oldtry,newtry);checks.append('Entire original timemap PCM try/cleanup AST exactly unchanged in extracted shared kernel.')
oldtry=next(n for n in old['pack_intro_components'].body if isinstance(n,ast.Try))
newtry=next(n for n in new['_pack_components'].body if isinstance(n,ast.Try))
assert same(oldtry.body[0],newtry.body[0]);checks.append('Original six-channel component interleaving ExitStack AST exactly unchanged; manifest labels are distinct per wrapper.')
old=funcs(D/'original/render_set.py.txt');new=funcs(D/'proposed/render_set.py')
oldtry=next(n for n in old['render_set'].body if isinstance(n,ast.Try));newtry=next(n for n in new['_render_verified'].body if isinstance(n,ast.Try))
assert all(same(a,b) for a,b in zip(oldtry.body[:-1],newtry.body[:-3])) and len(oldtry.body[:-1])==len(newtry.body[:-3])
assert same(oldtry.handlers[0],newtry.handlers[0]);checks.append('Full original numeric mix/filter/bass/true-peak/gain/owned cleanup AST sequence exactly unchanged; only status/limitations/result owner metadata differs.')
# Materialize current canonical plus exact reviewed projection, then own draft.
for p in sorted((ROOT/'src/djai').rglob('*.py')):
 target=OUT/'packet/src/djai'/p.relative_to(ROOT/'src/djai');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
for p in sorted(BASE.rglob('*.py')):
 target=OUT/'packet/src/djai'/p.relative_to(BASE);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
targets=[]
for source in sorted((D/'proposed').iterdir()):
 if source.suffix not in ('.py','.json'):continue
 name='__init__.py' if source.name=='prepared_set_init.py' else source.name
 target=OUT/'packet/src/djai'/name if source.name in ('mix_job.py','mix_controller.py','pulse_lattice.py') else OUT/'packet/src/djai/prepared_set'/name
 target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
for source in sorted((D/'tests').glob('*.py')):
 target=OUT/'packet/tests'/source.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
# Pulse test originally expects ../src/djai/pulse_lattice.py; body remains exact.
assert (OUT/'packet/tests/test_pulse_lattice.py').read_bytes()==(ROOT/'.runtime/pulse-lattice-agreement-preparation/proposed/tests/test_pulse_lattice.py').read_bytes()
for source in sorted((OUT/'packet/src/djai').rglob('*')):
 if not source.is_file():continue
 rel=source.relative_to(OUT/'packet');canonical=ROOT/rel
 if canonical.is_file() and canonical.read_bytes()==source.read_bytes():continue
 row={'target':rel.as_posix(),'after':ref(source),'before':ref(canonical) if canonical.is_file() else None}
 targets.append(row)
 if canonical.is_file():
  original=OUT/'originals'/rel;original.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(canonical,original)
  row['retained_original']=ref(original)
  diff=''.join(difflib.unified_diff(canonical.read_text().splitlines(True),source.read_text().splitlines(True),fromfile=rel.as_posix(),tofile='proposed/'+rel.as_posix()))
  dest=OUT/'diffs'/Path(str(rel)+'.patch');dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(diff,encoding='utf-8',newline='\n')
sources=sorted((OUT/'packet/src/djai').rglob('*.py'));assert len(sources)==137,len(sources)
current=[*sorted((ROOT/'src/djai').rglob('*.py')),*sorted((ROOT/'tests').rglob('*.py')),*sorted((ROOT/'scripts').rglob('*.py'))]
assert [sum(p.is_relative_to(ROOT/k) for p in current) for k in ('src/djai','tests','scripts')]==[116,126,53]
for p in [*sources,*sorted((OUT/'packet/tests').glob('*.py'))]:compile(ast.parse(p.read_text()),str(p),'exec')
test_names={p.name:[n.name for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')] for p in (OUT/'packet/tests').glob('test_*.py')}
dump(OUT/'KERNEL-LINEAGE.json',{'checks':checks,'only_validation':'stdlib AST and source byte checks; no target execution','before_refs':[ref(D/'original/component_deck.py.txt'),ref(D/'original/render_set.py.txt')],'after_refs':[ref(D/'proposed/component_deck.py'),ref(D/'proposed/render_set.py')]})
dump(OUT/'packet/pytest.ini',{}) if False else (OUT/'packet/pytest.ini').write_text('[pytest]\npythonpath = src\n',encoding='utf-8',newline='\n')
scope={'schema':'natural-production-kernels-first-connected-source-v1','canonical_mutations':False,
 'source_count':len(sources),'targets':targets,'test_functions':test_names,
 'selected_test_paths':['tests/test_natural_execution.py','tests/test_natural_default_refusal.py','tests/test_pulse_lattice.py'],
 'prospective_cases':17,'maximum_final_renders':3,'optional_model_calls':0,
 'scope':['Three genuine create_mix/packing/timemap/master software controls for5/6/7 with explicit fixture-owned fake catalogue/producer, not positive calibration or actual natural provider execution.','One genuine empty-catalogue default refusal through real baseline automatic analysis with optional discovery explicitly unavailable and no ordinary planner fallback.','One calibration applicability/bin negative control and twelve unchanged pulse veto controls.','Shared PCM kernels unchanged by AST; existing TEST admission wrappers remain separate.','Natural source-owned producer implemented but positive producer/worker adapter regression and real learned-rhythm bridge remain subsequent, unexecuted.','Quarter-note estimated4/4; stereo44100 original PCM identity only; no effects/wet tails, language/content unclassified.','Intact outgoing original vocal allowed during incoming instrumental copied introduction; incoming original begins only after outgoing original ends.','Current catalogue empty: no customer-positive calibration/readiness/activation.','Parent-controller natural positive wrapper is source implemented but these controls exercise genuine library create_mix, not actual public parent subprocess.'],
 'budget':{'timeout_seconds':600,'memory_mib':3072,'minimum_available_mib':256,'minimum_launch_mib':1536,'cpu_threads':2,'render_reserve_seconds':90},
 'missing_calibration':['Native frontend beat/meter/unit/phase recording-level applicability and output-score calibration; baseline current automatic analysis has no learned checkpoint.','Full accompaniment residual singing/speech leakage and instrument damage recording-level calibration.','Full used-source analyzed decoder coverage and actual word/phrase cut reliability for declared language/content.'],
 'future_cloud':'Fresh exclusive TMP source/runtime admission only; no prior TMP inode/owner reuse after boot reset.'}
dump(OUT/'SOURCE-PROPOSAL.json',scope)
owned=[p for p in sorted((OUT/'packet').rglob('*')) if p.is_file()]
dump(OUT/'packet/SOURCE-FREEZE.json',{'schema':'finite-natural-source-freeze-v1','owned_files':[ref(p) for p in owned], 'canonical_external_files':[ref(p) for p in current], 'production_members':[p.relative_to(ROOT).as_posix() for p in current if p.is_relative_to(ROOT/'src/djai')], 'permanent_test_members':[p.relative_to(ROOT).as_posix() for p in current if p.is_relative_to(ROOT/'tests')], 'script_members':[p.relative_to(ROOT).as_posix() for p in current if p.is_relative_to(ROOT/'scripts')]})
zpath=OUT/'SOURCE-PACKET.zip'
with zipfile.ZipFile(zpath,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for p in sorted((OUT/'packet').rglob('*')):
  if p.is_file():z.writestr(p.relative_to(OUT/'packet').as_posix(),p.read_bytes())
with zipfile.ZipFile(zpath) as z:assert z.testzip() is None
dump(OUT/'PACKET-ASSOCIATION.json',{'proposal':ref(OUT/'SOURCE-PROPOSAL.json'),'freeze':ref(OUT/'packet/SOURCE-FREEZE.json'),'archive':ref(zpath),'kernel_lineage':ref(OUT/'KERNEL-LINEAGE.json'),'archive_members':len(zipfile.ZipFile(zpath).namelist())})
print(json.dumps({'association':ref(OUT/'PACKET-ASSOCIATION.json'),'proposal':ref(OUT/'SOURCE-PROPOSAL.json'),'freeze':ref(OUT/'packet/SOURCE-FREEZE.json'),'zip':ref(zpath),'counts':[len(sources),len(targets),len(current)]}))
