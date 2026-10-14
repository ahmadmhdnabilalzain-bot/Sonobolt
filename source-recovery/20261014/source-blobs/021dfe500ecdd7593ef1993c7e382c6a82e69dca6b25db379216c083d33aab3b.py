"""Independent stdlib-only source/hash/AST review; no proposed module execution."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=ROOT/'.runtime/discovery-current-ci-integration-preparation'
OUT=ROOT/'.runtime/discovery-current-ci-source-independent'
OUT.mkdir(exist_ok=True)
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def row(path,body):return {'path':path,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def ref(path):return row(path.relative_to(ROOT).as_posix(),path.read_bytes())
def check(item,path):
    body=path.read_bytes()
    assert (len(body),hashlib.sha256(body).hexdigest())==(item['bytes'],item['sha256']),(str(path),'identity mismatch')
    return body
def fns(body):return {x.name:ast.dump(x,include_attributes=False) for x in ast.parse(body).body if isinstance(x,ast.FunctionDef)}
primary=json.loads((BASE/'PRIMARY-ASSOCIATION.json').read_bytes())
proposal=json.loads(check(primary['references']['SOURCE-PROPOSAL.json'],BASE/'SOURCE-PROPOSAL.json'))
freeze=json.loads(check(primary['references']['SOURCE-FREEZE.json'],BASE/'SOURCE-FREEZE.json'))
assert (BASE/'PRIMARY-ASSOCIATION.json').stat().st_size==4757
assert ref(BASE/'SOURCE-PROPOSAL.json')['sha256']=='c236da02777263b61dd717f0395234462f47cb8201fc0e115213086e453304a0'
assert ref(BASE/'SOURCE-FREEZE.json')['sha256']=='347522525f3afba919e3a2ee87dea8844224cb6c3db1074e6286dbfe48401fab'
all_rows=freeze['owned_files']+freeze['external_files']
assert len(all_rows)==freeze['row_count']==len({r['path'] for r in all_rows})==588
for r in all_rows:check(r,ROOT/r['path'])
targets=proposal['targets'];assert len(targets)==proposal['target_count']==23
overlay={t['target']:ROOT/t['proposed_path'] for t in targets}
unchanged=proposal['unchanged_control_material'];assert len(unchanged)==5
for r in unchanged:
    p=BASE/'proposed'/r['path'];check(r,p);check(r,ROOT/r['path']);overlay[r['path']]=p
changed_functions={};parsed=[]
for t in targets:
    body=check(t['after'],overlay[t['target']])
    if t['before'] is None:
        assert not (ROOT/t['target']).exists(),('new target exists',t['target'])
    else:
        check(t['before'],ROOT/t['original_path']);check(t['before'],ROOT/t['target'])
    if t['target'].endswith('.py'):
        ast.parse(body);compile(body,t['target'],'exec');parsed.append(t['target'])
        if t['before'] is not None:
            old=fns((ROOT/t['original_path']).read_bytes());new=fns(body)
            changed_functions[t['target']]={'added':sorted(set(new)-set(old)),'removed':sorted(set(old)-set(new)),'changed':sorted(n for n in set(old)&set(new) if old[n]!=new[n])}
def actual(name):return overlay.get(name,ROOT/name)
def validate(items):
    assert len({r['path'] for r in items})==len(items)
    for r in items:check(r,actual(r['path']))
M='development/pyin-production-ci-candidate/'
manifest=json.loads(actual(M+'PUBLICATION-MANIFEST.json').read_bytes())
oldmanifest=json.loads((BASE/'originals'/M/'PUBLICATION-MANIFEST.json.txt').read_bytes())
for key in ('historical_original_closure','literal_metadata','replay_targets'):
    assert manifest[key]==oldmanifest[key],('history changed',key)
assert [len(manifest[k]) for k in ('current_closure','code_files','historical_original_closure','literal_metadata','replay_targets')]==[534,330,341,22,35]
for key in ('current_closure','code_files','packet_files','test_files','literal_metadata','published_metadata'):
    validate(manifest[key])
policy=json.loads(actual(M+'POLICY.json').read_bytes())
oldpolicy=json.loads((BASE/'originals'/M/'POLICY.json.txt').read_bytes())
for key in ('case_counts','base_excluded_skips','cpu_required','historical_adjacent_publication_manifest'):
    if key in oldpolicy:assert policy[key]==oldpolicy[key],('unrelated policy changed',key)
discovery=policy['automatic_discovery_production'];mock=policy['automatic_discovery_ci_controls']
assert discovery['expected_count']==mock['expected_count']==10
assert discovery['skip_exclusions']==mock['skip_exclusions']=={}
validate(discovery['references']);validate(mock['test_files'])
validate(policy['pyin_production']['test_files'])
for k in ('source_origin_reference','current_source_association_reference','setup_current_source_association_reference'):
    validate([policy['pyin_production'][k]])
validate(policy['current_ci_software_controls']['test_files'])
validate([policy['current_ci_software_controls']['source_origin_reference']])
validate(policy['current_fixture_source_admissions']['references'])
selection=policy['pyin_production']['test_files']+[policy['pyin_production'][k] for k in ('source_origin_reference','current_source_association_reference','setup_current_source_association_reference')]+policy['current_ci_software_controls']['test_files']+[policy['current_ci_software_controls']['source_origin_reference']]+policy['current_fixture_source_admissions']['references']+discovery['references']+mock['test_files']
assert len({r['path'] for r in selection})==len(selection)
controls='development/automatic-discovery-proof-reuse-canonical-controls/'
testbody=actual(controls+'test_discovery_proof_reuse.py').read_bytes()
original_private=(ROOT/'development/automatic-discovery-proof-reuse-retention-successor/test_discovery_proof_reuse.py').read_bytes()
selected={n:v for n,v in fns(testbody).items() if n.startswith('test_')}
assert len(selected)==10 and all(fns(original_private)[n]==v for n,v in selected.items())
assert discovery['case_ids']==['development.automatic-discovery-proof-reuse-canonical-controls.test_discovery_proof_reuse::'+n for n in selected]
mock_names=[n for n in fns(actual(M+'test_discovery_gate_controls.py').read_bytes()) if n.startswith('test_')]
assert len(mock_names)==10 and mock['case_ids']==['development.pyin-production-ci-candidate.test_discovery_gate_controls::'+n for n in mock_names]
oldtests=(BASE/'originals'/M/'test_current_gate_controls.py.txt').read_bytes()
newtests=actual(M+'test_current_gate_controls.py').read_bytes()
assert newtests.replace(b"len(observed['current_closure']) == 242",b"len(observed['current_closure']) == 241")==oldtests
assert len([n for n in fns(newtests) if n.startswith('test_')])==10
workflow=actual('.github/workflows/verify.yml').read_text()
candidate_workflow=actual(M+'verify.yml').read_text()
manifest_sha=hashlib.sha256(actual(M+'PUBLICATION-MANIFEST.json').read_bytes()).hexdigest()
historical_candidate_bootstrap='21254f08d44ad74cee7f2e5511975ec665eb269c5b4a87aeb2cb642f8c5dd888'
assert workflow.count('ADJACENT_MANIFEST_SHA: '+manifest_sha)==1
assert candidate_workflow.replace('ADJACENT_MANIFEST_SHA: '+historical_candidate_bootstrap,'ADJACENT_MANIFEST_SHA: '+manifest_sha)==workflow
template=json.loads(actual(discovery['template_reference']['path']).read_bytes())
validate(template['rows']);assert len(template['rows'])==template['row_count']==242
assert len(template['production_source_members'])==116 and len(template['permanent_test_members'])==126
assert template['production_source_members']==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
assert template['permanent_test_members']==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
helper=actual('development/discovery-current-ci-candidate/prepare_epoch.py').read_text()
assert 'TEMPLATE_SHA256 = '+json.dumps(discovery['template_reference']['sha256']) in helper
assert [n for n in discovery['child_command_suffix'] if n in ('-k','-m','--deselect')]==['-m']
assert discovery['child_command_suffix']==['-B','-m','pytest','-q','--import-mode=importlib','--rootdir=.','--junitxml=verification/discovery-retention-tests.xml',controls+'test_discovery_proof_reuse.py']
origin=json.loads(actual(M+'CONTROL-SOURCE-ORIGIN.json').read_bytes());validate(origin['files'])
assert len(origin['production_source_members'])==116 and len(origin['permanent_test_members'])==126
for r in all_rows:check(r,ROOT/r['path'])
value={'schema':'discovery-current-ci-independent-source-review-v1','status':'clear_source_only_no_installation_or_execution_credit','reviewed_primary':ref(BASE/'PRIMARY-ASSOCIATION.json'),'reviewed_proposal':ref(BASE/'SOURCE-PROPOSAL.json'),'reviewed_freeze':ref(BASE/'SOURCE-FREEZE.json'),'frozen_rows_verified':588,'prospective_targets_verified':23,'unchanged_control_material_verified':5,'current_publication_shape':{'current_closure':534,'code_files':330,'historical_original_closure':341,'literal_metadata':22,'replay_targets':35},'historical_arrays_literal_unchanged':True,'canonical_template':{'production':116,'permanent_tests':126,'rows':242,'canonical_subject':{'bytes':85159,'sha256':'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'}},'changed_function_ASTs':changed_functions,'canonical_ten_case_ASTs_equal_private_original':True,'new_meaningful_synthetic_discovery_cases':10,'existing_metadata_ten_only241_to242_change':True,'workflow_difference':{'only_difference':'Retained historical bootstrap SHA in inactive candidate copy; active workflow pins exact new manifest. This separation also existed before the proposal.','active_manifest_sha256':manifest_sha,'candidate_retained_sha256':historical_candidate_bootstrap},'source_review_conclusions':['Canonical discovery10 is unconditional in both Base matrix jobs and explicitly required by the qualifier.','Portable helper binds full242 current source, literal historical replay, unchanged7 control closure, exact source-owned epoch and original guard limits; it re-proves before and after child execution.','Qualifier joins exact ten XML identities with original guard/source116/stdio hashes, exact child command and committed242 epoch; no skip/failure/error acceptance.','The separate synthetic ten exercise absent step/guard/XML/epoch, source/stream/command tampering, replacement case identity, disallowed outcomes and historical-Q substitution.','Historical341/22/35 metadata remains literal and current13 consumer joins resolve against the proposed overlay.','Strict admission has a distinct already-installed cloud body and unchanged local before body; any future installer must respect those host-specific states.'],'blockers':[],'scope_limits':{'source_only':True,'project_or_target_imports':False,'tests_or_numeric':False,'cloud_calls':False,'installation':False,'Git_index_or_active_source_changes':False,'Linux_Windows_CI_acceptance':False,'natural_acceptance':False,'merge_clearance':False},'remaining_execution_evidence':'Fresh exact-commit Linux/Windows Base canonical10, separate synthetic qualifier10 and full required CI outcomes remain unearned by this source review.'}
out=OUT/'SOURCE-REVIEW.json'
with out.open('xb') as stream:stream.write(encoded(value))
print(json.dumps(ref(out)))
