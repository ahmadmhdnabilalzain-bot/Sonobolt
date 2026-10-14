"""Narrow prospective current-policy oracle; keep original controller checks."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=Path(__file__).parent
HERE=BASE/'refusal-successor'
old=(BASE/'preserved/test_canonical_prepared_refusal_128.py').read_bytes()
text=old.decode()
freeze=json.loads((ROOT/'.runtime/prepared-mix-connected-union-preparation/packet/SOURCE-FREEZE.json').read_bytes())
members=[p[len('src/djai/'):] for p in freeze['candidate_source_members']]
assert len(members)==142 and members==sorted(members)
membership_sha=hashlib.sha256(json.dumps(members,sort_keys=True,separators=(',',':')).encode()).hexdigest()
changes=[]
def replace(before,after):
    global text
    assert text.count(before)==1;text=text.replace(before,after);changes.append({'before':before,'after':after})
replace("assert len(production) == 128 and 'private_prepared_control.py' not in production", "assert len(production) == 142 and 'private_prepared_control.py' not in production\n    assert hashlib.sha256(json.dumps(production, sort_keys=True, separators=(',', ':')).encode()).hexdigest() == "+repr(membership_sha))
replace("assert len(inventory) == 128 and state['implementation']['source_inventory'] == inventory", "assert len(inventory) == 142 and state['implementation']['source_inventory'] == inventory")
replace("'recursive_source_members':128", "'recursive_source_members':142")
before="""        assert observed['purpose'] == 'natural_report_observation_only'
        assert observed['refuse_playable_output'] is True
        assert observed['prepared_asset_count'] == observed['new_worker_calls'] == observed['render_count'] == 0
        assert observed['natural_acceptance'] is observed['production_activation'] is False
        assert all(v == 'unknown_unqualified' for v in observed['required_natural_authorities'].values())
        assert [r['source_reference'] for r in observed['original_report_observations']] == sources
"""
after="""        from djai.prepared_set import intro_contract as C, natural_contract
        assert observed['schema'] == 'qualified-natural-entry-contract-v1'
        assert observed['purpose'] == 'natural_prepared_entry_contract'
        assert observed['status'] == 'unsupported' and observed['refuse_playable_output'] is True
        assert observed['prepared_entry_count'] == observed['new_worker_calls'] == observed['render_count'] == 0
        assert observed['render_authorized'] is False and observed['all_uploaded_tracks_required'] is True
        assert observed['accepted_instrumental_entry_policy'] is False
        assert observed['natural_acceptance'] is observed['production_activation'] is False
        assert observed['missing_authorities'] == list(natural_contract.REQUIRED_ROLES)
        assert observed['policy_reference'] is None
        assert observed['original_source_references'] == sources
        reports = [json.loads(Path(path).read_bytes()) for path in core['map_paths']]
        assert observed['report_semantic_sha256_by_track'] == [C._digest(report) for report in reports]
        assert [report['source']['sha256'] for report in reports] == [source['sha256'] for source in sources]
        assert [item['closure']['source_sha256'] for item in core['automatic_analysis']] == [source['sha256'] for source in sources]
        source_observations = observed['natural_observations']
        assert source_observations['purpose'] == 'natural_observation_and_independent_qualification'
        assert [entry['source_reference'] for entry in source_observations['source_entries']] == sources
        assert source_observations['render_count'] == source_observations['new_worker_calls'] == 0
        assert source_observations['render_authorized'] is False
        assert all(entry['positive_policy_admission'] == 'not_available' for entry in source_observations['source_entries'])
        catalogue = observed['application_catalogue_reference']
        assert Path(catalogue['path']) == ROOT/'src/djai/prepared_set/natural_methods.json'
        catalogue_bytes = Path(catalogue['path']).read_bytes()
        assert len(catalogue_bytes) == catalogue['bytes'] == natural_contract.APPLICATION_CATALOGUE_BYTES
        assert hashlib.sha256(catalogue_bytes).hexdigest() == catalogue['sha256'] == natural_contract.APPLICATION_CATALOGUE_SHA256
        assert json.loads(catalogue_bytes)['methods'] == []
        assert len(observed['application_role_decisions']) == len(sources)
        assert all(decision['status'] == 'unsupported' for row in observed['application_role_decisions'] for decision in row)
        assert len(observed['conditional_coordinate_plans']) == len(sources)
        assert all(plan['render_authorized'] is False for plan in observed['conditional_coordinate_plans'])
"""
replace(before,after)
reversed_text=text
for change in reversed(changes):
    assert reversed_text.count(change['after'])==1
    reversed_text=reversed_text.replace(change['after'],change['before'])
assert reversed_text.encode()==old
ast.parse(text)
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
target=HERE/'tests/test_canonical_prepared_refusal.py';write(target,text.encode())
patch=''.join(difflib.unified_diff(old.decode().splitlines(True),text.splitlines(True),fromfile='historical128',tofile='prospective142'))
write(HERE/'REFUSAL-ORACLE.patch',patch.encode())
report={'schema':'prospective142-genuine-refusal-oracle-source-v1','status':'unsealed_draft_requires_independent_peer_and_focused110_outcome',
 'before':ref(BASE/'preserved/test_canonical_prepared_refusal_128.py'),'after':ref(target),'patch':ref(HERE/'REFUSAL-ORACLE.patch'),
 'changes':changes,'exact_original_reversal':True,'production_membership_sha256':membership_sha,
 'preserved_oracles':['Genuine parent controller and child process, observed PID/birth, original two real analyses/source rows, exit2/statusunsupported, cleanupverified, saved public result equality.','No worker lifecycle/analysis/provider/planner replacement; no extra skip/fallback.','No ordinary plan, output_path, render directory or mix.wav; unchanged original600/3072/256/supervisor grant and launcher inventory proof.','Current contract still requires no admitted methods/positive policy, zero derivatives and renders, original source/report/closure order and six missing authorities.'],
 'unverified':['No test imported/executed.','No cloud/dependency/model/body transfer or canonical changes.','Refusal remains customer-negative and does not qualify playable positive output.','Full142 runtime/model-call envelope and source operator still need exact independent review.']}
write(HERE/'SOURCE-DRAFT.json',(json.dumps(report,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({'draft':ref(HERE/'SOURCE-DRAFT.json'),'source':ref(target)}))
