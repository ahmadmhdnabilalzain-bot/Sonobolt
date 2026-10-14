"""Stdlib-only audit of original mirror full-suite metadata; never imports the engine."""
from pathlib import Path
import ast
import argparse
import re
from collections import Counter
import hashlib
import json
import os
import stat
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
HELD = {}

def stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and not path.is_symlink()
    parents = []
    for p in path.parents:
        t = p.lstat()
        assert stat.S_ISDIR(t.st_mode) and not p.is_symlink()
        parents.append((str(p), t.st_dev, t.st_ino, t.st_mode))
    return ((s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
             s.st_mtime_ns, s.st_ctime_ns), tuple(parents))

def hold(relative):
    path = ROOT / relative
    before = stamp(path)
    with path.open('rb') as stream:
        f = os.fstat(stream.fileno())
        fd = (f.st_dev, f.st_ino, f.st_mode, f.st_nlink, f.st_size,
              f.st_mtime_ns, f.st_ctime_ns)
        assert fd[:6] == before[0][:6]
        raw = stream.read()
        f = os.fstat(stream.fileno())
        assert fd == (f.st_dev, f.st_ino, f.st_mode, f.st_nlink, f.st_size,
                      f.st_mtime_ns, f.st_ctime_ns)
    assert stamp(path) == before and len(raw) == before[0][4]
    prior = HELD.setdefault(relative, (before, raw))
    assert prior == (before, raw)
    return raw

def ref(relative):
    raw = hold(relative)
    return {'path': relative, 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')

def save(name, value):
    raw = json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False,
                     allow_nan=False).encode('utf-8') + b'\n'
    path = OUT / name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert path.read_bytes() == raw
    print(json.dumps({'path': str(path), 'bytes': len(raw),
                      'sha256': hashlib.sha256(raw).hexdigest()}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--guard-id', required=True)
    parser.add_argument('--result-bytes', required=True, type=int)
    parser.add_argument('--result-sha256', required=True)
    args = parser.parse_args()
    assert re.fullmatch('[0-9a-f]{32}', args.guard_id)
    assert 0 < args.result_bytes <= 2*1024**2
    assert re.fullmatch('[0-9a-f]{64}', args.result_sha256)
    local = {name: '.runtime/jamalt-discovery-prerequisite-recovery/fresh-fullmirror/actual/'+name for name in
             ('result.json','stdout.txt','stderr.txt','tests.xml','TERMINAL.json','DISPATCH.json')}
    local_refs = {name: ref(path) for name,path in local.items()}
    assert local_refs['result.json']['bytes'] == args.result_bytes
    assert local_refs['result.json']['sha256'] == args.result_sha256
    guard = json.loads(hold(local['result.json']))
    terminal = json.loads(hold(local['TERMINAL.json']))
    dispatch = json.loads(hold(local['DISPATCH.json']))
    intake_path = '.runtime/jamalt-discovery-prerequisite-recovery/fresh-fullmirror/INTAKE-MANIFEST.json'
    intake_ref = ref(intake_path)
    assert intake_ref['bytes'] == 71797 and intake_ref['sha256'] == 'e06a2294e23604936fa594c8fa69f530c3e529e72ae31f38a0b9d98b09cc2eba'
    intake = json.loads(hold(intake_path))
    operator_path = '.runtime/jamalt-discovery-prerequisite-recovery/fresh-fullmirror/prepare_and_run_once.py'
    operator_ref = ref(operator_path)
    assert operator_ref['bytes'] == 14821 and operator_ref['sha256'] == 'b041617932b39cc5af19638cccff45b7317420ad6e43befd5d26e0689193a078'
    proposal_path = '.runtime/jamalt-discovery-prerequisite-recovery/fresh-fullmirror/SOURCE-PROPOSAL.json'
    proposal_ref = ref(proposal_path)
    assert proposal_ref['sha256'] == 'e849d411544ff1d103e62e15769201ca191b3c9e411eca89987fb7a2f885fba5'
    mirror = intake['mirror_root']
    assert mirror == '/tmp/djai-discovery-fullsuite-mirror-e94109eb2acb437395919a531ea3a57a'
    canonical_root = '/workspaces/djai-engine'
    guard_root = mirror+'/.runtime/verification/guarded-'+args.guard_id
    assert guard['output_directory'] == guard_root
    assert guard['status'] == 'complete' and guard['returncode'] == 0
    assert guard['limits'] == intake['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,
            'available_floor_mib':256,'minimum_launch_mib':1536}
    assert guard['command'] == intake['child_command']
    assert 0 <= guard['elapsed_seconds'] <= 600 and 0 <= guard['peak_process_tree_rss_mib'] <= 3072
    assert guard['minimum_sampled_available_memory_mib'] >= 256
    assert guard['source_inventory_unchanged'] is True
    for name in ('stdout','stderr'):
        assert guard[name+'_sha256'] == local_refs[name+'.txt']['sha256']
    assert hold(local['stderr.txt']) == b''
    assert re.search(rb'1629 passed, 5 skipped in [0-9]+(?:\.[0-9]+)?s', hold(local['stdout.txt']))
    assert terminal['schema'] == 'byte-exact-fullsuite-mirror-terminal-v1'
    assert terminal['guard_result_path'] == guard_root+'/result.json'
    assert terminal['guard_result_sha256'] == local_refs['result.json']['sha256']
    assert terminal['guard_returncode'] == 0 and terminal['original_and_mirror_full_bytes_reproved'] is True
    assert terminal['producer_fields_absent'] == []
    assert terminal['observed_counts'] == {'error':0,'failure':0,'passed':1629,'skipped':5}
    assert dispatch['schema'] == 'byte-exact-fullsuite-mirror-dispatch-v1'
    assert dispatch['argv'] == intake['guard_command']
    assert dispatch['limits'] == intake['limits']
    assert dispatch['manifest_sha256'] == intake_ref['sha256'] and dispatch['row_count'] == 324
    assert dispatch['mirror_root'] == mirror and dispatch['original_root'] == canonical_root
    assert dispatch['no_production_mutation'] is True
    assert dispatch['claim_scope'] == terminal['claim_scope'] == intake['scope']
    for name in ('ffmpeg','ffprobe'):
        row = dispatch['external_tools'][name]
        assert {'selected':row['selected_path'],'resolved':row['resolved_path'],
                'bytes':row['bytes'],'sha256':row['sha256']} == intake['tools'][name]
    assert dispatch['external_tools']['node'] == intake['tools']['node']
    xml = ET.fromstring(hold(local['tests.xml']))
    suites = list(xml.iter('testsuite'))
    assert len(suites) == 1
    assert {k:int(suites[0].get(k)) for k in ('tests','failures','errors','skipped')} == {
        'tests':1634,'failures':0,'errors':0,'skipped':5}
    cases = list(xml.iter('testcase'))
    identities = [(c.get('classname'),c.get('name')) for c in cases]
    assert len(cases) == len(set(identities)) == 1634
    identity_sha = hashlib.sha256(canonical(identities)).hexdigest()
    assert identity_sha == intake['required_case_identity_sequence_sha256']
    counts = Counter()
    skips = []
    for c in cases:
        outcomes = [n for n in c if n.tag in ('failure','error','skipped')]
        assert len(outcomes) <= 1
        counts[outcomes[0].tag if outcomes else 'passed'] += 1
        if outcomes:
            assert outcomes[0].tag == 'skipped'
            skips.append({'classname':c.get('classname'),'name':c.get('name'),
                          'message':outcomes[0].get('message')})
    assert counts == {'passed':1629,'skipped':5}
    assert skips == intake['required_skips']
    previous_path = '.runtime/discovery-fullsuite-prepend-actual-independent/FAILED-QUALIFIED.json'
    previous_ref = ref(previous_path)
    assert previous_ref['sha256'] == 'd7ca513e6ccd09fe4131bd08e0e3afa51967235b6849023a454c93a94c788383'
    previous = json.loads(hold(previous_path))
    assert identity_sha == previous['case_identity_sequence_sha256'] and skips == previous['skips']
    assert all(not list(c) for c in cases if (c.get('classname'),c.get('name')) in
               {(r['classname'],r['name']) for r in previous['failed_cases']})
    source_rows = [r for r in intake['rows'] if r['path'].startswith('src/djai/') and r['path'].endswith('.py')]
    test_rows = [r for r in intake['rows'] if r['path'].startswith('tests/') and r['path'].endswith('.py')]
    script_rows = [r for r in intake['rows'] if r['path'].startswith('scripts/') and r['path'].endswith('.py')]
    assert (len(source_rows),len(test_rows),len(script_rows)) == (116,126,53)
    assert len(intake['rows']) == intake['row_count'] == 324
    assert sum(r['bytes'] for r in intake['rows']) == intake['total_bytes'] == 2834742
    model_path = 'models/basic-pitch/nmp.onnx'
    model_row = next(r for r in intake['rows'] if r['path'] == model_path)
    assert model_row == {'path':model_path,'bytes':230444,
        'sha256':'2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec'}
    for row in intake['rows']:
        if row['path'] != model_path:
            assert ref(row['path']) == row
    assert guard['source_hashes_at_launch'] == {mirror+'/'+r['path']:r['sha256'] for r in source_rows}
    for prefix in intake['membership']:
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py')) == intake['membership'][prefix]
    automatic = next(r for r in source_rows if r['path'] == 'src/djai/automatic_analysis.py')
    assert automatic['bytes'] == 85159 and automatic['sha256'] == '2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'
    basic_names = ['test_installed_model_real_window','test_real_worker_decode_resample_and_artifacts']
    assert all(any(c.get('classname') == 'tests.test_basic_pitch' and c.get('name') == name and not list(c) for c in cases) for name in basic_names)
    queue_cases = [c for c in cases if c.get('classname') == 'tests.test_analysis_obligation_queue']
    assert len(queue_cases) == 10 and all(not list(c) for c in queue_cases)
    cloud = {}
    for name in ('result.json','stdout.txt','stderr.txt','tests.xml'):
        path = mirror+'/.runtime/tests.xml' if name == 'tests.xml' else guard_root+'/'+name
        cloud[name] = dict(local_refs[name],path=path)
    cloud_intake = dict(intake_ref,path=intake['operator_runtime_directory']+'/INTAKE-MANIFEST.json')
    full_counts = {'tests':1634,'passed':1629,'failed':0,'errors':0,'skipped':5}
    result = {
        'schema':'discovery-fullsuite-tmp-mirror-qualified-v1',
        'status':'qualified_actual_byte_exact_mirror_full_permanent_suite_software_only',
        'scope':'Independent stdlib metadata audit; unfiltered byte-exact mirror suite. Not canonical-path execution, natural/music acceptance, Windows or CI approval.',
        'outcome':{'counts':full_counts,'guard_status':'complete','guard_returncode':0,
            'elapsed_seconds':guard['elapsed_seconds'],'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],
            'minimum_sampled_available_memory_mib':guard['minimum_sampled_available_memory_mib'],
            'junit_suite_attributes':suites[0].attrib},
        'counts':full_counts,'limits':guard['limits'],'command':guard['command'],
        'original_cloud_records':cloud,'local_transport_records':local_refs,
        'original_additional_cloud_records':{
            'TERMINAL.json':dict(local_refs['TERMINAL.json'],path=mirror+'/.runtime/TERMINAL.json'),
            'DISPATCH.json':dict(local_refs['DISPATCH.json'],path=mirror+'/.runtime/DISPATCH.json')},
        'command_manifest_reference':cloud_intake,'source_epoch_reference':cloud_intake,
        'source_epoch_reference_kind':'original_intake_manifest_with_324_exact_rows',
        'local_intake_reference':intake_ref,'operator_reference':dict(operator_ref,path=intake['operator_runtime_directory']+'/prepare_and_run_once.py'),
        'source_proposal_reference':proposal_ref,'case_identity_count':1634,'case_identity_sequence_sha256':identity_sha,
        'all_case_identities_equal_original_failed_run_in_original_order':True,
        'all_previous_22_failures_and_5_setup_errors_now_passed':True,
        'skips':skips,'no_new_or_changed_skips':True,'historical_failure_reference':previous_ref,
        'source_audit':{'canonical_root':canonical_root,'execution_root':mirror,'execution_path_scope':'byte_exact_mirror',
            'production_count':116,'permanent_test_count':126,'script_count':53,'intake_count':324,
            'intake_bytes':2834742,'canonical_and_mirror_production_sha_mapping_equal':True,
            'automatic_analysis_reference':automatic,'production_rows':source_rows,'permanent_test_rows':test_rows,
            'current_local_323_nonmodel_intake_bodies_and_membership_reproved':True,
            'current_local_242_source_and_test_bodies_reproved':True,
            'model_body_read_locally':False,
            'model_reference_admission_and_remote_copy_scope':'Model row pinned; original producer reports original+mirror full byte reproof. Reviewer did not access cloud model or PCM.',
            'producer_original_and_mirror_full_bytes_reproved':terminal['original_and_mirror_full_bytes_reproved'],
            'producer_post_mirror_source_inventory_unchanged':guard['source_inventory_unchanged'],
            'physical_owner_and_cloud_terminal_conclusions_are_producer_reported':True},
        'queue_subset':{'classname':'tests.test_analysis_obligation_queue','counts':{'passed':10,'failed':0,'errors':0,'skipped':0},
            'case_names':[c.get('name') for c in queue_cases],
            'source_reference':next(r for r in test_rows if r['path']=='tests/test_analysis_obligation_queue.py'),
            'execution_path_scope':'byte_exact_mirror'},
        'real_basic_pitch_subset':{'passed_names':basic_names,'count':2,'extra_model_skip_not_introduced':True},
        'external_tool_records':dispatch['external_tools'],
        'producer_stream_hashes_match_original_local_copies':True,
        'producer_fields_absent':['source_inventory_after','cleanup'],
        'missing_fields_not_filled':True,
        'proof_limits':['No cloud calls, target imports, numerical tests, model body or media reads by reviewer.',
            'Current local FD/body proofs do not constitute new cloud physical observation.',
            'Producer full original+mirror proofs and original-owner handling are associated through held operator and terminal; no fabricated per-leaf cloud stamps.',
            'Normal permanent suite retains its five declared skips. Separate realworkspace canonical10/strict28 and natural-pair admissions remain distinct.'],
        'activation':False,'music_accuracy':False,'ci_acceptance':False,
        'review_script_reference':ref('.runtime/jamalt-discovery-prerequisite-recovery/fresh-fullmirror/actual-review/review_metadata.py')}
    assert 'source_inventory_after' not in guard and 'cleanup' not in guard
    for path in list(HELD):
        hold(path)
    for prefix in intake['membership']:
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py')) == intake['membership'][prefix]
    save('QUALIFIED.json',result)


if __name__ == '__main__':
    main()
