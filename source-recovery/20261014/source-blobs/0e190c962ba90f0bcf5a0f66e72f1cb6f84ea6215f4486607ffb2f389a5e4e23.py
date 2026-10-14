"""Independent stdlib-only review of downloaded CI metadata; no project imports."""
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path.cwd().resolve()
BASE = ROOT / '.runtime/ci-96c1e07-review/selected-37937753591-attempt1'
OUT = Path(__file__).resolve().parent
SHA = '96c1e07c34925614801fabf9b7c168e2de0d67b8'
RUN, ATTEMPT = 37937753591, 1
LIMITS = {'deadline_seconds': 600, 'process_tree_mib': 3072,
          'available_floor_mib': 256, 'minimum_launch_mib': 1536}
PREFIX = '/workspaces/djai-engine/'
retained = {}


def physical(path):
    s = path.lstat()
    assert path.resolve() == path and not path.is_symlink()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    ancestors = []
    for p in path.parents:
        a = p.lstat()
        assert p.resolve() == p and not p.is_symlink() and stat.S_ISDIR(a.st_mode)
        ancestors.append((str(p), a.st_dev, a.st_ino, a.st_mode))
    return ((s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
             s.st_mtime_ns, s.st_ctime_ns), tuple(ancestors))


def read(path):
    path = path.resolve()
    original = physical(path)
    assert original[0][4] <= 32 * 1024**2
    raw = path.read_bytes()
    assert physical(path) == original
    row = {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(raw),
           'sha256': hashlib.sha256(raw).hexdigest()}
    assert retained.setdefault(str(path), (row, original)) == (row, original)
    return raw


def decode(path):
    return json.loads(read(path), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def ref(path, spelling=None):
    raw = read(path)
    return {'path': spelling or path.relative_to(ROOT).as_posix(),
            'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def git(*args, data=None):
    p = subprocess.run(['git', *args], cwd=ROOT, input=data, capture_output=True, check=False)
    assert p.returncode == 0, p.stderr.decode(errors='replace')
    return p.stdout


def junit(path, expected):
    raw = read(path)
    assert b'<!DOCTYPE' not in raw and b'<!ENTITY' not in raw
    root = ET.fromstring(raw)
    cases = list(root.iter('testcase'))
    ids = [c.attrib['classname'] + '::' + c.attrib['name'] for c in cases]
    assert len(ids) == len(set(ids)) == len(expected) and set(ids) == set(expected)
    assert not any(c.find(tag) is not None for c in cases for tag in ('failure', 'error', 'skipped'))
    for suite in root.iter('testsuite'):
        assert int(suite.attrib['tests']) == len(expected)
        assert all(int(suite.attrib.get(k, '0')) == 0 for k in ('failures', 'errors', 'skipped'))
    return {'passed': len(ids), 'failed': 0, 'errors': 0, 'skips': 0,
            'ids': ids, 'suite_seconds': [s.attrib.get('time') for s in root.iter('testsuite')]}


def guard_check(value, base, sources, command):
    assert value['status'] == 'complete' and value['returncode'] == 0
    assert value['source_inventory_unchanged'] is True and value['limits'] == LIMITS
    assert value['command'] == command and value['source_hashes_at_launch'] == sources
    for key, maximum in [('elapsed_seconds', 600), ('peak_process_tree_rss_mib', 3072)]:
        assert type(value[key]) in (int, float) and math.isfinite(value[key]) and 0 <= value[key] <= maximum
    assert math.isfinite(value['minimum_sampled_available_memory_mib'])
    assert value['minimum_sampled_available_memory_mib'] >= 256
    for role in ('stdout', 'stderr'):
        assert hashlib.sha256(read(base / (role + '.txt'))).hexdigest() == value[role + '_sha256']


assert git('rev-parse', 'HEAD').decode().strip() == SHA
intake = decode(BASE / 'INTAKE.json')
run = decode(BASE / 'run.json')
jobs = decode(BASE / 'jobs.json')['jobs']
artifacts = decode(BASE / 'artifacts.json')['artifacts']
assert (run['id'], run['run_attempt'], run['head_sha']) == (RUN, ATTEMPT, SHA)
assert run['event'] == 'workflow_dispatch' and run['status'] == 'completed' and run['conclusion'] == 'success'
assert intake['run_id'] == RUN and intake['run_attempt'] == ATTEMPT and intake['head_sha'] == SHA
assert len(intake['reports']) == 9
assert decode(BASE/'run-post.json') == run
assert decode(BASE/'jobs-post.json') == decode(BASE/'jobs.json')
assert decode(BASE/'artifacts-post.json') == decode(BASE/'artifacts.json')
assert intake['status']=='nine_original_metadata_artifacts_intaken_independent_review_pending'
assert ref(ROOT/intake['source']['path'])==intake['source']
job_labels={'base-verification-ubuntu-24.04':'Base software (ubuntu-24.04)',
    'base-verification-windows-2022':'Base software (windows-2022)',
    'repair-candidate-verification':'Repair candidates (manual)',
    'connected-candidate-verification':'Connected transport and timing candidates (manual)',
    'cpu-torch-verification':'CPU PyTorch software (manual)',
    **{'adjacent-set-'+s:'Adjacent set ('+s+')' for s in ('library_sixteen','library_twenty','process_six','process_twenty')}}
assert {r['name'] for r in intake['reports']}==set(job_labels)
assert len(artifacts)==9 and len(jobs)==11
api_artifacts = {x['id']: x for x in artifacts}
api_jobs = {x['id']: x for x in jobs}
artifact_results = []
for report in intake['reports']:
    api = api_artifacts[report['artifact_id']]
    assert api['name'] == report['name'] and not api['expired']
    assert ref(ROOT/report['artifact_api_post']['path'])==report['artifact_api_post']
    assert decode(ROOT/report['artifact_api_post']['path'])==api
    assert api['workflow_run']['id'] == RUN and api['workflow_run']['head_sha'] == SHA
    archive_path = ROOT / report['archive']['path']
    assert ref(archive_path) == report['archive']
    assert api['digest'] == 'sha256:' + report['archive']['sha256']
    job = api_jobs[report['job_id']]
    assert job['conclusion'] == 'success' and job['status'] == 'completed'
    assert job['name']==job_labels[report['name']]
    assert (job['run_id'],job['run_attempt'],job['head_sha'])==(RUN,ATTEMPT,SHA)
    dest = BASE / 'extracted' / report['name']
    declared = {PurePosixPath(x['path']).relative_to(dest.relative_to(ROOT).as_posix()).as_posix(): x
                for x in report['leaves']}
    assert len(declared) == len(report['leaves'])
    with zipfile.ZipFile(archive_path) as archive:
        members = [i for i in archive.infolist() if not i.is_dir()]
        assert len(members) == len({i.filename for i in members}) == len(declared)
        assert {i.filename for i in members} == set(declared)
        for info in members:
            assert not PurePosixPath(info.filename).is_absolute()
            assert '..' not in PurePosixPath(info.filename).parts and '\\' not in info.filename
            assert not stat.S_ISLNK(info.external_attr >> 16)
            body = archive.read(info)
            row = declared[info.filename]
            assert (len(body), hashlib.sha256(body).hexdigest()) == (row['bytes'], row['sha256'])
            assert read(ROOT / row['path']) == body
    assert {x.relative_to(dest).as_posix() for x in dest.rglob('*') if x.is_file()} == set(declared)
    artifact_results.append({'artifact_id': api['id'], 'name': api['name'], 'job_id': job['id'],
                             'original_zip': report['archive'], 'leaves': len(declared),
                             'api_digest_and_extracted_buffers_match': True})

manifest_path = ROOT / 'development/adjacent-set-ci-admission-candidate/PUBLICATION-MANIFEST.json'
manifest = decode(manifest_path)
policy_path = ROOT / 'development/adjacent-set-ci-qualification-candidate/POLICY.json'
policy = decode(policy_path)
code_rows = manifest['code_files'] + manifest['test_files'] + manifest['published_metadata'] + manifest['packet_files']
code_rows += [ref(manifest_path), ref(policy_path), ref(ROOT / '.github/workflows/verify.yml'),
              ref(ROOT / 'development/adjacent-set-ci-qualification-candidate/run_scope.py')]
unique = {}
for row in code_rows:
    assert unique.setdefault(row['path'], row) == row
    assert ref(ROOT / row['path']) == row
batch = git('cat-file', '--batch', data=b''.join((SHA + ':' + n + '\n').encode() for n in unique))
offset = 0
for name, row in unique.items():
    end = batch.index(b'\n', offset)
    header = batch[offset:end].split()
    assert header[1] == b'blob'
    length = int(header[2]); raw = batch[end+1:end+1+length]
    assert (length, hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256'])
    assert batch[end+1+length:end+2+length] == b'\n'
    offset = end+2+length
assert offset == len(batch)
tree = git('ls-tree', '-r', '--name-only', '-z', SHA).decode().split('\0')[:-1]
source_names = sorted(n for n in tree if n.startswith('src/djai/') and n.endswith('.py'))
test_names = sorted(n for n in tree if n.startswith('tests/') and n.endswith('.py'))
assert source_names == manifest['production_members'] and len(source_names) == 114
assert test_names == manifest['permanent_test_members'] and len(test_names) == 125
assert source_names == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').glob('*.py'))
assert test_names == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
sources = {PREFIX + n: unique[n]['sha256'] for n in source_names}
occurrence = {'run_id': RUN, 'run_attempt': ATTEMPT, 'head_sha': SHA,
              'repository': 'ahmadmhdnabilalzain-bot/djai-engine'}
expected_env = {'PYTHONPATH': 'src', 'PYTHONDONTWRITEBYTECODE': '1',
                'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2', 'MKL_NUM_THREADS': '2'}
selected_flags = {'check_staged': False, 'check_container': False, 'check_candidates': True,
                  'check_native': True, 'check_public_path': True, 'check_torch': True, 'check_effects': True}
scope_results = []
for scope, count in [('library_sixteen', 16), ('library_twenty', 1), ('process_six', 6), ('process_twenty', 1)]:
    extracted = BASE / 'extracted' / ('adjacent-set-' + scope)
    verification = extracted / 'verification'
    def original_path(spelling):
        assert spelling.startswith(PREFIX)
        relative = spelling.removeprefix(PREFIX)
        assert '..' not in PurePosixPath(relative).parts
        return extracted / relative
    a_path = verification / ('adjacent-' + scope + '-admission.json')
    a = decode(a_path)
    t = decode(verification / ('adjacent-' + scope + '-terminal.json'))
    i = decode(verification / ('adjacent-' + scope + '-invocation.json'))
    selected = decode(verification / 'selected-inputs.json')
    assert {k:selected[k] for k in occurrence} == occurrence and selected['inputs'] == selected_flags
    assert a['schema'] == 'adjacent-set-fresh-ci-admission-v1' and a['status'] == 'source_admitted_not_executed'
    assert a['github'] == t['github'] == i['github'] == occurrence
    assert a['head_sha'] == SHA and a['scope'] == t['scope'] == i['scope'] == scope
    assert a['manifest'] == t['manifest'] == policy['adjacent_publication_manifest'] == ref(manifest_path)
    assert a['expected_cases'] == manifest['scopes'][scope]['case_ids'] == policy['adjacent_scopes'][scope]['case_ids']
    assert len(a['expected_cases']) == count and a['limits'] == t['limits'] == LIMITS
    assert a['environment'] == expected_env and a['scratch_minimum_bytes'] == 8 * 1024**3
    argv = a['command']
    assert argv[:6] == [PREFIX+'.venv/bin/python', '-B', PREFIX+'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--']
    child = argv[6:]
    assert child[:5] == [PREFIX+'.venv/bin/python', '-B', '-m', 'pytest', '-q']
    assert re.fullmatch('--basetemp=/tmp/djai-adjacent-ci-' + scope + '-[0-9a-f]{32}', child[5])
    assert child[6:-1] == manifest['scopes'][scope]['node_ids']
    assert child[-1] == '--junitxml=verification/adjacent-' + scope + '-tests.xml'
    a_ref = ref(a_path, PREFIX+'verification/adjacent-'+scope+'-admission.json')
    assert t['admission'] == i['admission'] == a_ref
    assert i['parent_command'] == argv and i['parent_returncode'] == 0
    assert i['status'] == 'original_guard_returned_zero' and i['guard'] == t['records']['guard']
    for role in ('stdout', 'stderr'):
        parent = read(verification / ('adjacent-' + scope + '-parent-' + role + '.txt'))
        assert i['parent_streams'][role] == {'bytes':len(parent), 'sha256':hashlib.sha256(parent).hexdigest()}
        if role == 'stdout':
            assert parent.decode().strip() == i['guard']['path']
    records = t['records']
    for row in records.values():
        assert ref(original_path(row['path']), row['path']) == row
    guardpath = original_path(records['guard']['path'])
    g = decode(guardpath)
    guard_check(g, guardpath.parent, sources, child)
    assert g['output_directory'] == records['guard']['path'].rsplit('/', 1)[0]
    assert t['schema'] == 'adjacent-set-fresh-ci-terminal-association-v1'
    assert t['status'] == 'actual_selected_controls_passed' and t['command'] == child
    assert t['source_hashes_at_launch'] == sources
    for key in ('elapsed_seconds', 'peak_process_tree_rss_mib', 'minimum_sampled_available_memory_mib'):
        assert t[key] == g[key]
    outcome = junit(original_path(records['junit']['path']), a['expected_cases'])
    assert t['case_ids'] == outcome['ids'] and t['passed'] == count
    assert t['failures'] == t['errors'] == t['skips'] == 0
    before = {r['path']:r for r in a['original_local_proofs']}
    after = {r['path']:r for r in t['original_local_proofs']}
    assert len(before) == len(a['original_local_proofs']) and len(after) == len(t['original_local_proofs'])
    assert all(after.get(path) == row for path,row in before.items())
    expected_rows = list(unique.values()) + manifest['original_closure']
    for row in expected_rows:
        path = PREFIX + row['path']
        if path in before:
            assert {k:before[path][k] for k in ('path','bytes','sha256')} == {**row,'path':path}
        else:
            assert row['path'] in ('.github/workflows/verify.yml', 'development/adjacent-set-ci-qualification-candidate/POLICY.json', 'development/adjacent-set-ci-qualification-candidate/run_scope.py')
    assert all(PREFIX+n in before for n in source_names+test_names)
    for replay in manifest['replay_targets']:
        for path in (replay['path'], replay['publication_path']):
            row = before[PREFIX+path]
            assert (row['bytes'],row['sha256']) == (replay['bytes'],replay['sha256'])
    native = before[manifest['native_backend']['path']]
    assert (native['bytes'],native['sha256']) == (335368,manifest['native_backend']['sha256'])
    assert after[native['path']] == native and a['native']['platform'] == 'Debian12-amd64'
    assert 'ID=debian\n' in a['native']['os_release'] and 'VERSION_ID="12"' in a['native']['os_release']
    observations = a['native']['observations']
    assert [x['argv'] for x in observations] == [['/usr/bin/rubberband','--version'],['/usr/bin/rubberband','--help']]
    for observation, field, code in zip(observations, ('version','help'), (0,2)):
        assert observation['returncode'] == code
        assert observation['stderr_sha256'] == manifest['native_backend'][field]['sha256']
        assert observation['stdout_sha256'] == hashlib.sha256(b'').hexdigest()
    image, = decode(verification / 'adjacent-image.json')
    container, = decode(verification / 'adjacent-container.json')
    assert image['Architecture'] == 'amd64' and image['Os'] == 'linux'
    assert container['Image'] == image['Id'] and container['Name'] == '/djai-adjacent-' + scope
    config = container['Config']; env = dict(item.split('=',1) for item in config['Env'])
    assert config['WorkingDir'] == '/workspaces/djai-engine' and config['Cmd'] == ['sleep','infinity']
    assert re.fullmatch('[1-9][0-9]*:[1-9][0-9]*', config['User'])
    assert env['HOME'] == '/tmp/djai-ci-home' and env['GITHUB_SHA'] == SHA
    assert env['GITHUB_RUN_ID'] == str(RUN) and env['GITHUB_RUN_ATTEMPT'] == '1'
    assert all(env.get(k)==v for k,v in expected_env.items())
    job = next(x for x in jobs if x['name'] == 'Adjacent set (' + scope + ')')
    required = ['Build proposed Debian12 native environment','Start one continuous native proof namespace',
                'Admit exact adjacent scope and native backend','Execute admitted adjacent scope under original guard',
                'Associate actual adjacent guard and exact cases','Stop original native proof namespace',
                'Preserve adjacent exact-scope metadata']
    assert all(next(s for s in job['steps'] if s['name']==name)['conclusion']=='success' for name in required)
    scope_results.append({'scope':scope,'job_id':job['id'],'guard':records['guard'],
        'junit':records['junit'], 'admission':a_ref,'outcome':outcome,
        'elapsed_seconds':g['elapsed_seconds'],'peak_process_tree_rss_mib':g['peak_process_tree_rss_mib'],
        'minimum_sampled_available_memory_mib':g['minimum_sampled_available_memory_mib'],
        'native_binary_original_proof':native,'original_prepared_proofs':len(before),
        'terminal_proofs':len(after),'unchanged_original_proof_superset':True,
        'original_closure_341_replays_35_source114_tests125_match':True,
        'image_id':image['Id'],'container_id':container['Id'],'continuous_nonroot_namespace':True})

repair = BASE / 'extracted/repair-candidate-verification'
software = policy['adjacent_software_controls']
software_xml = repair / 'verification/adjacent-ci-software-tests.xml'
software_guard = []
for path in (repair / '.runtime/verification').glob('guarded-*/result.json'):
    g = decode(path)
    if '--junitxml=verification/adjacent-ci-software-tests.xml' in g['command']:
        software_guard.append((path,g))
assert len(software_guard)==1
path,g = software_guard[0]
assert g['command'][1:] == software['child_command_suffix']
hostroot = path.as_posix()  # Derive the actual original runner root from guard metadata, not local extraction.
hostroot = g['output_directory'].split('/.runtime/verification/')[0] + '/'
guard_check(g,path.parent,{hostroot+n:unique[n]['sha256'] for n in source_names},g['command'])
software_outcome = junit(software_xml,software['case_ids'])
assert software_outcome['passed']==53
assert software['file_counts'] == {'development/adjacent-set-ci-admission-candidate/test_replay_controls.py':10,
    'development/adjacent-set-ci-qualification-candidate/test_adjacent_qualification_controls.py':19,
    'development/adjacent-set-ci-qualification-candidate/test_discovery_controls.py':9,
    'development/merge-qualification-controls-successor/test_qualifier_controls.py':15}
assert ref(ROOT/software['original_fifteen_subject']['path'])==software['original_fifteen_subject']
assert hashlib.sha256(git('show',SHA+':'+software['original_fifteen_subject']['path'])).hexdigest()==software['original_fifteen_subject']['sha256']
repair_job = next(x for x in jobs if x['name']=='Repair candidates (manual)')
assert next(x for x in repair_job['steps'] if x['name']=='Verify adjacent admission and qualification software controls')['conclusion']=='success'
assert not any(x['conclusion']=='failure' for x in jobs)
assert {x['name'] for x in jobs if x['conclusion']=='success'}==set(job_labels.values())
assert {x['name'] for x in jobs if x['conclusion']=='skipped'}=={'Development container smoke check (manual)','Unfinished staged software (manual)'}
checker=ref(ROOT/'scripts/check_literal_whitespace.py')
assert checker['bytes']==6903 and checker['sha256']=='2c94198ae3461a2c62fc5330b6348125c3b94dcfe8c2de4b014257d0c7e211db'
assert hashlib.sha256(git('show',SHA+':scripts/check_literal_whitespace.py')).hexdigest()==checker['sha256']
assert git('rev-parse','HEAD').decode().strip()==SHA
for path,(row,stamp) in list(retained.items()):
    assert ref(Path(path))==row and physical(Path(path))==stamp
record = {'schema':'adjacent-set-exact-ci-partial-scope-independent-review-v1',
    'status':'four_adjacent_scopes_and_separate_software_controls_qualified_other_five_peer_review_required',
    'github':occurrence,'overall_run_conclusion':'success','merge_ready':False,
    'verified_integration':'separate_server_receipt_not_reviewed_in_this_packet','selected_actual_scope_counts':[16,1,6,1],
    'scope_records':scope_results,'separate_software_controls':{'guard':ref(software_guard[0][0]),
        'junit':ref(software_xml),'outcome':software_outcome,'file_counts':software['file_counts'],
        'original_fifteen_subject':software['original_fifteen_subject'],'scope':'mocked software controls only',
        'elapsed_seconds':g['elapsed_seconds'],'peak_process_tree_rss_mib':g['peak_process_tree_rss_mib']},
    'artifact_zip_reviews':artifact_results,'exact_commit_manifest':ref(manifest_path),'policy':ref(policy_path),
    'committed_and_working_metadata_source_files_checked':len(unique),'source_members':source_names,'test_members':test_names,
    'whitespace_checker_exact_commit':checker,
    'api_post_read_originals_checked':True,
    'other_five_job_detailed_reviews':'assigned to separate peer; API success is not detailed scope qualification here',
    'scope_limits':['No independent all-nine-job or server Verified integration acceptance in this packet.',
        'No automatic musical eligibility, natural stem quality, default customer activation or broad music quality claim.',
        'Linux original physical stamps are compared within each original admission/terminal ledger; never rebased onto Windows.',
        'Both base jobs and connected/CPU/other repair outcomes require separate detailed peer review.'],
    'local_review':'stdlib JSON/XML/ZIP/hash and read-only Git only; no project imports/tests/media/numerics/network',
    'retained_input_metadata':[row for row,stamp in retained.values()]}
raw=json.dumps(record,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False).encode()+b'\n'
with (OUT/'QUALIFIED.json').open('xb') as stream: stream.write(raw)
assert (OUT/'QUALIFIED.json').read_bytes()==raw
print(json.dumps({'status':record['status'],'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
    'path':(OUT/'QUALIFIED.json').relative_to(ROOT).as_posix(),'scope_counts':[r['outcome']['passed'] for r in scope_results],
    'software_cases':53,'overall_ci_api_conclusion':'success','merge_ready':False},indent=2))
