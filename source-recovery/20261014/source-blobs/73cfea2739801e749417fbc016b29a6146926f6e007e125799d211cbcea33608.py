"""Independent stdlib metadata review; never imports/invokes the live qualifier."""
import hashlib
import json
import math
import pathlib
import subprocess
import xml.etree.ElementTree as ET
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
HERE = pathlib.Path(__file__).resolve().parent
SHA = '2b3efd9f0a09a75e29c41854027072441bc82820'
REPO = 'ahmadmhdnabilalzain-bot/djai-engine'
RUN = 37883010622
FLAGS = dict(check_candidates=True, check_native=True, check_public_path=True,
             check_torch=True, check_effects=True, check_staged=False, check_container=False)
LIMITS = dict(process_tree_mib=3072, available_floor_mib=256,
              deadline_seconds=600, minimum_launch_mib=1536)
EFFECTS = ['test_real_ffmpeg_echo_retains_measured_tail_and_source_identity',
           'test_real_ffmpeg_cut_ramp_executes_declared_stereo_exchange',
           'test_real_ffmpeg_scratch_is_ducked_and_bound_to_prepared_source_controls']
CPU = ['test_synthetic_source_operation_parity_and_unused_bias',
       'test_restricted_loader_rejects_unexpected_global',
       'test_voice_probe_accepts_same_native_clock_and_retains_canonical_geometry',
       'test_voice_probe_keeps_original20ms_canonical_bound',
       'test_voice_worker_consumes_shared_clock_once_and_retains_original_evidence',
       'test_restricted_loading_has_no_unsafe_fallback',
       'test_restricted_loading_rejects_nonfinite_tensor']
JOBS = {
 'Base software (ubuntu-24.04)': ['Capture selected verification input authority', 'Base dependency test gate', 'Hidden native customer flow (Linux)', 'Actual synthetic public request path (Linux)'],
 'Base software (windows-2022)': ['Capture selected verification input authority', 'Base dependency test gate', 'Hidden native customer flow (Windows)'],
 'Repair candidates (manual)': ['Capture selected verification input authority', 'Reproduce original receipt fixture failure', 'Verify repair candidates', 'Verify direct publication and original stdout authority'],
 'Connected transport and timing candidates (manual)': ['Capture selected verification input authority', 'Verify connected producer, line timing and launcher'],
 'CPU PyTorch software (manual)': ['Capture selected verification input authority', 'Prepare pinned source-only architecture comparison', 'Verify the explicitly excluded CPU software cases'],
}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True).stdout

def api(path):
    return subprocess.run(['gh', 'api', 'repos/' + REPO + '/' + path], check=True, capture_output=True).stdout

def decode(raw):
    return json.loads(raw)

def normalize(rows, script=None):
    result = {}
    for key, value in rows.items():
        name = key.replace('\\', '/')
        if '/src/djai/' in name:
            name = 'src/djai/' + name.split('/src/djai/', 1)[1]
        else:
            assert script and name.endswith('/' + script), key
            name = script
        assert name not in result and len(value) == 64
        result[name] = value
    return result

def xml(raw, count, exclusions=None, required=(), intentional=False):
    assert len(raw) <= 32*1024**2 and b'<!DOCTYPE' not in raw.upper() and b'<!ENTITY' not in raw.upper()
    tree = ET.fromstring(raw)
    rows = list(tree.iter('testcase'))
    assert len(rows) == count
    keys = [(r.get('classname'), r.get('name')) for r in rows]
    assert len(set(keys)) == count
    failures = sum(r.find('failure') is not None for r in rows)
    errors = sum(r.find('error') is not None for r in rows)
    skips = []
    for row in rows:
        s = row.find('skipped')
        if s is not None:
            name, reason = row.get('name'), s.get('message')
            assert exclusions and reason in exclusions.get(name, []), (name, reason)
            skips.append(dict(name=name, reason=reason))
    assert errors == 0 and failures == (3 if intentional else 0)
    assert not intentional or not skips
    for name in required:
        found = [r for r in rows if r.get('name') == name]
        assert len(found) == 1 and found[0].find('skipped') is None
    times = [t.get('time') for t in tree.iter('testsuite')]
    return dict(collected=count, passed=count-failures-len(skips), failures=failures,
                errors=errors, skips=skips, junit_times=times, sha256=digest(raw)), keys

def unique(names, leaf):
    found = [n for n in names if n.rsplit('/', 1)[-1] == leaf]
    assert len(found) == 1, (leaf, found)
    return found[0]

def guard(z, marker, sources):
    found = []
    for name in z.namelist():
        if name.startswith('.runtime/verification/guarded-') and name.endswith('/result.json'):
            value = decode(z.read(name))
            if any(marker in p.replace('\\', '/') for p in value.get('command', [])):
                found.append((name, value))
    assert len(found) == 1, marker
    name, value = found[0]
    assert value['status'] == 'complete' and value['returncode'] == 0 and value['source_inventory_unchanged'] is True
    assert value['limits'] == LIMITS and normalize(value['source_hashes_at_launch']) == sources
    command = value['command']
    if marker == 'scripts/verify_native_mix.py':
        assert len(command) == 3 and command[1:] == [marker, '--run']
    elif marker == 'connected-candidate-tests.xml':
        assert command[command.index('-p')+1] == 'current_admission_plugin'
    else:
        assert '-s' in command and 'development/spleeter-direct-diagnostic-candidate/test_stdout_authority.py' in command
    folder = name.rsplit('/', 1)[0]
    for role in ('stdout', 'stderr'):
        assert digest(z.read(folder + '/' + role + '.txt')) == value[role + '_sha256']
    elapsed, peak, available = value['elapsed_seconds'], value['peak_process_tree_rss_mib'], value['minimum_sampled_available_memory_mib']
    assert all(isinstance(v, (int, float)) and math.isfinite(v) for v in [elapsed, peak, available])
    assert 0 < elapsed <= 600 and 0 <= peak <= 3072 and available >= 256
    return dict(path=name, sha256=digest(z.read(name)), elapsed_seconds=elapsed,
                peak_mib=peak, minimum_available_mib=available, source_count=len(sources), stream_hashes_match=True, command=command)

def pipeline(z, sources, drivers, public=False):
    prefix = 'benchmarks/autonomous-mix/' if public else 'benchmarks/native-mix/'
    leaf = '/results.json' if public else '/result.json'
    found = []
    for name in z.namelist():
        if name.startswith(prefix) and name.endswith(leaf):
            value = decode(z.read(name))
            if isinstance(value, dict) and 'protocol_sha256' in value and 'cases' in value:
                found.append((name, value))
    assert len(found) == 1
    name, value = found[0]
    assert value['status'] == 'complete' and value['frozen_inputs_unchanged'] is True
    folder = name.rsplit('/', 1)[0]
    raw = z.read(folder + '/protocol.json')
    assert digest(raw) == value['protocol_sha256']
    protocol = decode(raw)
    script = 'scripts/verify_autonomous_mix.py' if public else 'scripts/verify_native_mix.py'
    assert normalize(protocol['code_hashes'], script) == {**sources, script: drivers[script]}
    assert protocol.get('archived_code_hashes', protocol['code_hashes']) == protocol['code_hashes']
    names = [r['case'] for r in value['cases']]
    assert len(names) == len(set(names))
    if public:
        assert set(names) == {'2-source', '3-source', '20-source'}
        assert all(r['status'] == r['validation_status'] == 'complete' for r in value['cases'])
        assert value['cleanup']['cleanup_complete'] is True and value['cleanup']['remaining_observed_pids'] == [] and value['cleanup']['errors'] == []
        assert protocol['limits'] == dict(timeout_seconds=600, process_tree_rss_mib=3072, available_floor_mib=256)
        assert digest(z.read(folder + '/worker-results.json')) == value['worker_results_sha256']
    else:
        assert set(names) == {'files_duration_generate_export', 'unresolved_instruction', 'cancel_observed_analysis', 'generate_after_verified_cancellation'}
        assert all(r['status'] == 'complete' for r in value['cases'])
        assert value['final_cleanup'] and not value.get('secondary_errors')
        assert all(r['cleanup_complete'] is True and r['supervisor_thread_stopped'] is True for r in value['final_cleanup'])
    return dict(path=name, sha256=digest(z.read(name)), protocol_sha256=digest(raw), cases=names, exact_source_match=True, cleanup_verified=True)

def main():
    assert git('rev-parse', 'HEAD').decode().strip() == SHA
    names = git('ls-tree', '-r', '--name-only', SHA, '--', 'src/djai', 'tests').decode().splitlines()
    src = [n for n in names if n.startswith('src/djai/') and n.endswith('.py')]
    tests = [n for n in names if n.startswith('tests/') and n.endswith('.py')]
    assert len(src) == 114 and len(tests) == 125
    sources = {n: digest(git('show', SHA+':'+n)) for n in src}
    drivers = {n: digest(git('show', SHA+':'+n)) for n in ['scripts/verify_native_mix.py', 'scripts/verify_autonomous_mix.py']}
    policy = decode(git('show', SHA+':development/merge-qualification-candidate/POLICY.json'))
    run = decode((HERE/'run.json').read_bytes())
    assert run['head_sha'] == SHA and run['id'] == RUN and run['run_attempt'] == 1 and run['event'] == 'workflow_dispatch' and run['path'] == '.github/workflows/verify.yml' and run['status'] == 'completed' and run['conclusion'] == 'success'
    jobs = decode((HERE/'jobs.json').read_bytes())
    assert jobs['total_count'] == len(jobs['jobs']) == 7
    assert {j['name'] for j in jobs['jobs']} == set(JOBS)|{'Unfinished staged software (manual)', 'Development container smoke check (manual)'}
    checks = []
    for j in jobs['jobs']:
        assert j['head_sha'] == SHA and j['status'] == 'completed'
        assert j['conclusion'] == ('success' if j['name'] in JOBS else 'skipped')
        if j['name'] in JOBS:
            for step in JOBS[j['name']]:
                found = [s for s in j['steps'] if s['name'] == step]
                assert len(found) == 1 and found[0]['status'] == 'completed' and found[0]['conclusion'] == 'success', step
            raw = api('check-runs/'+j['check_run_url'].rsplit('/',1)[-1]); checks.append(decode(raw))
            c=checks[-1]; assert c['head_sha']==SHA and c['name']==j['name'] and c['app']['id']==15368 and c['conclusion']=='success' and c['status']=='completed'
    check_payload=json.dumps(checks,indent=2).encode()+b'\n'
    if (HERE/'check-runs.json').exists():
        assert (HERE/'check-runs.json').read_bytes() == check_payload
    else:
        with (HERE/'check-runs.json').open('xb') as f:f.write(check_payload)
    artifacts = decode((HERE/'artifacts.json').read_bytes())['artifacts']
    report = {}
    for a in artifacts:
        raw=(HERE/(a['name']+'.zip')).read_bytes(); assert a['digest']=='sha256:'+digest(raw)
        with zipfile.ZipFile(HERE/(a['name']+'.zip')) as z:
            files=z.infolist(); assert len(files)<=20000 and sum(r.file_size for r in files)<=256*1024**2
            names=[r.filename for r in files]; assert len(names)==len(set(names))
            for r in files:
                n=r.filename; assert not n.startswith(('/', '\\')) and ':' not in n and '..' not in pathlib.PurePosixPath(n.replace('\\','/')).parts and not r.flag_bits&1 and r.file_size<=32*1024**2
            inp=decode(z.read(unique(names,'selected-inputs.json')))
            assert inp['schema']=='selected-verification-input-authority-v1' and inp['repository']==REPO and inp['head_sha']==SHA and inp['run_id']==RUN and inp['run_attempt']==1 and inp['event']=='workflow_dispatch' and inp['inputs']==FLAGS and all(isinstance(v,bool) for v in inp['inputs'].values())
            item=dict(id=a['id'],bytes=len(raw),sha256=digest(raw),member_count=len(files),expanded_bytes=sum(r.file_size for r in files),inputs_verified=True)
            name=a['name']
            if name.startswith('base-verification'):
                item['tests'],_=xml(z.read(unique(names,'base-tests.xml')),1573,policy['base_excluded_skips'],EFFECTS)
                item['native']=pipeline(z,sources,drivers)
                item['native_guard']=guard(z,'scripts/verify_native_mix.py',sources)
                if 'ubuntu' in name:item['public']=pipeline(z,sources,drivers,True)
            elif name=='repair-candidate-verification':
                item['tests'],_=xml(z.read(unique(names,'candidate-tests.xml')),1464,policy['candidate_excluded_skips'])
                item['direct'],_=xml(z.read(unique(names,'direct-publication-tests.xml')),16)
                item['intentional_red'],_=xml(z.read(unique(names,'receipt-portability-original.xml')),4,intentional=True)
                item['direct_guard']=guard(z,'test_publication_contract.py',sources)
            elif name=='connected-candidate-verification':
                item['tests'],ids=xml(z.read(unique(names,'connected-candidate-tests.xml')),128)
                assert set(ids)=={(r['classname'],r['name']) for r in policy['connected_case_identities']}
                item['guard']=guard(z,'connected-candidate-tests.xml',sources)
            else:
                assert name=='cpu-torch-verification'
                item['tests'],_=xml(z.read(unique(names,'torch-tests.xml')),41,policy['cpu_excluded_skips'],CPU)
            report[name]=item
    assert decode(api('actions/runs/'+str(RUN))) == run
    for a in artifacts:
        d=decode(api('actions/artifacts/'+str(a['id'])))
        assert d['digest']==a['digest'] and not d['expired'] and d['workflow_run']['head_sha']==SHA and d['workflow_run']['id']==RUN
    result=dict(status='independent_selected_metadata_review_clear',head_sha=SHA,run_id=RUN,attempt=1,source_count=114,test_count=125,artifacts=report,excluded_jobs=['Development container smoke check (manual)','Unfinished staged software (manual)'],limitations=['Software and synthetic customer-path scope only; no musical accuracy or artistic qualification.','Declared model/checkpoint and owned annotation skips remain excluded.','No live qualifier invocation or merge performed by this review.'])
    payload=json.dumps(result,indent=2).encode()+b'\n'
    with (HERE/'INDEPENDENT-REVIEW.json').open('xb') as f:f.write(payload)
    print(json.dumps({'status':result['status'],'review_bytes':len(payload),'review_sha256':digest(payload),'counts':{n:r['tests'] for n,r in report.items()}}))

if __name__ == '__main__':
    main()
