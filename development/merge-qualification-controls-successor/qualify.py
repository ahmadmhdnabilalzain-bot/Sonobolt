"""Fail-closed, read-only qualification of one exact selected GitHub CI run.

No dispatch, merge, status update, project import or numerical work. Only the
qualification workflow's actual successful job may provide the required check.
"""
import argparse
from datetime import datetime
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPO = 'ahmadmhdnabilalzain-bot/djai-engine'
APP_ID = 15368
MAX_JSON = 8 * 1024**2
MAX_ZIP = 128 * 1024**2
MAX_EXPANDED = 256 * 1024**2
LIMITS = {'process_tree_mib': 3072, 'available_floor_mib': 256,
          'deadline_seconds': 600, 'minimum_launch_mib': 1536}
FLAGS = {'check_candidates': True, 'check_native': True,
         'check_public_path': True, 'check_torch': True, 'check_effects': True,
         'check_staged': False, 'check_container': False}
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
        'Prepare pinned source-only architecture comparison',
        'Verify the explicitly excluded CPU software cases']),
}
EXCLUDED_JOBS = {'Unfinished staged software (manual)', 'Development container smoke check (manual)'}
EFFECTS = {'test_real_ffmpeg_echo_retains_measured_tail_and_source_identity',
           'test_real_ffmpeg_cut_ramp_executes_declared_stereo_exchange',
           'test_real_ffmpeg_scratch_is_ducked_and_bound_to_prepared_source_controls'}
CPU_REQUIRED = {'test_synthetic_source_operation_parity_and_unused_bias',
                'test_restricted_loader_rejects_unexpected_global',
                'test_voice_probe_accepts_same_native_clock_and_retains_canonical_geometry',
                'test_voice_probe_keeps_original20ms_canonical_bound',
                'test_voice_worker_consumes_shared_clock_once_and_retains_original_evidence',
                'test_restricted_loading_has_no_unsafe_fallback',
                'test_restricted_loading_rejects_nonfinite_tensor'}
NATIVE_CASES = {'files_duration_generate_export', 'unresolved_instruction',
                'cancel_observed_analysis', 'generate_after_verified_cancellation'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def decode(raw):
    require(len(raw) <= MAX_JSON, 'Metadata exceeds bounded JSON budget.')
    def bad_constant(value):
        raise ValueError('Nonfinite JSON is not admitted.')
    return json.loads(raw, parse_constant=bad_constant)


def complete(row):
    return row.get('status') == 'completed' and row.get('conclusion') == 'success'


def source_name(name):
    name = name.replace('\\', '/')
    require('/src/djai/' in name, 'Source authority path is not a production source.')
    return 'src/djai/' + name.split('/src/djai/', 1)[1]


def source_authorities(rows, *, script=None):
    normalized = {}
    for name, value in rows.items():
        spelling = name.replace('\\', '/')
        if '/src/djai/' in spelling:
            key = source_name(spelling)
        else:
            require(script is not None and spelling.endswith('/' + script),
                    'Code inventory contains an undeclared non-production authority.')
            key = script
        require(key not in normalized and re.fullmatch('[0-9a-f]{64}', value) is not None,
                'Code inventory contains duplicate or invalid authorities.')
        normalized[key] = value
    return normalized


def sources_from_git(expected_sha):
    require(re.fullmatch('[0-9a-f]{40}', expected_sha) is not None, 'Exact commit SHA required.')
    def git(*args):
        result = subprocess.run(['git', *args], cwd=ROOT, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=60, check=False)
        require(result.returncode == 0, 'Read-only committed source inspection failed.')
        require(len(result.stdout) <= MAX_JSON, 'Committed metadata exceeds bounded budget.')
        return result.stdout
    require(git('rev-parse', 'HEAD').decode().strip() == expected_sha, 'Qualification checkout SHA differs.')
    names = git('ls-tree', '-r', '--name-only', '-z', expected_sha, '--', 'src/djai', 'tests').decode().split('\0')
    source = sorted(n for n in names if n.startswith('src/djai/') and n.endswith('.py'))
    tests = sorted(n for n in names if n.startswith('tests/') and n.endswith('.py'))
    require(len(source) == 114 and len(tests) == 125, 'Reviewed current114/125 source epoch differs.')
    hashes = {}
    drivers = ['scripts/verify_native_mix.py', 'scripts/verify_autonomous_mix.py']
    for name in [*source, *tests, *drivers, '.github/workflows/verify.yml',
                 '.github/workflows/qualify-integration.yml',
                 'development/merge-qualification-candidate/qualify.py',
                 'development/merge-qualification-candidate/POLICY.json']:
        committed = git('show', expected_sha + ':' + name)
        require((ROOT / name).read_bytes() == committed, 'Working authority differs from commit: ' + name)
        if name in source or name in drivers:
            hashes[name] = digest(committed)
    return hashes


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GitHub:
    def __init__(self, token):
        require(bool(token), 'Read-only GitHub token is unavailable.')
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, url, maximum, *, api=True):
        headers = {'User-Agent': 'djai-exact-qualification', 'Accept': 'application/vnd.github+json'}
        if api:
            require(urllib.parse.urlsplit(url).netloc == 'api.github.com', 'Token destination differs.')
            headers.update(Authorization='Bearer ' + self.token, **{'X-GitHub-Api-Version': '2022-11-28'})
        try:
            with self.opener.open(urllib.request.Request(url, headers=headers), timeout=60) as response:
                raw = response.read(maximum + 1)
        except urllib.error.HTTPError as error:
            if api and error.code in (301, 302, 303, 307, 308):
                location = error.headers.get('Location', '')
                target = urllib.parse.urlsplit(location)
                # Signed artifact URL receives no GitHub token or API headers.
                host = target.hostname or ''
                require(target.scheme == 'https' and target.username is None and target.password is None
                        and (host.endswith('.blob.core.windows.net')
                             or host.endswith('.githubusercontent.com')),
                        'Artifact redirect is outside the trusted download hosts.')
                return self.request(location, maximum, api=False)
            raise ValueError('GitHub read-only request failed with HTTP ' + str(error.code)) from None
        except urllib.error.URLError:
            raise ValueError('GitHub read-only request failed.') from None
        require(len(raw) <= maximum, 'Downloaded metadata exceeds bounded budget.')
        return raw

    def json(self, suffix):
        return decode(self.request('https://api.github.com/repos/' + REPO + '/' + suffix, MAX_JSON))

    def artifact(self, artifact_id):
        require(isinstance(artifact_id, int) and artifact_id > 0, 'Invalid artifact ID.')
        return self.request('https://api.github.com/repos/' + REPO + '/actions/artifacts/'
                            + str(artifact_id) + '/zip', MAX_ZIP)


def unpack(raw, metadata):
    require(0 < len(raw) <= MAX_ZIP and metadata.get('digest') == 'sha256:' + digest(raw),
            'Original API artifact digest differs from downloaded ZIP.')
    members = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows = archive.infolist()
        require(len(rows) <= 20000 and sum(r.file_size for r in rows) <= MAX_EXPANDED,
                'Expanded artifact exceeds bounded budget.')
        for row in rows:
            name = row.filename.replace('\\', '/')
            path = PurePosixPath(name)
            require(not path.is_absolute() and '..' not in path.parts and ':' not in name
                    and not (row.flag_bits & 1) and row.file_size <= 32 * 1024**2,
                    'Unsafe or oversized artifact member.')
            require(name not in members, 'Duplicate normalized artifact member.')
            if not row.is_dir():
                members[name] = archive.read(row)
    return members


def unique(members, leaf):
    choices = [(n, raw) for n, raw in members.items() if n.rsplit('/', 1)[-1] == leaf]
    require(len(choices) == 1, 'Missing or ambiguous artifact leaf: ' + leaf)
    return choices[0][1]


def step_checks(job, required):
    for name in ['Capture selected verification input authority', *required]:
        found = [r for r in job['steps'] if r['name'] == name]
        require(len(found) == 1 and complete(found[0]), 'Required step failed or did not execute: ' + name)
        row = found[0]
        require(row.get('started_at') and row.get('completed_at'), 'Required step timestamps are missing.')
        start = datetime.fromisoformat(row['started_at'].replace('Z', '+00:00'))
        end = datetime.fromisoformat(row['completed_at'].replace('Z', '+00:00'))
        require(end >= start, 'Required step timestamps are invalid.')


def input_checks(members, run):
    raw = unique(members, 'selected-inputs.json')
    value = decode(raw)
    inputs = value.get('inputs')
    require(isinstance(inputs, dict) and set(inputs) == set(FLAGS)
            and all(isinstance(v, bool) for v in inputs.values())
            and value.get('schema') == 'selected-verification-input-authority-v1'
            and value.get('repository') == REPO and value.get('event') == 'workflow_dispatch'
            and value.get('run_id') == run['id'] and value.get('run_attempt') == run['run_attempt']
            and value.get('head_sha') == run['head_sha'] and inputs == FLAGS,
            'Original selected input receipt is missing or differs from required execution flags.')
    return digest(raw)


def cases(raw):
    require(len(raw) <= 32 * 1024**2 and b'<!DOCTYPE' not in raw.upper() and b'<!ENTITY' not in raw.upper(),
            'JUnit exceeds bounds or contains declarations.')
    rows = list(ET.fromstring(raw).iter('testcase'))
    require(rows, 'JUnit contains no cases.')
    keys = [(r.attrib.get('classname'), r.attrib.get('name')) for r in rows]
    require(len(set(keys)) == len(keys), 'JUnit contains duplicate case identities.')
    return rows


def junit(raw, *, required=(), exclusions=None, expected_count=None):
    rows = cases(raw)
    require(expected_count is None or len(rows) == expected_count, 'Selected JUnit case count differs.')
    require(not any(r.find('failure') is not None or r.find('error') is not None for r in rows),
            'Selected JUnit contains actual failures or errors.')
    skipped = []
    for row in rows:
        skip = row.find('skipped')
        if skip is not None:
            name, message = row.attrib['name'], skip.attrib.get('message')
            require(exclusions is not None and name in exclusions and message in exclusions[name],
                    'Selected case has an undeclared skip: ' + name)
            skipped.append({'name': name, 'reason': message, 'qualification': 'excluded_not_pass'})
    for name in required:
        found = [r for r in rows if r.attrib.get('name') == name]
        require(len(found) == 1 and found[0].find('skipped') is None, 'Required case did not PASS: ' + name)
    return {'collected': len(rows), 'passed': len(rows) - len(skipped),
            'excluded_skips': skipped, 'xml_sha256': digest(raw)}


def guard_checks(members, sources, marker):
    found = []
    for name, raw in members.items():
        if '.runtime/verification/guarded-' not in name or not name.endswith('/result.json'):
            continue
        value = decode(raw)
        command = value.get('command', [])
        if any(marker in part.replace('\\', '/') for part in command):
            found.append((name, raw, value))
    require(len(found) == 1, 'Missing or ambiguous authentic guard for ' + marker)
    name, raw, value = found[0]
    folder = name.rsplit('/', 1)[0]
    command = value.get('command', [])
    require(isinstance(command, list) and all(isinstance(p, str) for p in command), 'Guard command is invalid.')
    if marker == 'scripts/verify_native_mix.py':
        require(len(command) == 3 and command[1:] == ['scripts/verify_native_mix.py', '--run'],
                'Native guard did not invoke the exact customer script.')
    elif marker == 'connected-candidate-tests.xml':
        require('current_admission_plugin' in command and '-p' in command
                and command.index('current_admission_plugin') == command.index('-p') + 1,
                'Current-source connected fixture plugin was not actually selected.')
    elif marker == 'test_publication_contract.py':
        require('-s' in command and 'development/spleeter-direct-diagnostic-candidate/test_stdout_authority.py' in command,
                'Direct publication guard did not exercise original stdout authority.')
    require(value.get('status') == 'complete' and value.get('returncode') == 0
            and value.get('source_inventory_unchanged') is True and value.get('limits') == LIMITS,
            'Original required guard is not complete with unchanged source and limits.')
    production = {n: h for n, h in sources.items() if n.startswith('src/djai/')}
    require(source_authorities(value['source_hashes_at_launch']) == production,
            'Guard source authority differs from the exact commit.')
    for role in ('stdout', 'stderr'):
        require(folder + '/' + role + '.txt' in members
                and digest(members[folder + '/' + role + '.txt']) == value.get(role + '_sha256'),
                'Original guarded stream does not match its retained digest.')
    require(finite(value.get('elapsed_seconds')) and 0 < value['elapsed_seconds'] <= 600
            and finite(value.get('peak_process_tree_rss_mib')) and 0 <= value['peak_process_tree_rss_mib'] <= 3072
            and finite(value.get('minimum_sampled_available_memory_mib'))
            and value['minimum_sampled_available_memory_mib'] >= 256,
            'Actual guard resource observations exceed the original envelope.')
    return {'path': name, 'sha256': digest(raw), 'command': value['command']}


def pipeline_checks(members, sources, *, public=False):
    prefix = 'benchmarks/autonomous-mix/' if public else 'benchmarks/native-mix/'
    leaf = '/results.json' if public else '/result.json'
    choices = []
    for name, raw in members.items():
        if prefix in name and name.endswith(leaf):
            value = decode(raw)
            if isinstance(value, dict) and 'protocol_sha256' in value and 'cases' in value:
                choices.append((name, raw, value))
    require(len(choices) == 1, 'Missing or ambiguous actual native/public terminal receipt.')
    name, raw, value = choices[0]
    require(value.get('status') == 'complete' and value.get('frozen_inputs_unchanged') is True,
            'Actual customer-path terminal receipt is not complete and unchanged.')
    folder = name.rsplit('/', 1)[0]
    protocol_raw = members[folder + '/protocol.json']
    require(digest(protocol_raw) == value['protocol_sha256'], 'Original customer protocol bytes differ.')
    protocol = decode(protocol_raw)
    script = 'scripts/verify_autonomous_mix.py' if public else 'scripts/verify_native_mix.py'
    expected = {n: h for n, h in sources.items() if n.startswith('src/djai/') or n == script}
    require(source_authorities(protocol['code_hashes'], script=script) == expected
            and protocol.get('archived_code_hashes', protocol['code_hashes']) == protocol['code_hashes'],
            'Customer-path source hashes differ from the exact commit.')
    names = [r['case'] for r in value['cases']]
    require(len(names) == len(set(names)), 'Customer cases contain duplicates.')
    if public:
        require(set(names) == {'2-source', '3-source', '20-source'}
                and all(r.get('status') == r.get('validation_status') == 'complete' for r in value['cases'])
                and value.get('cleanup', {}).get('cleanup_complete') is True
                and value.get('cleanup', {}).get('remaining_observed_pids') == []
                and value.get('cleanup', {}).get('errors') == []
                and protocol.get('archived_code_hashes') == protocol['code_hashes']
                and protocol['limits'] == {'timeout_seconds': 600, 'process_tree_rss_mib': 3072,
                                           'available_floor_mib': 256}, 'Actual public 2/3/20 or cleanup scope incomplete.')
        summary_raw = members[folder + '/worker-results.json']
        require(digest(summary_raw) == value.get('worker_results_sha256'), 'Original public worker summary differs.')
    else:
        require(set(names) == NATIVE_CASES and all(r.get('status') == 'complete' for r in value['cases'])
                and value.get('final_cleanup') and not value.get('secondary_errors')
                and all(r.get('cleanup_complete') is True and r.get('supervisor_thread_stopped') is True
                        for r in value['final_cleanup']), 'Actual native lifecycle/cleanup scope incomplete.')
    return {'path': name, 'sha256': digest(raw), 'cases': names, 'source_matches': True}


def qualify(api, run_id, expected_sha, sources, policy):
    run = api.json('actions/runs/' + str(run_id))
    require(run.get('id') == run_id and run.get('head_sha') == expected_sha
            and run.get('event') == 'workflow_dispatch' and run.get('path') == '.github/workflows/verify.yml'
            and run.get('repository', {}).get('full_name') == REPO and complete(run),
            'Verification run is not the exact completed selected source/workflow.')
    job_page = api.json('actions/runs/' + str(run_id) + '/attempts/' + str(run['run_attempt']) + '/jobs?per_page=100')
    jobs = job_page['jobs']
    require(job_page['total_count'] == len(jobs) == 7 and len({r['name'] for r in jobs}) == 7
            and {r['name'] for r in jobs} == set(JOBS) | EXCLUDED_JOBS, 'Verification job membership differs.')
    for job in jobs:
        require(job.get('head_sha') == expected_sha, 'Job belongs to another commit.')
        if job['name'] in EXCLUDED_JOBS:
            require(job.get('status') == 'completed' and job.get('conclusion') == 'skipped',
                    'Staged/container scope is outside this fixed qualification policy.')
        else:
            require(complete(job), 'Required verification job failed or skipped: ' + job['name'])
            step_checks(job, JOBS[job['name']][1])
            check_id = int(job['check_run_url'].rsplit('/', 1)[-1])
            check = api.json('check-runs/' + str(check_id))
            require(check.get('head_sha') == expected_sha and check.get('name') == job['name']
                    and check.get('app', {}).get('id') == APP_ID and complete(check),
                    'Required job check is not the actual expected GitHub Actions check.')
    page = api.json('actions/runs/' + str(run_id) + '/artifacts?per_page=100')
    require(page['total_count'] == len(page['artifacts']), 'Artifact list was truncated.')
    report = {}
    for name, (artifact_name, _) in JOBS.items():
        found = [r for r in page['artifacts'] if r['name'] == artifact_name]
        require(len(found) == 1, 'Missing or ambiguous original job artifact: ' + artifact_name)
        artifact = found[0]
        require(artifact.get('expired') is False and 0 < artifact['size_in_bytes'] <= MAX_ZIP
                and artifact.get('workflow_run', {}).get('id') == run_id
                and artifact['workflow_run'].get('head_sha') == expected_sha,
                'Original artifact run/commit association differs.')
        members = unpack(api.artifact(artifact['id']), artifact)
        item = {'artifact_id': artifact['id'], 'artifact_digest': artifact['digest'],
                'inputs_sha256': input_checks(members, run)}
        if name.startswith('Base software'):
            item['tests'] = junit(unique(members, 'base-tests.xml'), required=EFFECTS,
                                  exclusions=policy['base_excluded_skips'],
                                  expected_count=policy['case_counts']['base'])
            item['native'] = pipeline_checks(members, sources)
            item['native_guard'] = guard_checks(members, sources, 'scripts/verify_native_mix.py')
            if 'ubuntu' in name:
                item['public'] = pipeline_checks(members, sources, public=True)
        elif name == 'Repair candidates (manual)':
            item['tests'] = junit(unique(members, 'candidate-tests.xml'),
                                  exclusions=policy['candidate_excluded_skips'],
                                  expected_count=policy['case_counts']['candidates'])
            item['direct'] = junit(unique(members, 'direct-publication-tests.xml'), expected_count=16)
            item['direct_guard'] = guard_checks(members, sources, 'test_publication_contract.py')
            red = cases(unique(members, 'receipt-portability-original.xml'))
            require(len(red) == 4 and sum(r.find('failure') is not None for r in red) == 3
                    and not any(r.find('error') is not None or r.find('skipped') is not None for r in red),
                    'Historical deliberate RED reproduction differs from its declared 3/1 control.')
            item['intentional_red'] = {'failed': 3, 'passed': 1, 'qualification': 'reproduction_only'}
        elif name.startswith('Connected transport'):
            xml = unique(members, 'connected-candidate-tests.xml')
            actual_cases = {(r.attrib.get('classname'), r.attrib.get('name')) for r in cases(xml)}
            expected_cases = {(r['classname'], r['name']) for r in policy['connected_case_identities']}
            require(len(expected_cases) == 128 and actual_cases == expected_cases,
                    'Connected case identities differ from the fixed128 selection.')
            item['tests'] = junit(xml, expected_count=128)
            item['guard'] = guard_checks(members, sources, 'connected-candidate-tests.xml')
        else:
            item['tests'] = junit(unique(members, 'torch-tests.xml'), required=CPU_REQUIRED,
                                  exclusions=policy['cpu_excluded_skips'], expected_count=41)
        report[name] = item
    # Recheck current run/attempt and original artifact metadata after reads.
    require(api.json('actions/runs/' + str(run_id)) == run, 'Original run metadata changed during qualification.')
    for item in report.values():
        meta = api.json('actions/artifacts/' + str(item['artifact_id']))
        require(meta.get('expired') is False and meta.get('digest') == item['artifact_digest']
                and meta.get('workflow_run', {}).get('id') == run_id
                and meta['workflow_run'].get('head_sha') == expected_sha, 'Original artifact changed during qualification.')
    return {'status': 'exact_selected_software_integration_verified', 'head_sha': expected_sha,
            'verification_run_id': run_id, 'verification_attempt': run['run_attempt'], 'jobs': report,
            'excluded_jobs_not_qualified': sorted(EXCLUDED_JOBS),
            'claims_excluded': ['Music accuracy, artistic quality and installed-model asset skips.',
                                'External annotation cases, staged/container and unselected optional models.']}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--verification-run-id', type=int, required=True)
    ap.add_argument('--expected-sha', required=True)
    ap.add_argument('--qualification-sha', required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    require(args.verification_run_id > 0 and args.expected_sha == args.qualification_sha,
            'Qualification workflow SHA must equal the exact requested verification SHA.')
    record = {'schema': 'exact-selected-software-merge-qualification-v1', 'status': 'unqualified',
              'expected_sha': args.expected_sha, 'verification_run_id': args.verification_run_id,
              'merge_performed': False, 'dispatch_performed': False}
    try:
        sources = sources_from_git(args.expected_sha)
        policy_raw = (HERE / 'POLICY.json').read_bytes()
        policy = decode(policy_raw)
        record['qualification'] = qualify(GitHub(os.environ.get('GITHUB_TOKEN')), args.verification_run_id,
                                          args.expected_sha, sources, policy)
        require(sources_from_git(args.expected_sha) == sources and (HERE / 'POLICY.json').read_bytes() == policy_raw,
                'Qualification source or policy changed during verification.')
        record['status'] = 'verified_selected_software_scope'
    except Exception as error:
        # Never emit token, signed download URL, arbitrary server response or traceback.
        record['error'] = {'type': type(error).__name__,
                           'message': str(error) if isinstance(error, ValueError) else 'Qualification failed.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as stream:
        stream.write((json.dumps(record, indent=2, allow_nan=False) + '\n').encode())
    print(json.dumps({'status': record['status'], 'expected_sha': args.expected_sha}))
    return 0 if record['status'] == 'verified_selected_software_scope' else 1


if __name__ == '__main__':
    sys.exit(main())
