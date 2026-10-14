"""Read-only exact-SHA CI/evidence verifier. Never dispatches, merges or tests."""
import argparse
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SHA = '244e6a230a08e81bb8258d24f2c6fea733f8d1cc'
BASE = '524b1deeddbe176b20a175de13b7d55ca4b92c51'
REPO = 'ahmadmhdnabilalzain-bot/djai-engine'
PINS = 'evidence/cloud/2026-10-09/post524b1de/hdemucs-admission-integrated-gates/local-source-pins.json'
PINS_SHA = '5794857d85c19f57ef0c602822120b7237b5cdda4e38d1451d947c9b2d3cde7a'
GUARD = 'evidence/cloud/2026-10-09/post524b1de/hdemucs-admission-integrated-gates/full-result.json'
GUARD_SHA = 'a5b7e5c1013672c1846b11171fd961ebd99b4bc269aaf98a9b525b09cf86ae4a'
WORKFLOW_SHA = 'd4055f72ab0d89a7422cf415bbdb5119e08b7c67769adfc551ad98b1fbc38944'
JOBS = {
    'Base software (ubuntu-24.04)': ('base-verification-ubuntu-24.04', [
        'Base dependency test gate', 'Hidden native customer flow (Linux)',
        'Actual synthetic public request path (Linux)']),
    'Base software (windows-2022)': ('base-verification-windows-2022', [
        'Base dependency test gate', 'Hidden native customer flow (Windows)']),
    'Repair candidates (manual)': ('repair-candidate-verification', [
        'Reproduce original receipt fixture failure', 'Verify repair candidates',
        'Verify direct publication and original stdout authority']),
    'Connected transport and timing candidates (manual)': ('connected-candidate-verification', [
        'Verify connected producer, line timing and launcher']),
    'CPU PyTorch software (manual)': ('cpu-torch-verification', [
        'Verify the explicitly excluded CPU software cases']),
}
EXCLUDED = {'Unfinished staged software (manual)', 'Development container smoke check (manual)'}
EFFECTS = {
    'test_real_ffmpeg_echo_retains_measured_tail_and_source_identity',
    'test_real_ffmpeg_cut_ramp_executes_declared_stereo_exchange',
    'test_real_ffmpeg_scratch_is_ducked_and_bound_to_prepared_source_controls',
}
NATIVE_CASES = {'files_duration_generate_export', 'unresolved_instruction',
                'cancel_observed_analysis', 'generate_after_verified_cancellation'}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def api(path):
    raw = subprocess.check_output(['gh', 'api', 'repos/' + REPO + '/' + path], cwd=ROOT)
    if len(raw) > 4 * 1024**2:
        raise ValueError('Unexpected API metadata size.')
    return json.loads(raw)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def short_source(name):
    name = name.replace('\\', '/')
    require('/src/djai/' in name, 'Original source hash path is invalid.')
    return 'src/djai/' + name.split('/src/djai/', 1)[1]


def source_gate():
    require(git('rev-parse', 'HEAD').decode().strip() == SHA, 'Working HEAD is not the exact proposed SHA.')
    pinraw, guardraw = git('show', SHA + ':' + PINS), git('show', SHA + ':' + GUARD)
    require(hashlib.sha256(pinraw).hexdigest() == PINS_SHA, 'Published243 capture changed.')
    require(hashlib.sha256(guardraw).hexdigest() == GUARD_SHA, 'Published full guard changed.')
    pins, guard = json.loads(pinraw), json.loads(guardraw)
    files = pins['files']
    src = sorted(n for n in files if n.startswith('src/djai/') and n.endswith('.py'))
    tests = sorted(n for n in files if n.startswith('tests/') and n.endswith('.py'))
    require((len(files), len(src), len(tests)) == (243, 114, 124), 'Original source/test capture membership differs.')
    committed = git('ls-tree', '-r', '--name-only', '-z', SHA, '--', 'src/djai', 'tests').decode().split('\0')
    require(sorted(n for n in committed if n.startswith('src/djai/') and n.endswith('.py')) == src,
            'Commit source membership differs from captured114.')
    require(sorted(n for n in committed if n.startswith('tests/') and n.endswith('.py')) == tests,
            'Commit permanent test membership differs from captured124.')
    private = 'development/hdemucs-admission-integration-preparation/capture_integrated_admission.py'
    for name, expected in files.items():
        raw = (ROOT / name).read_bytes()
        require((len(raw), hashlib.sha256(raw).hexdigest()) == (expected['bytes'], expected['sha256']),
                'Working captured file changed: ' + name)
        if name != private:
            require(git('show', SHA + ':' + name) == raw, 'Commit differs from captured file: ' + name)
    require(guard['status'] == 'complete' and guard['returncode'] == 0
            and guard['source_inventory_unchanged'] is True, 'Original full guard did not complete unchanged.')
    hashes = {short_source(n): value for n, value in guard['source_hashes_at_launch'].items()}
    require(hashes == {n: files[n]['sha256'] for n in src}, 'Raw full guard source114 differs from commit.')
    workflow = git('show', SHA + ':.github/workflows/verify.yml')
    require(hashlib.sha256(workflow).hexdigest() == WORKFLOW_SHA, 'Exact workflow changed.')
    changed = git('diff', '--name-only', BASE, SHA, '--', 'src/djai').decode().splitlines()
    require(sorted(changed) == sorted('src/djai/' + n + '.py' for n in
            ('automatic_analysis', 'mix_job', 'set_planner', 'word_execution')), 'Main-to-PR source delta expanded.')
    for name in src:
        if name not in changed:
            require(git('show', BASE + ':' + name) == git('show', SHA + ':' + name),
                    'Unchanged main source drifted: ' + name)
    return {'commit': SHA, 'base': BASE, 'captured_working_files': 243,
            'published_capture_members': 242, 'private_capture_helper_not_promoted': private,
            'source_count': 114, 'test_count': 124, 'full_guard_source114_matches': True,
            'unchanged_main_sources': 110, 'workflow_sha256': WORKFLOW_SHA}


def completed(row):
    return row.get('status') == 'completed' and row.get('conclusion') == 'success'


def step_gate(job, names):
    for name in names:
        found = [s for s in job['steps'] if s['name'] == name]
        require(len(found) == 1 and completed(found[0]), 'Required step did not execute successfully: ' + name)
        step = found[0]
        require(step.get('started_at') and step.get('completed_at')
                and datetime.fromisoformat(step['completed_at'].replace('Z', '+00:00')) >=
                    datetime.fromisoformat(step['started_at'].replace('Z', '+00:00')),
                'Required step execution timestamps missing: ' + name)


def artifact_bytes(artifact):
    require(not artifact['expired'] and 0 < artifact['size_in_bytes'] <= 128 * 1024**2,
            'Artifact expired or exceeds bounded metadata budget.')
    process = subprocess.Popen(['gh', 'api', 'repos/' + REPO + '/actions/artifacts/' +
        str(artifact['id']) + '/zip'], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    parts, count = [], 0
    try:
        while True:
            chunk = process.stdout.read(1024**2)
            if not chunk:
                break
            count += len(chunk)
            if count > 128 * 1024**2:
                process.kill()
                raise ValueError('Downloaded artifact exceeds128MiB.')
            parts.append(chunk)
        error = process.stderr.read(1024**2)
        require(process.wait() == 0, 'Artifact download failed: ' + error.decode(errors='replace')[:500])
    finally:
        process.stdout.close(); process.stderr.close()
    raw = b''.join(parts)
    digest = artifact.get('digest')
    require(isinstance(digest, str) and digest == 'sha256:' + hashlib.sha256(raw).hexdigest(),
            'Original API artifact digest is absent or differs from downloaded archive.')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(sum(r.file_size for r in archive.infolist()) <= 256 * 1024**2,
                'Expanded artifact exceeds metadata budget.')
        require(all(not r.filename.startswith('/') and '..' not in Path(r.filename).parts
                    and r.file_size <= 32 * 1024**2 for r in archive.infolist()), 'Invalid artifact member.')
        return {r.filename.replace('\\', '/'): archive.read(r) for r in archive.infolist() if not r.is_dir()}


def unique_member(members, suffix):
    # upload-artifact strips the common directory when only verification/ is
    # uploaded (Torch); other jobs have repository-root paths. Require the
    # unique exact basename in either documented layout.
    leaf = suffix.rsplit('/', 1)[-1]
    rows = [b for name, b in members.items() if name.rsplit('/', 1)[-1] == leaf]
    require(len(rows) == 1, 'Expected one artifact member: ' + suffix)
    return rows[0]


def junit(raw, *, required=(), allow_skips=()):
    cases = list(ET.fromstring(raw).iter('testcase'))
    require(bool(cases), 'JUnit contains no executed cases.')
    require(not any(c.find('failure') is not None or c.find('error') is not None for c in cases),
            'JUnit contains actual failures or errors.')
    skipped = [c.attrib['name'] for c in cases if c.find('skipped') is not None]
    require(set(skipped) <= set(allow_skips), 'Selected JUnit scope contains unqualified skips: ' + str(skipped))
    for name in required:
        selected = [c for c in cases if c.attrib.get('name') == name]
        require(len(selected) == 1 and selected[0].find('skipped') is None,
                'Required case did not PASS: ' + name)
    return {'collected': len(cases), 'passed': len(cases)-len(skipped), 'skipped': skipped,
            'xml_sha256': hashlib.sha256(raw).hexdigest()}


def pipeline_records(members, source_hashes, *, public=False):
    suffix = 'results.json' if public else 'result.json'
    prefix = 'benchmarks/autonomous-mix/' if public else 'benchmarks/native-mix/'
    rows = [(n, json.loads(raw)) for n, raw in members.items() if prefix in n and n.endswith('/' + suffix)]
    rows = [(n, v) for n, v in rows if isinstance(v, dict) and 'protocol_sha256' in v and 'cases' in v]
    require(len(rows) == 1, 'Missing or ambiguous actual native/public terminal receipt.')
    name, result = rows[0]
    require(result.get('status') == 'complete' and result.get('frozen_inputs_unchanged') is True,
            'Native/public terminal receipt is not complete with unchanged inputs.')
    protocol_raw = members[name.rsplit('/', 1)[0] + '/protocol.json']
    require(hashlib.sha256(protocol_raw).hexdigest() == result['protocol_sha256'], 'Native/public protocol bytes changed.')
    protocol = json.loads(protocol_raw)
    actual_hashes = {short_source(n): value for n, value in protocol['code_hashes'].items()}
    require(actual_hashes == source_hashes, 'Actual native/public source114 differs from proposed commit.')
    if public:
        require({r['case'] for r in result['cases']} == {'2-source', '3-source', '20-source'},
                'Public scope omitted a required source count.')
        require(all(r['status'] == r['validation_status'] == 'complete' for r in result['cases']),
                'Public source-count case did not complete.')
        require(result['cleanup']['cleanup_complete'] is True, 'Public cleanup incomplete.')
    else:
        require({r['case'] for r in result['cases']} == NATIVE_CASES
                and all(r['status'] == 'complete' for r in result['cases']), 'Native lifecycle case missing or incomplete.')
    return {'path': name, 'cases': [r['case'] for r in result['cases']],
            'receipt_sha256': hashlib.sha256(members[name]).hexdigest(), 'actual_source114_matches': True}


def manual_gate(run_id, sources):
    run = api('actions/runs/' + str(run_id))
    require(run['head_sha'] == SHA and run['event'] == 'workflow_dispatch'
            and run['path'] == '.github/workflows/verify.yml' and completed(run),
            'Selected manual run is not a complete success for the exact commit/workflow.')
    jobs = api('actions/runs/' + str(run_id) + '/attempts/' + str(run['run_attempt']) + '/jobs?per_page=100')['jobs']
    names = [r['name'] for r in jobs]
    require(set(names) == set(JOBS) | EXCLUDED and len(names) == 7, 'Required job membership changed.')
    for job in jobs:
        require(job.get('head_sha') == SHA, 'Job source association changed.')
        if job['name'] in EXCLUDED:
            require(job['status'] == 'completed' and job['conclusion'] == 'skipped',
                    'Excluded staged/container scope ran; this verifier cannot qualify it.')
        else:
            require(completed(job), 'Required job failed or skipped: ' + job['name'])
            step_gate(job, JOBS[job['name']][1])
    artifacts = api('actions/runs/' + str(run_id) + '/artifacts?per_page=100')['artifacts']
    report = {}
    for job_name, (artifact_name, _) in JOBS.items():
        choices = [a for a in artifacts if a['name'] == artifact_name]
        require(len(choices) == 1, 'Missing/ambiguous original job artifact: ' + artifact_name)
        artifact = choices[0]
        require(artifact.get('workflow_run', {}).get('id') == run_id
                and artifact['workflow_run'].get('head_sha') == SHA, 'Artifact belongs to another commit/run.')
        members = artifact_bytes(artifact)
        if job_name.startswith('Base software'):
            allowed = ('test_indexed_decoder_matches_real_saved_activations',
                       'test_installed_original_checkpoint_loads_restricted_cpu')
            item = {'tests': junit(unique_member(members, 'verification/base-tests.xml'),
                required=EFFECTS, allow_skips=allowed), 'native': pipeline_records(members, sources)}
            if 'ubuntu' in job_name:
                item['public'] = pipeline_records(members, sources, public=True)
        elif job_name == 'Repair candidates (manual)':
            item = {'candidates': junit(unique_member(members, 'verification/candidate-tests.xml')),
                    'direct_publication': junit(unique_member(members, 'verification/direct-publication-tests.xml'))}
            red = list(ET.fromstring(unique_member(members, 'verification/receipt-portability-original.xml')).iter('testcase'))
            require(len(red) == 4 and sum(c.find('failure') is not None for c in red) == 3
                    and not any(c.find('error') is not None or c.find('skipped') is not None for c in red),
                    'Historical receipt RED reproduction differs from intended3fail1control.')
            item['intentional_receipt_red'] = {'failed': 3, 'passed': 1}
        elif job_name.startswith('Connected transport'):
            item = {'tests': junit(unique_member(members, 'verification/connected-candidate-tests.xml'))}
        else:
            item = {'tests': junit(unique_member(members, 'verification/torch-tests.xml'))}
        item['artifact_id'] = artifact['id']; item['artifact_digest'] = artifact['digest']
        report[job_name] = item
    return {'run_id': run_id, 'attempt': run['run_attempt'], 'url': run['html_url'], 'jobs': report,
            'excluded_unqualified_scopes': sorted(EXCLUDED)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', type=int)
    parser.add_argument('--automatic-run-id', type=int, action='append', default=[])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    record = {'schema': 'read-only-exact-production-pr-ci-review-v1', 'status': 'unqualified',
        'commit': SHA, 'merge_performed': False, 'dispatch_performed': False,
        'claims_excluded': ['Artistic/music accuracy, installed model quality, generated intro qualification.',
                            'Staged/container scopes and skipped cases do not gain acceptance.']}
    try:
        record['source'] = source_gate()
        pull = api('pulls/1')
        require(pull['head']['sha'] == SHA and pull['base']['sha'] == BASE and pull['state'] == 'open',
                'PR head/base/open association changed.')
        record['pull_request'] = {'url': pull['html_url'], 'draft': pull['draft'], 'head': SHA, 'base': BASE}
        automatic = []
        for run_id in args.automatic_run_id:
            run = api('actions/runs/' + str(run_id))
            require(run['head_sha'] == SHA and run['event'] in ('push', 'pull_request') and completed(run),
                    'Automatic exact-SHA run is incomplete or unsuccessful.')
            automatic.append({'id': run_id, 'event': run['event'], 'head_sha': SHA, 'conclusion': 'success'})
        record['automatic_runs'] = automatic
        if args.run_id is not None:
            pin = json.loads(git('show', SHA + ':' + PINS))
            hashes = {n: r['sha256'] for n, r in pin['files'].items() if n.startswith('src/djai/') and n.endswith('.py')}
            record['manual'] = manual_gate(args.run_id, hashes)
            require({r['event'] for r in automatic} == {'push', 'pull_request'},
                    'Both automatic push and PR exact-SHA successes must be supplied.')
            record['status'] = 'exact_commit_selected_ci_and_connected_gates_verified'
        else:
            record['status'] = 'exact_source_verified_selected_manual_ci_pending'
    except Exception as error:
        record['error'] = {'type': type(error).__name__, 'message': str(error)}
    require(args.output.parent.resolve() == Path(__file__).resolve().parent,
            'Own review packet is the only allowed result directory.')
    with args.output.open('xb') as stream:
        stream.write((json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + '\n').encode())
    print(json.dumps({'status': record['status'], 'error': record.get('error'), 'output': str(args.output)}))
    return 1 if 'error' in record else 0


if __name__ == '__main__':
    sys.exit(main())
