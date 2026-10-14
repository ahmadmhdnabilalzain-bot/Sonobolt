"""Join held source proposals into one finite, root-only three-gate plan."""
import hashlib
import json
from pathlib import Path

ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=ROOT/'.runtime/jamalt-discovery-prerequisite-recovery'
FULL=BASE/'fresh-fullmirror'
CONTROLS=BASE/'fresh-controls'

def ref(path):
    body=path.read_bytes()
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}

fp=json.loads((FULL/'SOURCE-PROPOSAL.json').read_bytes())
cp=json.loads((CONTROLS/'SOURCE-PROPOSAL.json').read_bytes())
fm=json.loads((FULL/'INTAKE-MANIFEST.json').read_bytes())
cm=json.loads((CONTROLS/'packet/COMMAND-MANIFEST.json').read_bytes())
inventory_path=ROOT/'.runtime/JAMALT-DISCOVERY-PREREQUISITE-INVENTORY.json'
inventory=json.loads(inventory_path.read_bytes())
canonical={r['path']:r for r in inventory['canonical242']['epoch_rows']}
assert len(canonical)==242 and inventory['canonical242']['all_current_rows_and_membership_match']
assert {r['path']:r for r in cm['canonical_epoch_rows']}==canonical
assert {r['path']:r for r in fm['rows'] if r['path'] in canonical}==canonical
assert fp['limits']==cp['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert cp['row_count']==len(cp['files'])==9
transfers=[]
for name in ('prepare_and_run_once.py','INTAKE-MANIFEST.json'):
    r=ref(FULL/name)
    transfers.append({'local_reference':r,'destination':fp['operator_runtime_directory']+'/'+name})
for expected in cp['files']:
    local=CONTROLS/'packet'/expected['path'];actual=ref(local)
    assert all(actual[k]==expected[k] for k in ('bytes','sha256'))
    transfers.append({'local_reference':actual,'destination':cp['remote_metadata_root']+'/'+expected['path']})
steps=[{'order':1,'selection':'full_permanent_suite_byte_exact_mirror',
    'argv':fp['root_only_command'],'working_directory':'/workspaces/djai-engine',
    'source_proposal_reference':ref(FULL/'SOURCE-PROPOSAL.json'),
    'independent_source_review_reference':ref(BASE/'FRESH-FULLMIRROR-SOURCE-REVIEW.json'),
    'runtime_root':fp['mirror_root']+'/.runtime','junit':fp['mirror_root']+'/.runtime/tests.xml',
    'guard_record_policy':fp['mirror_root']+'/.runtime/verification/guarded-<actual32hex>/result.json',
    'additional_records':['DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'],
    'required_counts':{'tests':1634,'passed':1629,'failed':0,'errors':0,'skipped':5},
    'required_case_sequence_sha256':fm['required_case_identity_sequence_sha256'],
    'same_five_skip_identities_and_reasons':True,'execution_scope':'byte_exact_mirror'}]
for order,selection in ((2,'discovery10'),(3,'pyin28')):
    s=cm['selections'][selection]
    steps.append({'order':order,'selection':selection,'argv':cp['commands'][selection],
        'working_directory':'/workspaces/djai-engine','source_proposal_reference':ref(CONTROLS/'SOURCE-PROPOSAL.json'),
        'independent_source_review_required_before_launch':True,
        'runtime_root':s['run_root'],'junit':s['run_root']+'/tests.xml',
        'epoch':s['run_root']+'/attempt-'+s['attempt']+'/CURRENT-EPOCH.json',
        'original_guard_policy':'Exact result path read from this run\'s guard-parent-stdout.txt; unchanged guard publishes /tmp/djai-guarded-verification/guarded-<actual32hex>/result.json',
        'additional_records':['DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'],
        'required_counts':{'tests':s['expected_count'],'passed':s['expected_count'],'failed':0,'errors':0,'skipped':0},
        'expected_cases_bound_by':ref(CONTROLS/'packet/COMMAND-MANIFEST.json'),
        'execution_scope':'canonical_workspace_source','strict_flag':{'DJAI_PYIN_CANONICAL':'1'} if selection=='pyin28' else None})
plan={'schema':'jamalt-discovery-finite-three-gate-root-sequence-v1',
    'status':'source_only_commands_for_root_sequential_execution_and_actual_qualification',
    'actual_failure_inventory_reference':ref(inventory_path),
    'actual_inventory_independent_review_reference':ref(BASE/'ACTUAL-INVENTORY-REVIEW.json'),
    'reason':'260 original TMP prerequisites disappeared:242 old mirror bodies and18 metadata records. Current canonical242 and natural family are unchanged; old operator failed before reservation.',
    'current_source':{'production_members':116,'permanent_test_members':126,
        'automatic_analysis_reference':canonical['src/djai/automatic_analysis.py'],
        'canonical_epoch_authority':ref(inventory_path),
        'both_packet_canonical242_maps_equal_inventory':True,
        'strict_association_reference':next(r for r in cm['root_rows'] if r['path']=='development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json')},
    'source_transfer_allowlist':transfers,'steps':steps,'limits_per_gate':fp['limits'],'cpu_threads_per_gate':2,
    'maximum_invocations_per_gate':1,'maximum_simultaneous_numerical_jobs':1,
    'all_run_roots_exclusive_and_fresh':True,'workspace_output_write_bytes':0,
    'source_model_or_dependency_reinstallation':False,'old_native_paths_recreated':False,
    'root_sequence_rules':['Run in order fullsuite, discovery10, then strict28. Confirm the previous numerical job is closed before the next.',
        'For each gate, require the guard to return zero and retain the exact original guard, stdout, stderr, XML, dispatch, terminal and current-source records.',
        'A nonzero guard, changed cases/skips or source mismatch stops dependent launches. Do not loop or repeat the same attempt.',
        'Keep each new TMP source/metadata/output directory and local transport copies through natural admission and actual review; no cleanup during recovery.',
        'After all three fresh scopes independently qualify, reseal one new fixed-TMP natural family/attempt from genuine unchanged processing, scoring and fixed pair protocol. Preserve the old family and failed preflight.'],
    'original_Q_roles_retained_historical':True,'new_Qs_not_inferred_from_old_passes':True,
    'natural_limits_unchanged_when_later_resealed':{'duration_seconds':60,'maximum_renders':2,'maximum_attempts':1,'render_reserve_seconds':90},
    'no_generic_intake_expansion':True,'no_new_outer_guard':True,'no_automatic_retry':True,
    'source_only':True,'cloud_actions_by_plan_author':False,'target_imports':False,'tests_executed_by_plan_author':False,
    'natural_qualification_earned':False,'ci_acceptance_earned':False,'merge_clearance':False}
path=BASE/'ROOT-SEQUENTIAL-PLAN.json'
with path.open('xb') as stream:stream.write((json.dumps(plan,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(path)))
