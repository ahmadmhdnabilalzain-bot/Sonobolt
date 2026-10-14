"""Retain original bounded metadata archives; preserve actual CI outcome."""
import concurrent.futures, hashlib, json, pathlib, subprocess, zipfile
root = pathlib.Path(__file__).absolute().parent.parent
repo = 'repos/ahmadmhdnabilalzain-bot/djai-engine'
run_id = 38019836027
expected_head = 'd6c69c509ddfffb2f489e1305cbb704da0475671'

def api(path):
    result = subprocess.run(['gh', 'api', repo+path], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=120, check=True)
    assert len(result.stdout) <= 16*1024**2
    return json.loads(result.stdout)

run = api('/actions/runs/'+str(run_id))
assert run['head_sha'] == expected_head and run['run_attempt'] == 1
assert run['status'] == 'completed' and run['conclusion'] in ('success', 'failure')
assert run['event'] == 'workflow_dispatch' and run['path'] == '.github/workflows/verify.yml'
artifacts_page = api('/actions/runs/'+str(run_id)+'/artifacts?per_page=100')
artifacts = artifacts_page['artifacts']
expected_names = {
    'base-verification-ubuntu-24.04', 'base-verification-windows-2022',
    'repair-candidate-verification', 'connected-candidate-verification',
    'cpu-torch-verification', 'adjacent-set-library_sixteen',
    'adjacent-set-library_twenty', 'adjacent-set-process_six',
    'adjacent-set-process_twenty'}
assert artifacts_page['total_count'] == len(artifacts) == 9
assert {a['name'] for a in artifacts} == expected_names
assert len({a['id'] for a in artifacts}) == 9
jobs = api('/actions/runs/'+str(run_id)+'/attempts/1/jobs?per_page=100')
assert jobs['total_count'] == len(jobs['jobs']) == 11
assert all(j['run_id'] == run_id and j['head_sha'] == expected_head for j in jobs['jobs'])
checks = api('/commits/'+expected_head+'/check-runs?per_page=100')
assert checks['total_count'] == len(checks['check_runs']) <= 100
folder = root/'.runtime/ci-d6c-original-archives'
folder.mkdir(exist_ok=False)
for name, value in (('RUN.json', run), ('ARTIFACTS.json', artifacts_page),
                    ('JOBS.json', jobs), ('CHECKS.json', checks)):
    with (folder/name).open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(value, indent=2)+'\n')
allowed = {'.json', '.xml', '.txt', '.log', '.md', '.toml', '.yml', '.yaml',
           '.py', '.ini', '.tmp', '.csv'}

def retain(artifact):
    assert not artifact['expired'] and type(artifact['id']) is int
    assert 0 < artifact['size_in_bytes'] < 16*1024**2
    assert artifact['workflow_run']['id'] == run_id
    assert artifact['workflow_run']['head_sha'] == expected_head
    path = folder/(str(artifact['id'])+'.zip')
    with path.open('xb') as stream:
        subprocess.run(['gh', 'api', repo+'/actions/artifacts/'+str(artifact['id'])+'/zip'],
                       stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.PIPE,
                       timeout=120, check=True)
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    assert len(raw) == artifact['size_in_bytes'] and 'sha256:'+digest == artifact['digest']
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        assert len(infos) == len(set(archive.namelist())) <= 2000
        assert sum(i.file_size for i in infos) <= 64*1024**2
        for info in infos:
            member = pathlib.PurePosixPath(info.filename)
            assert not member.is_absolute() and '..' not in member.parts and '\\' not in info.filename
            if not info.is_dir():
                assert member.suffix in allowed and info.file_size <= 16*1024**2
        assert archive.testzip() is None
    return {'artifact_id': artifact['id'], 'name': artifact['name'], 'path': str(path),
            'bytes': len(raw), 'sha256': digest, 'members': len(infos),
            'expanded_bytes': sum(i.file_size for i in infos), 'extracted': False}

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    rows = list(pool.map(retain, artifacts))
final_run = api('/actions/runs/'+str(run_id))
assert (final_run['head_sha'], final_run['run_attempt'], final_run['status'], final_run['conclusion']) == (
    expected_head, 1, 'completed', run['conclusion'])
value = {'scope': 'original exact-head CI metadata archives; outcome not reclassified',
         'run_id': run_id, 'attempt': 1, 'head': expected_head,
         'status': run['conclusion'], 'archives': rows,
         'all_original_archive_digests_match': True, 'archive_count': 9,
         'extracted': False, 'merge_clearance': False}
with (folder/'RETAINED.json').open('x', encoding='utf-8') as stream:
    stream.write(json.dumps(value, indent=2)+'\n')
print(json.dumps({'folder': str(folder), 'archives': 9, 'status': run['conclusion'],
                  'all_original_archive_digests_match': True,
                  'bytes': sum(r['bytes'] for r in rows), 'merge_clearance': False}))
