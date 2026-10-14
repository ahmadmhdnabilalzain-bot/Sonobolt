"""Unsealed full-source operator/manifest templates; no imports or dispatch."""
import ast
import copy
import hashlib
import json
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI');BASE=Path(__file__).parent
OLD=ROOT/'.runtime/canonical128-fixture-full-regression-preparation'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(r):
    p=ROOT/r['path'];assert ref(p)==r;return p.read_bytes()
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        assert p.read_bytes()==b
        return
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
assembly=json.loads((BASE/'DRAFT-ASSEMBLY.json').read_bytes())
overlay=json.loads((BASE/'SEMANTIC-OVERLAY-DRAFT.json').read_bytes())
old=json.loads((OLD/'packet/INTAKE-MANIFEST.json').read_bytes())
files={r['target']:r['body'] for r in assembly['draft_files']}
for row in overlay['overlays']:files[row['target']]=row['source']
assert len(files)==365
for row in files.values():read(row)
sources=sorted(n for n in files if n.startswith('src/djai/') and n.endswith('.py'))
tests=sorted(n for n in files if n.startswith('tests/') and n.endswith('.py'))
scripts=sorted(n for n in files if n.startswith('scripts/') and n.endswith('.py'))
assert (len(sources),len(tests),len(scripts))==(142,140,53)
flat=[n for n in sources if len(Path(n).parts)==3];assert len(flat)==119
source_rows=[{'path':n,'bytes':r['bytes'],'sha256':r['sha256'],'source_kind':'sealed_packet'} for n,r in sorted(files.items())]
mirror_rows=sorted(source_rows+assembly['external_original_rows'],key=lambda r:r['path'])
assert len(mirror_rows)==366 and len({r['path'] for r in mirror_rows})==366
expected=overlay['case_set'];assert len(expected)==1718
plan=copy.deepcopy(old)
plan.update(schema='prospective-canonical142-full-regression-intake-v1',status='UNSEALED_NOT_DISPATCHABLE',
 mirror_root='/tmp/UNSEALED-DJAI-FULL142-NOT-A-DISPATCH',packet_rows=source_rows,mirror_rows=mirror_rows,
 mirror_membership={'src/djai':sources,'tests':tests,'scripts':scripts},expected_case_set=expected,
 expected_count=1718,source_binding_rows=files,source_flat_count=119,source_recursive_count=142,
 permanent_test_count=140,script_count=53,
 scope='Whole142 production/140 permanent tests/53 scripts; original canonical324 owner rows and existing BasicPitch model reference preserved. Same600/3072/twoCPU grants. Flat guard119 and outerrecursive142 proof scopes stay separate. Refusal is customer-negative; no natural calibration/readiness/CI success.',
 expected_outcome='Observe all1718 permanent cases, including original1634-suite comparison and current genuine refusal. No hidden omission or skip additions.')
plan['new_case']={**old['new_case'],'classname':'tests.test_canonical_prepared_refusal'}
new_classes={x['classname'] for x in json.loads((BASE/'DRAFT-CASES.json').read_bytes())['new_case_ids']}
new_classes.add('tests.test_natural_compiled_transport')
plan['original_case_members']=[r for r in expected if r['classname'] not in new_classes and r!=plan['new_case']]
assert len(plan['original_case_members'])==1634
mirror=plan['mirror_root'];oldmirror=old['mirror_root']
for key in ('child_command','guard_command'):
    plan[key]=[arg.replace(oldmirror,mirror) for arg in old[key] if arg!='regression/test_canonical_prepared_refusal.py']
plan['environment']={k:v.replace(oldmirror,mirror) for k,v in old['environment'].items()}
plan['boot_id_required']='1c890479-4686-4cb8-974c-130a193a7898'
plan['mode']='PENDING_FOCUSED11_MEASURED_RUNTIME'
plan['possible_shards']={
 'all':{'selector':['tests'],'case_count':1718},
 'without_render_files':{'selector':['tests','--ignore=tests/test_natural_execution.py','--ignore=tests/test_natural_order_connected.py'],'case_count':1713},
 'render_files':{'selector':['tests/test_natural_execution.py','tests/test_natural_order_connected.py'],'case_count':5}}
render_classes={'tests.test_natural_execution','tests.test_natural_order_connected'}
assert sum(r['classname'] in render_classes for r in expected)==5
plan['possible_shards']['without_render_files']['case_set']=[r for r in expected if r['classname'] not in render_classes]
plan['possible_shards']['render_files']['case_set']=[r for r in expected if r['classname'] in render_classes]
assert len(plan['possible_shards']['without_render_files']['case_set'])==1713
write(BASE/'templates/INTAKE-MANIFEST.UNSEALED.json',enc(plan))
operator=(OLD/'dispatch_once.py').read_text();original=operator
def replace(a,b,count=1):
    global operator
    assert operator.count(a)==count,(a,operator.count(a));operator=operator.replace(a,b)
operator=operator.replace('prospective-canonical128','prospective-canonical142').replace('CANONICAL128_FULL','CANONICAL142_FULL')
replace('One inactive prospective128 full suite plus genuine public refusal; stream originals.','UNSEALED full142 operator template. Refuses invocation until finalized source peer.')
replace('    args=parser.parse_args()','    args=parser.parse_args()\n    raise SystemExit("Unsealed operator template; no cloud or numerical dispatch authorized by this file.")')
replace("MIRROR=Path('/tmp/djai-canonical128-fixture-regression-ed7257a855794c47833902fc69339908')","MIRROR=Path('/tmp/UNSEALED-DJAI-FULL142-NOT-A-DISPATCH')")
replace("OPERATOR=Path('/tmp/dispatch_canonical128_fixture_regression_ed7257a855794c47833902fc69339908.py')","OPERATOR=Path('/tmp/UNSEALED-DJAI-FULL142-OPERATOR.py')")
replace("ARCHIVE=Path('/tmp/canonical128-fixture-regression-source-ed7257a855794c47833902fc69339908.zip')","ARCHIVE=Path('/tmp/UNSEALED-DJAI-FULL142-SOURCE.zip')")
for name in ('ARCHIVE_BYTES','MANIFEST_BYTES'):
    line=next(n for n in operator.splitlines() if n.startswith(name+'='));replace(line,name+'=0')
for name in ('ARCHIVE_SHA','MANIFEST_SHA'):
    line=next(n for n in operator.splitlines() if n.startswith(name+'='));replace(line,name+'='+repr('0'*64))
line=next(n for n in operator.splitlines() if n.startswith('ZIP_NAMES='));replace(line,'ZIP_NAMES='+repr(sorted(files)+['INTAKE-MANIFEST.json']))
replace('len(ZIP_NAMES)==22 and len(set(ZIP_NAMES))==22','len(ZIP_NAMES)==366 and len(set(ZIP_NAMES))==366')
replace("len(plan['mirror_rows'])==337 and len(plan['packet_rows'])==21","len(plan['mirror_rows'])==366 and len(plan['packet_rows'])==365")
replace("        held[ROOT/rel]=hold(ROOT/rel,row['bytes'],row['sha256'])","        held[ROOT/rel]=hold(ROOT/rel,row['bytes'],row['sha256'])\n    assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==plan['boot_id_required']")
replace("'tests','regression/test_canonical_prepared_refusal.py']","*plan['selected_tests']]")
replace("        assert members(MIRROR,'regression')==['regression/test_canonical_prepared_refusal.py']","        assert not os.path.lexists(MIRROR/'regression')\n        assert len(members(MIRROR,'src/djai'))==142 and len(members(MIRROR,'tests'))==140\n        assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==plan['boot_id_required']")
replace("'prospective_source_members':128", "'prospective_source_members':142",3)
replace("'distinct_new_tests':1", "'prospective_test_members':140")
replace('    assert len(flat)==116','    assert len(flat)==119')
replace("        old_ids=[(x['classname'],x['name']) for x in ids if x!=plan['new_case']]","        observed_set={(x['classname'],x['name']) for x in ids}\n        expected_set={(x['classname'],x['name']) for x in plan['expected_case_set']}\n        assert observed_set==expected_set, 'Full or explicit shard case set differs; no omitted case may qualify.'\n        original_set={(x['classname'],x['name']) for x in plan['original_case_members']}\n        old_ids=[(x['classname'],x['name']) for x in ids if (x['classname'],x['name']) in original_set]")
replace("'prospective_rows_reproved':337", "'prospective_rows_reproved':366")
replace("'new_test_members':1", "'new_test_members':14",2)
replace("'prospective_rows':337", "'prospective_rows':366")
helpers=lambda text:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert helpers(operator)==helpers(original) and len(helpers(operator))==10
compile(operator,'dispatch.template.py','exec');write(BASE/'templates/dispatch.UNSEALED.template.py',operator.encode())
record={'schema':'full142-operator-source-template-preparation-v1','status':'unsealed_explicit_invocation_refusal','manifest':ref(BASE/'templates/INTAKE-MANIFEST.UNSEALED.json'),'operator':ref(BASE/'templates/dispatch.UNSEALED.template.py'),
 'original_dispatcher':ref(OLD/'dispatch_once.py'),'counts':{'source_recursive':142,'source_guard_flat':119,'permanent_tests':140,'scripts':53,'packet_source_rows':365,'mirror_rows':366,'expected_full_cases':1718},
 'ten_original_helper_ASTs_exact':True,'limits':plan['limits'],'models_and_tools':'Old324 original owner rows plus original BasicPitch model230444/2c3c... and old native tools; no acquisition or new grants. Fresh root-owned metadata preflight required.',
 'required_before_sealing':['Corrected11 original qualified outcome and measured runtime.','Select single full1718 or disjoint source-identical1713+5 coverage; no cap increase.','Replace template unconditional refusal, fresh exclusive attempt/source/operator/archive paths and final bytes pins.','Finalize exact selected_tests/expected_case_set and mode-specific old-suite sequence comparison disclosure.','Full source/archive/operator peers and fresh native tools/PATH/current-owner admission.'],
 'unverified':['Template AST compile only, no target import/test/cloud/model execution.','No archive, final source proposal, runtime or CI clearance.','Native/customer-positive acceptance and calibration remain separate.']}
write(BASE/'templates/TEMPLATE-PREPARATION.json',enc(record))
print(json.dumps({k:ref(p) for k,p in {'record':BASE/'templates/TEMPLATE-PREPARATION.json','operator':BASE/'templates/dispatch.UNSEALED.template.py','manifest':BASE/'templates/INTAKE-MANIFEST.UNSEALED.json'}.items()}))
