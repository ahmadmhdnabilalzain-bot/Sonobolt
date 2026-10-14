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
        'Base dependency test gate', 'Verify exact pYIN production connection', 'Verify exact automatic discovery retention', 'Hidden native customer flow (Linux)',
        'Actual synthetic public request path (Linux)']),
    'Base software (windows-2022)': ('base-verification-windows-2022', [
        'Base dependency test gate', 'Verify exact pYIN production connection', 'Verify exact automatic discovery retention', 'Hidden native customer flow (Windows)']),
    'Repair candidates (manual)': ('repair-candidate-verification', [
        'Reproduce original receipt fixture failure', 'Verify repair candidates',
        'Verify direct publication and original stdout authority',
        'Verify adjacent admission and qualification software controls',
        'Verify current pYIN CI admission software controls', 'Verify discovery gate software controls']),
    'Connected transport and timing candidates (manual)': ('connected-candidate-verification', [
        'Verify connected producer, line timing and launcher']),
    'CPU PyTorch software (manual)': ('cpu-torch-verification', [
        'Prepare pinned source-only architecture comparison',
        'Verify the explicitly excluded CPU software cases']),
}
EXCLUDED_JOBS = {'Unfinished staged software (manual)', 'Development container smoke check (manual)'}
ADJACENT_SCOPES = {'library_sixteen': 16, 'library_twenty': 1,
                   'process_six': 6, 'process_twenty': 1}
for _scope in ADJACENT_SCOPES:
    JOBS['Adjacent set (' + _scope + ')'] = ('adjacent-set-' + _scope, [
        'Admit exact adjacent scope and native backend',
        'Execute admitted adjacent scope under original guard',
        'Associate actual adjacent guard and exact cases'])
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
    require(len(source) == 128 and len(tests) == 127, 'Reviewed current128/127 source epoch differs.')
    hashes = {}
    drivers = ['scripts/verify_native_mix.py', 'scripts/verify_autonomous_mix.py']
    policy = decode((HERE / 'POLICY.json').read_bytes())
    pyin = policy.get('pyin_production', {})
    require(pyin.get('status') == 'reviewed_exact_current_source' and isinstance(pyin.get('test_files'), list)
            and isinstance(pyin.get('source_origin_reference'), dict)
            and isinstance(pyin.get('current_source_association_reference'), dict)
            and isinstance(pyin.get('setup_current_source_association_reference'), dict),
            'Final pYIN source/test association is not sealed.')
    software = policy.get('current_ci_software_controls', {})
    require(software.get('status') == 'reviewed_exact_current_source'
            and isinstance(software.get('test_files'), list)
            and isinstance(software.get('source_origin_reference'), dict),
            'Final current CI controls source association is not sealed.')
    fixtures = policy.get('current_fixture_source_admissions', {})
    fixture_paths = [
        'development/ci-arabic-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json',
        'development/ci-arabic-stems25-current-candidate/conftest.py',
        'development/ci-connected-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json',
        'development/ci-connected-stems25-current-candidate/current_admission_plugin.py',
        'development/ci-connected-stems25-current-candidate/current_fixture_admission.py',
        'development/ci-connected-stems25-current-candidate/publisher-reference-CURRENT-SOURCE-PINS.json',
        'development/ci-connected-stems25-current-candidate/transition-diagnostic-CURRENT-SOURCE-PINS.json',
        'development/ci-selector-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json',
        'development/ci-selector-stems25-current-candidate/conftest.py',
    ]
    require(set(fixtures) == {'status', 'references'}
            and fixtures.get('status') == 'reviewed_exact_current_source'
            and isinstance(fixtures.get('references'), list)
            and all(isinstance(row, dict) and set(row) == {'path', 'bytes', 'sha256'}
                    for row in fixtures['references'])
            and [row['path'] for row in fixtures['references']] == fixture_paths,
            'Exact current128 fixture publication is not sealed.')
    discovery = policy.get('automatic_discovery_production', {})
    require(discovery.get('status') == 'reviewed_exact_current_source'
            and discovery.get('expected_count') == 10 and discovery.get('skip_exclusions') == {}
            and isinstance(discovery.get('references'), list)
            and isinstance(discovery.get('template_reference'), dict),
            'Final current discovery source association is not sealed.')
    discovery_software = policy.get('automatic_discovery_ci_controls', {})
    require(discovery_software.get('status') == 'reviewed_exact_current_source'
            and isinstance(discovery_software.get('test_files'), list),
            'Discovery qualifier controls association is not sealed.')
    new_refs = (pyin['test_files'] + [pyin['source_origin_reference'], pyin['current_source_association_reference'],
                                       pyin['setup_current_source_association_reference']]
                + software['test_files'] + [software['source_origin_reference']]
                + fixtures['references'] + discovery['references'] + discovery_software['test_files'])
    new_paths = [row['path'] for row in new_refs]
    require(len(set(new_paths)) == len(new_paths), 'Duplicate pYIN committed authorities.')
    for row in new_refs:
        path = row['path']
        require(isinstance(path, str) and not PurePosixPath(path).is_absolute() and '..' not in PurePosixPath(path).parts
                and '\\' not in path, 'Unsafe pYIN committed authority.')
        body = git('show', expected_sha + ':' + path)
        require(len(body) == row['bytes'] and digest(body) == row['sha256']
                and (ROOT / path).read_bytes() == body, 'Current pYIN committed source/test association differs.')
    association = decode(git('show', expected_sha + ':' + pyin['current_source_association_reference']['path']))
    require(association.get('schema') == 'pyin-production-current-source-association-v1'
            and association.get('status') == 'reviewed_current_source_only'
            and association.get('source_origin_reference') == pyin['source_origin_reference']
            and association.get('pyin_control_files') == pyin['test_files']
            and association.get('setup_current_source_association_reference')
                == pyin['setup_current_source_association_reference']
            and association.get('historical_adjacent_manifest_reference') == policy['historical_adjacent_publication_manifest'],
            'Explicit current pYIN source association differs.')
    setup = decode(git('show', expected_sha + ':' + pyin['setup_current_source_association_reference']['path']))
    historical_origin = decode(git('show', expected_sha + ':' + pyin['source_origin_reference']['path']))
    setup_paths = {'development/pyin-production-integration-candidate/tests/conftest.py',
                   'development/pyin-production-integration-candidate/tests/test_pyin_implementation_closure.py'}
    setup_rows = {row['path']: row for row in pyin['test_files'] if row['path'] in setup_paths}
    require(setup.get('schema') == 'queue-current-pyin-canonical-admission-v1'
            and setup.get('status') == 'prospective_projected_epoch_not_installed'
            and setup.get('historical_private_origin') == pyin['source_origin_reference']
            and len(setup_rows) == 2 and setup.get('setup_files') == setup_rows,
            'Exact current canonical pYIN setup association differs.')
    for epochs, declared_field, names in [('production_epochs', 'production_files', source),
                                          ('permanent_test_epochs', 'permanent_test_files', tests)]:
        value = setup.get(epochs)
        require(isinstance(value, dict) and set(value) == {'baseline', 'integrated'}
                and value.get('baseline') == historical_origin.get(epochs, {}).get('baseline'),
                'Historical pYIN baseline epoch was reinterpreted.')
        integrated = value.get('integrated', {})
        expected = association.get(declared_field)
        require(isinstance(expected, list) and len(expected) == len(names)
                and integrated.get('members') == names
                and integrated.get('files') == {row['path']: row for row in expected},
                'Current pYIN setup omitted or replaced an integrated authority.')
    for field, names in [('production_files', source), ('permanent_test_files', tests)]:
        declared = association.get(field)
        require(isinstance(declared, list) and [row.get('path') for row in declared] == names,
                'Explicit current source/test membership differs.')
        for row in declared:
            require(set(row) == {'path', 'bytes', 'sha256'}, 'Current source association row differs.')
            body = git('show', expected_sha + ':' + row['path'])
            require(len(body) == row['bytes'] and digest(body) == row['sha256'],
                    'Current source association is not the exact commit.')
    freeze = decode(git('show', expected_sha + ':' + discovery['freeze_reference']['path']))
    require(freeze.get('row_count') == len(freeze.get('owned_files', [])) + len(freeze.get('external_files', [])) == 7,
            'Original seven-row discovery control freeze differs.')
    replay = discovery['historical_replay']
    require(replay['path'] == '.runtime/discovery-retention262-actual/QUALIFIED.json'
            and replay['publication_path'] == 'development/discovery-current-ci-candidate/literal_metadata/discovery-retention262-QUALIFIED.json'
            and {'path': replay['path'], 'bytes': replay['bytes'], 'sha256': replay['sha256']} in freeze['external_files'],
            'Literal discovery history replay association differs.')
    literal = git('show', expected_sha + ':' + replay['publication_path'])
    require(len(literal) == replay['bytes'] and digest(literal) == replay['sha256'],
            'Historical discovery qualification body changed.')
    for row in freeze['owned_files'] + freeze['external_files']:
        path = replay['publication_path'] if row['path'] == replay['path'] else row['path']
        body = git('show', expected_sha + ':' + path)
        require(len(body) == row['bytes'] and digest(body) == row['sha256'],
                'Unchanged discovery control member differs.')
    template = decode(git('show', expected_sha + ':' + discovery['template_reference']['path']))
    require(template.get('schema') == 'discovery-retention-current-canonical-epoch-v1'
            and template.get('status') == 'retained_current_canonical_epoch'
            and template.get('row_count') == len(template.get('rows', [])) == 255
            and template.get('production_source_members') == source
            and template.get('permanent_test_members') == tests,
            'Discovery complete committed canonical epoch differs.')
    require([row.get('path') for row in template['rows']] == sorted(source + tests),
            'Discovery source/test row membership differs.')
    for row in template['rows']:
        body = git('show', expected_sha + ':' + row['path'])
        require(set(row) == {'path', 'bytes', 'sha256'}
                and len(body) == row['bytes'] and digest(body) == row['sha256'],
                'Discovery epoch is not the exact commit.')
    for name in [*source, *tests, *drivers,
                 'development/pyin-production-ci-candidate/qualify.py',
                 'development/pyin-production-ci-candidate/POLICY.json',
                 'development/pyin-production-ci-candidate/discover_and_qualify.py',
                 'development/pyin-production-ci-candidate/run_scope.py',
                 'development/pyin-production-ci-candidate/prepare_current_ci.py',
                 '.github/workflows/verify.yml',
                 '.github/workflows/qualify-integration.yml',
                 'development/adjacent-set-ci-qualification-candidate/qualify.py',
                 'development/adjacent-set-ci-qualification-candidate/POLICY.json',
                 'development/adjacent-set-ci-qualification-candidate/discover_and_qualify.py',
                 'development/adjacent-set-ci-qualification-candidate/run_scope.py',
                 'development/adjacent-set-ci-admission-candidate/test_replay_controls.py',
                 'development/adjacent-set-ci-qualification-candidate/test_adjacent_qualification_controls.py',
                 'development/adjacent-set-ci-qualification-candidate/test_discovery_controls.py',
                 'development/merge-qualification-controls-successor/test_qualifier_controls.py',
                 'development/merge-qualification-controls-successor/qualify.py',
                 'development/merge-qualification-controls-successor/fixtures/original-244-manual-terminal.json',
                 'development/merge-qualification-controls-successor/fixtures/original-244-torch-tests.xml',
                 'development/merge-qualification-controls-successor/fixtures/original-244-connected-tests.xml']:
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


def policy_software_command():
    policy = decode((HERE / 'POLICY.json').read_bytes())
    return policy['adjacent_software_controls']['child_command_suffix']


def pyin_production_checks(members, sources, policy):
    scope = policy.get('pyin_production', {})
    expected = scope.get('case_ids')
    require(scope.get('status') == 'reviewed_exact_current_source'
            and scope.get('mode') == 'DJAI_PYIN_CANONICAL=1'
            and scope.get('expected_count') == 28 and scope.get('skip_exclusions') == {}
            and isinstance(expected, list) and len(expected) == len(set(expected)) == 28
            and all(isinstance(key, str) and key.count('::') == 1 for key in expected),
            'Final exact twenty-eight pYIN scope is not admitted.')
    raw = unique(members, 'pyin-production-tests.xml')
    actual = [row.attrib.get('classname', '') + '::' + row.attrib.get('name', '') for row in cases(raw)]
    require(len(actual) == len(set(actual)) == 28 and set(actual) == set(expected),
            'Exact canonical pYIN case membership differs.')
    tests = junit(raw, expected_count=28)
    guard = guard_checks(members, sources, 'pyin-production-tests.xml')
    return {'tests': tests, 'guard': guard, 'case_ids': actual,
            'subject_mode': 'DJAI_PYIN_CANONICAL=1',
            'qualification': 'New exact-commit canonical software scope; no music/accuracy assertion.'}


def automatic_discovery_checks(members, sources, policy):
    scope = policy.get('automatic_discovery_production', {})
    expected = scope.get('case_ids')
    require(scope.get('status') == 'reviewed_exact_current_source'
            and scope.get('expected_count') == 10 and scope.get('skip_exclusions') == {}
            and isinstance(expected, list) and len(expected) == len(set(expected)) == 10,
            'Exact current discovery scope is not admitted.')
    raw = unique(members, 'discovery-retention-tests.xml')
    actual = [row.attrib.get('classname', '') + '::' + row.attrib.get('name', '') for row in cases(raw)]
    require(len(actual) == len(set(actual)) == 10 and set(actual) == set(expected),
            'Exact discovery case membership differs.')
    observed = junit(raw, expected_count=10)
    guard = guard_checks(members, sources, 'discovery-retention-tests.xml')
    reference = scope['template_reference']
    path = PurePosixPath(reference['path'])
    require(not path.is_absolute() and '..' not in path.parts and chr(92) not in reference['path'],
            'Unsafe discovery epoch template reference.')
    template_raw = (ROOT / reference['path']).read_bytes()
    require(len(template_raw) == reference['bytes'] and digest(template_raw) == reference['sha256'],
            'Discovery current epoch template differs.')
    epoch_choices = [raw for name, raw in members.items()
                     if name.replace(chr(92), '/').endswith('/discovery-current-ci/CURRENT-EPOCH.json')]
    require(len(epoch_choices) == 1, 'Missing or ambiguous original discovery epoch.')
    epoch_raw = epoch_choices[0]
    require(epoch_raw == template_raw, 'Original discovery epoch does not equal committed full current template.')
    epoch = decode(epoch_raw)
    require(epoch.get('schema') == 'discovery-retention-current-canonical-epoch-v1'
            and epoch.get('status') == 'retained_current_canonical_epoch'
            and epoch.get('row_count') == len(epoch.get('rows', [])) == 255
            and len(set(epoch.get('production_source_members', []))) == 128
            and len(set(epoch.get('permanent_test_members', []))) == 127,
            'Complete original discovery epoch required.')
    rows = {row['path']: row for row in epoch['rows']}
    require(len(rows) == 255 and set(rows) == set(epoch['production_source_members'] + epoch['permanent_test_members'])
            and {path: rows[path]['sha256'] for path in epoch['production_source_members']}
                == {path: sha for path, sha in sources.items() if path.startswith('src/djai/')},
            'Discovery current source authority differs.')
    return {'tests': observed, 'guard': guard, 'case_ids': actual,
            'epoch_sha256': digest(epoch_raw), 'qualification': 'Canonical software controls only.'}


def current_ci_software_checks(members, sources, policy):
    """Additional synthetic software scope; historical53 retain their original subjects."""
    scope = policy.get('current_ci_software_controls', {})
    expected = scope.get('case_ids')
    require(scope.get('status') == 'reviewed_exact_current_source'
            and scope.get('expected_count') == 10 and scope.get('skip_exclusions') == {}
            and isinstance(expected, list) and len(expected) == len(set(expected)) == 10
            and all(isinstance(key, str) and key.count('::') == 1 for key in expected),
            'Final current CI software scope is not admitted.')
    raw = unique(members, 'pyin-current-ci-software-tests.xml')
    actual = [row.attrib.get('classname', '') + '::' + row.attrib.get('name', '') for row in cases(raw)]
    require(len(actual) == len(set(actual)) == 10 and set(actual) == set(expected),
            'Current CI software case membership differs.')
    return {'tests': junit(raw, expected_count=10),
            'guard': guard_checks(members, sources, 'pyin-current-ci-software-tests.xml'),
            'case_ids': actual, 'qualification': 'Synthetic software controls, not live GitHub evidence.'}


def discovery_ci_software_checks(members, sources, policy):
    """Additional synthetic software scope; historical53 retain their original subjects."""
    scope = policy.get('automatic_discovery_ci_controls', {})
    expected = scope.get('case_ids')
    require(scope.get('status') == 'reviewed_exact_current_source'
            and scope.get('expected_count') == 10 and scope.get('skip_exclusions') == {}
            and isinstance(expected, list) and len(expected) == len(set(expected)) == 10
            and all(isinstance(key, str) and key.count('::') == 1 for key in expected),
            'Final current CI software scope is not admitted.')
    raw = unique(members, 'discovery-ci-software-tests.xml')
    actual = [row.attrib.get('classname', '') + '::' + row.attrib.get('name', '') for row in cases(raw)]
    require(len(actual) == len(set(actual)) == 10 and set(actual) == set(expected),
            'Current CI software case membership differs.')
    return {'tests': junit(raw, expected_count=10),
            'guard': guard_checks(members, sources, 'discovery-ci-software-tests.xml'),
            'case_ids': actual, 'qualification': 'Synthetic software controls, not live GitHub evidence.'}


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
    elif marker == 'adjacent-ci-software-tests.xml':
        require(command[1:] == policy_software_command(),
                'Adjacent software controls did not invoke the exact declared source selection.')
    elif marker == 'pyin-production-tests.xml':
        policy = decode((HERE / 'POLICY.json').read_bytes())
        scope = policy.get('pyin_production', {})
        require(scope.get('status') == 'reviewed_exact_current_source'
                and command[1:] == scope.get('child_command_suffix'),
                'Canonical pYIN guard command selection differs.')
    elif marker == 'pyin-current-ci-software-tests.xml':
        policy = decode((HERE / 'POLICY.json').read_bytes())
        scope = policy.get('current_ci_software_controls', {})
        require(scope.get('status') == 'reviewed_exact_current_source'
                and command[1:] == scope.get('child_command_suffix'),
                'Current CI software guard command selection differs.')
    elif marker in ('discovery-retention-tests.xml', 'discovery-ci-software-tests.xml'):
        policy = decode((HERE / 'POLICY.json').read_bytes())
        key = 'automatic_discovery_production' if marker == 'discovery-retention-tests.xml' else 'automatic_discovery_ci_controls'
        scope = policy.get(key, {})
        require(scope.get('status') == 'reviewed_exact_current_source'
                and command[1:] == scope.get('child_command_suffix'),
                'Exact discovery guard command selection differs.')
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


def committed_adjacent_packet(expected_sha, policy, sources):
    """Read exact committed preparation bytes; historical pass is not authority."""
    ref = policy['adjacent_publication_manifest']
    require(set(ref) == {'path', 'bytes', 'sha256'} and isinstance(ref['path'], str)
            and ref['path'] == 'development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json',
            'Exact reviewed adjacent publication manifest is required.')
    def committed(name):
        require(isinstance(name, str) and not PurePosixPath(name).is_absolute()
                and '..' not in PurePosixPath(name).parts and '\\' not in name
                and str(PurePosixPath(name)) == name, 'Unsafe committed adjacent authority.')
        process = subprocess.run(['git', 'show', expected_sha + ':' + name], cwd=ROOT,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, check=False)
        require(process.returncode == 0 and len(process.stdout) <= MAX_JSON,
                'Required adjacent blob is missing or exceeds the metadata budget.')
        require((ROOT / name).read_bytes() == process.stdout, 'Working adjacent authority differs from commit.')
        return process.stdout
    raw = committed(ref['path'])
    require(len(raw) == ref['bytes'] and digest(raw) == ref['sha256'],
            'Reviewed adjacent publication manifest changed.')
    manifest = decode(raw)
    shape = policy.get('adjacent_current_shape', {})
    require(shape.get('schema') == 'pyin-current-source-adjacent-ci-publication-v1'
            and type(shape.get('current_closure_count')) is int and type(shape.get('code_files_count')) is int
            and manifest.get('schema') == shape['schema']
            and manifest.get('status') == 'reviewed_current_source_only_not_executed'
            and manifest.get('current_closure_count') == len(manifest.get('current_closure', [])) == shape['current_closure_count']
            and len(manifest.get('code_files', [])) == shape['code_files_count']
            and len(manifest.get('literal_metadata', [])) == 22
            and set(manifest.get('scopes', {})) == set(ADJACENT_SCOPES),
            'Reviewed explicit current source/scopes closure differs.')
    historical_ref = policy['historical_adjacent_publication_manifest']
    require(manifest.get('historical_manifest_reference') == historical_ref,
            'Historical manifest association differs.')
    historical_raw = committed(historical_ref['path'])
    require(len(historical_raw) == historical_ref['bytes'] and digest(historical_raw) == historical_ref['sha256'],
            'Historical literal manifest bytes differ.')
    historical = decode(historical_raw)
    require(manifest.get('historical_original_closure_count') == historical.get('original_closure_count') == 341
            and manifest.get('historical_original_closure') == historical.get('original_closure')
            and manifest.get('literal_metadata') == historical.get('literal_metadata')
            and manifest.get('replay_targets') == historical.get('replay_targets')
            and manifest.get('native_backend') == historical.get('native_backend'),
            'Historical originals/native predicates were reinterpreted.')
    production = sorted(path for path in sources if path.startswith('src/djai/'))
    require(manifest.get('production_members') == production and len(production) == 128
            and sorted(row['path'] for row in manifest.get('code_files', []) if row['path'].startswith('src/djai/')
                       and row['path'].endswith('.py')) == production,
            'Current canonical production membership differs.')
    permanent = sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / 'tests').rglob('*.py'))
    require(manifest.get('permanent_test_members') == permanent and len(permanent) == 127
            and sorted(row['path'] for row in manifest.get('test_files', [])) == permanent,
            'Full current permanent test membership differs.')
    current = {}
    for row in manifest['current_closure']:
        require(set(('path', 'bytes', 'sha256')) <= set(row) and row['path'] not in current,
                'Current full closure is ambiguous.')
        current[row['path']] = (row['bytes'], row['sha256'])
    for row in manifest['code_files'] + manifest['published_metadata'] + manifest['packet_files'] + manifest['test_files']:
        require(current.get(row['path']) == (row['bytes'], row['sha256']),
                'Full current closure omitted required authority.')
    seen = {}
    for row in manifest['code_files'] + manifest['published_metadata'] + manifest['packet_files'] + manifest['test_files']:
        require(set(('path', 'bytes', 'sha256')) <= set(row), 'Adjacent committed row is incomplete.')
        require(row['path'] not in seen or seen[row['path']] == (row['bytes'], row['sha256']),
                'Contradictory committed adjacent declarations.')
        seen[row['path']] = row['bytes'], row['sha256']
    for name, (size, sha) in seen.items():
        body = committed(name)
        require(len(body) == size and digest(body) == sha, 'Committed adjacent blob identity differs.')
    replay_paths = {row['path'] for row in manifest.get('replay_targets', [])}
    for row in manifest['current_closure']:
        if row['path'] in replay_paths:
            continue  # Original ignored target is verified against its committed publication row and fresh raw proofs.
        body = committed(row['path'])
        require(len(body) == row['bytes'] and digest(body) == row['sha256'],
                'Current full closure committed bytes differ.')
    for scope, count in ADJACENT_SCOPES.items():
        required = policy['adjacent_scopes'][scope]
        require(manifest['scopes'][scope] == required
                and len(required['case_ids']) == len(set(required['case_ids'])) == count
                and len(required['node_ids']) == len(set(required['node_ids'])) == count,
                'Adjacent exact case/node selection differs.')
    return manifest


def adjacent_checks(members, sources, policy, scope, run, manifest):
    """Inspect raw admitted/terminal/guard/JUnit bytes, not a pass boolean."""
    require(scope in ADJACENT_SCOPES, 'Unknown adjacent scope.')
    admission_raw = unique(members, 'adjacent-' + scope + '-admission.json')
    terminal_raw = unique(members, 'adjacent-' + scope + '-terminal.json')
    admission, terminal = decode(admission_raw), decode(terminal_raw)
    require(terminal.get('source_epoch') == 'current128_source127_tests'
            and terminal.get('historical_manifest') == policy['historical_adjacent_publication_manifest'],
            'Terminal current/historical source epoch association differs.')
    github = {'run_id': run['id'], 'run_attempt': run['run_attempt'],
              'head_sha': run['head_sha'], 'repository': REPO}
    required = policy['adjacent_scopes'][scope]
    expected_ids = set(required['case_ids'])
    require(admission.get('schema') == 'adjacent-set-fresh-ci-admission-v1'
            and admission.get('status') == 'source_admitted_not_executed'
            and admission.get('scope') == scope and admission.get('github') == github
            and admission.get('head_sha') == run['head_sha'] and admission.get('limits') == LIMITS
            and admission.get('expected_cases') == required['case_ids']
            and admission.get('manifest') == policy['adjacent_publication_manifest']
            and admission.get('source_epoch') == 'current128_source127_tests'
            and admission.get('historical_manifest') == policy['historical_adjacent_publication_manifest'],
            'Adjacent admission is not this exact run/attempt/SHA/scope.')
    native = manifest['native_backend']
    require(admission.get('native', {}).get('platform') == 'Debian12-amd64'
            and 'ID=debian\n' in admission['native']['os_release']
            and 'VERSION_ID="12"' in admission['native']['os_release'],
            'Exact admitted Debian12 native environment is required.')
    observations = admission['native']['observations']
    expected_observations = [{'argv': [native['path'], flag], 'returncode': code,
                              'stdout_sha256': digest(b''), 'stderr_sha256': native[field]['sha256']}
                             for flag, field, code in [('--version', 'version', 0), ('--help', 'help', 2)]]
    require(observations == expected_observations, 'Native full version/help association differs.')
    local_rows = admission.get('original_local_proofs')
    require(isinstance(local_rows, list), 'Original prepared local ledger is missing.')
    ledger = {}
    for row in local_rows:
        require(isinstance(row, dict) and set(('path', 'bytes', 'sha256', 'physical')) <= set(row)
                and row['path'] not in ledger, 'Prepared local ledger is ambiguous.')
        ledger[row['path']] = row
    required_rows = (manifest['code_files'] + manifest['published_metadata'] + manifest['packet_files']
                     + manifest['current_closure'] + manifest.get('replay_targets', []) + manifest['test_files']
                     + [policy['adjacent_publication_manifest'], policy['historical_adjacent_publication_manifest']])
    for row in required_rows:
        path = '/workspaces/djai-engine/' + row['path']
        require(path in ledger and (ledger[path]['bytes'], ledger[path]['sha256']) == (row['bytes'], row['sha256']),
                'Prepared adjacent literal source closure differs.')
    require(native['path'] in ledger
            and (ledger[native['path']]['bytes'], ledger[native['path']]['sha256']) == (native['bytes'], native['sha256']),
            'Exact native binary was not part of original prepared proof.')
    command = admission.get('command')
    require(isinstance(command, list) and all(isinstance(part, str) for part in command)
            and command[:6] == ['/workspaces/djai-engine/.venv/bin/python', '-B',
                                  '/workspaces/djai-engine/scripts/run_guarded_check.py',
                                  '--minimum-launch-mib', '1536', '--'],
            'Adjacent parent guard command differs.')
    child = command[6:]
    require(len(child) == 7 + len(required['node_ids'])
            and child[:5] == ['/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest', '-q']
            and child[5].startswith('--basetemp=')
            and re.fullmatch('/tmp/djai-adjacent-ci-' + scope + '-[0-9a-f]{32}', child[5].removeprefix('--basetemp='))
            and child[6:-1] == required['node_ids']
            and child[-1] == '--junitxml=verification/adjacent-' + scope + '-tests.xml',
            'Adjacent exact child selection changed.')
    expected_environment = {'PYTHONPATH': 'src', 'PYTHONDONTWRITEBYTECODE': '1',
                            'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2', 'MKL_NUM_THREADS': '2'}
    require(admission.get('environment') == expected_environment, 'Adjacent prepared environment changed.')
    require(terminal.get('schema') == 'adjacent-set-fresh-ci-terminal-association-v1'
            and terminal.get('status') == 'actual_selected_controls_passed'
            and terminal.get('github') == github and terminal.get('scope') == scope
            and terminal.get('limits') == LIMITS
            and type(terminal.get('passed')) is int and terminal['passed'] == len(expected_ids)
            and all(type(terminal.get(key)) is int and terminal[key] == 0 for key in ('failures', 'errors', 'skips'))
            and terminal.get('manifest') == admission['manifest']
            and len(terminal.get('case_ids', [])) == len(expected_ids)
            and set(terminal['case_ids']) == expected_ids
            and terminal.get('command') == child,
            'Adjacent terminal does not bind the exact completed scope.')
    admission_ref = terminal['admission']
    require(admission_ref == {'path': '/workspaces/djai-engine/verification/adjacent-' + scope + '-admission.json',
                              'bytes': len(admission_raw), 'sha256': digest(admission_raw)},
            'Original prepared admission bytes changed before terminal proof.')
    terminal_ledger = {row['path']: row for row in terminal['original_local_proofs']}
    require(len(terminal_ledger) == len(terminal['original_local_proofs'])
            and all(terminal_ledger.get(path) == row for path, row in ledger.items()),
            'Original prepared physical ledger was rebased at terminal proof.')
    records = terminal['records']
    require(set(records) == {'guard', 'stdout', 'stderr', 'junit'}, 'Terminal raw record membership differs.')
    def original_record(role):
        ref = records[role]
        require(set(ref) == {'path', 'bytes', 'sha256'} and isinstance(ref['path'], str)
                and ref['path'].startswith('/workspaces/djai-engine/'), 'Terminal original record path differs.')
        suffix = ref['path'].removeprefix('/workspaces/djai-engine/')
        found = [raw for name, raw in members.items() if name == suffix or name.endswith('/' + suffix)]
        require(len(found) == 1 and len(found[0]) == ref['bytes'] and digest(found[0]) == ref['sha256'],
                'Original adjacent terminal raw bytes are missing or differ.')
        return found[0]
    guard_raw = original_record('guard'); guard = decode(guard_raw)
    require(re.fullmatch(r'/workspaces/djai-engine/\.runtime/verification/guarded-[0-9a-f]{32}/result.json', records['guard']['path']),
            'Original adjacent guard path differs.')
    guard_folder = records['guard']['path'].rsplit('/', 1)[0]
    require(records['stdout']['path'] == guard_folder + '/stdout.txt'
            and records['stderr']['path'] == guard_folder + '/stderr.txt'
            and records['junit']['path'] == '/workspaces/djai-engine/verification/adjacent-' + scope + '-tests.xml'
            and guard.get('command') == child and guard.get('output_directory') == guard_folder
            and guard.get('status') == 'complete' and guard.get('returncode') == 0
            and guard.get('source_inventory_unchanged') is True and guard.get('limits') == LIMITS,
            'Adjacent raw guard is not the admitted completed execution.')
    production = {n: h for n, h in sources.items() if n.startswith('src/djai/')}
    require(source_authorities(guard['source_hashes_at_launch']) == production
            and terminal['source_hashes_at_launch'] == guard['source_hashes_at_launch'],
            'Adjacent original guard source differs from the exact commit.')
    for role in ('stdout', 'stderr'):
        require(digest(original_record(role)) == guard.get(role + '_sha256'), 'Adjacent original guarded stream changed.')
    require(finite(guard.get('elapsed_seconds')) and 0 < guard['elapsed_seconds'] <= 600
            and finite(guard.get('peak_process_tree_rss_mib')) and 0 <= guard['peak_process_tree_rss_mib'] <= 3072
            and finite(guard.get('minimum_sampled_available_memory_mib')) and guard['minimum_sampled_available_memory_mib'] >= 256,
            'Adjacent original resource envelope exceeded.')
    for field in ('elapsed_seconds', 'peak_process_tree_rss_mib', 'minimum_sampled_available_memory_mib'):
        require(terminal.get(field) == guard.get(field), 'Terminal original resource fields differ.')
    invocation_raw = unique(members, 'adjacent-' + scope + '-invocation.json')
    invocation = decode(invocation_raw)
    require(invocation.get('schema') == 'adjacent-set-ci-original-invocation-v1'
            and invocation.get('status') == 'original_guard_returned_zero'
            and invocation.get('github') == github and invocation.get('scope') == scope
            and invocation.get('parent_returncode') == 0
            and invocation.get('parent_command') == command
            and invocation.get('admission') == admission_ref
            and invocation.get('guard') == records['guard'],
            'Original same-occurrence invocation association differs.')
    parent_stdout = unique(members, 'adjacent-' + scope + '-parent-stdout.txt')
    parent_stderr = unique(members, 'adjacent-' + scope + '-parent-stderr.txt')
    require(parent_stdout.decode('utf-8').strip() == records['guard']['path']
            and invocation.get('parent_streams') == {role: {'bytes': len(body), 'sha256': digest(body)}
                for role, body in [('stdout', parent_stdout), ('stderr', parent_stderr)]},
            'Original guard parent streams differ.')
    xml = original_record('junit')
    actual_ids = {row.attrib.get('classname') + '::' + row.attrib.get('name') for row in cases(xml)}
    require(actual_ids == expected_ids, 'Adjacent raw exact case identities differ.')
    return {'tests': junit(xml, expected_count=ADJACENT_SCOPES[scope]),
            'admission_sha256': digest(admission_raw), 'terminal_sha256': digest(terminal_raw),
            'guard_sha256': digest(guard_raw), 'scope': scope,
            'qualification': 'Fresh exact-commit finite TEST software scope only.'}


def qualify(api, run_id, expected_sha, sources, policy):
    run = api.json('actions/runs/' + str(run_id))
    require(run.get('id') == run_id and run.get('head_sha') == expected_sha
            and run.get('event') == 'workflow_dispatch' and run.get('path') == '.github/workflows/verify.yml'
            and run.get('repository', {}).get('full_name') == REPO and complete(run),
            'Verification run is not the exact completed selected source/workflow.')
    job_page = api.json('actions/runs/' + str(run_id) + '/attempts/' + str(run['run_attempt']) + '/jobs?per_page=100')
    jobs = job_page['jobs']
    require(job_page['total_count'] == len(jobs) == 11 and len({r['name'] for r in jobs}) == 11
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
    adjacent_manifest = committed_adjacent_packet(expected_sha, policy, sources)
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
            item['tests'] = junit(unique(members, 'base-tests.xml'), required=EFFECTS | {'test_public_controller_refuses_unqualified_natural_entries_without_render'},
                                  exclusions=policy['base_excluded_skips'],
                                  expected_count=policy['case_counts']['base'])
            item['pyin_production'] = pyin_production_checks(members, sources, policy)
            item['automatic_discovery'] = automatic_discovery_checks(members, sources, policy)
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
            software_xml = unique(members, 'adjacent-ci-software-tests.xml')
            software_cases = [row.attrib.get('classname') + '::' + row.attrib.get('name') for row in cases(software_xml)]
            expected_software = policy['adjacent_software_controls']['case_ids']
            require(len(software_cases) == len(set(software_cases)) == len(expected_software)
                    and set(software_cases) == set(expected_software),
                    'Adjacent software control case identities differ.')
            item['adjacent_software_controls'] = junit(software_xml, expected_count=len(expected_software))
            item['adjacent_software_guard'] = guard_checks(members, sources, 'adjacent-ci-software-tests.xml')
            item['current_ci_software_controls'] = current_ci_software_checks(members, sources, policy)
            item['automatic_discovery_ci_controls'] = discovery_ci_software_checks(members, sources, policy)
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
        elif name.startswith('Adjacent set ('):
            scope = name.removeprefix('Adjacent set (').removesuffix(')')
            item['adjacent'] = adjacent_checks(members, sources, policy, scope, run, adjacent_manifest)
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
