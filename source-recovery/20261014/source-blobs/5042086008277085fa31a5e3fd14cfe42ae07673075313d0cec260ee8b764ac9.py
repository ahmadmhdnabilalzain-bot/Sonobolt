"""Retain original bounded metadata archives; preserve actual CI outcome."""
import concurrent.futures, hashlib, io, json, os, pathlib, stat, subprocess, zipfile
root = pathlib.Path(__file__).absolute().parent.parent
repo = 'repos/ahmadmhdnabilalzain-bot/djai-engine'
run_id = 38037858376
expected_head = '799b02783963bfb45860f9eb19f8088c885f9ec9'

held = {}

def fields(item):
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns)

def ancestry(path):
    rows = []
    for parent in path.parents:
        value = parent.lstat()
        assert stat.S_ISDIR(value.st_mode) and not parent.is_symlink()
        assert parent.resolve(strict=True) == parent
        rows.append((str(parent), value.st_dev, value.st_ino, value.st_mode))
    return tuple(rows)

def owned(path, producer):
    parents = ancestry(path)
    with path.open('x+b') as stream:
        initial = fields(os.fstat(stream.fileno()))
        assert stat.S_ISREG(initial[2]) and initial[3] == 1
        assert fields(path.lstat()) == initial
        producer(stream)
        stream.flush(); os.fsync(stream.fileno())
        written = fields(os.fstat(stream.fileno()))
        assert written[:4] == initial[:4] and written[4] <= 16*1024**2
        assert fields(path.lstat()) == written and ancestry(path) == parents
        stream.seek(0)
        raw = stream.read(written[4]+1)
        assert len(raw) == written[4]
        assert fields(os.fstat(stream.fileno())) == written
        assert fields(path.lstat()) == written and ancestry(path) == parents
    assert fields(path.lstat()) == written and ancestry(path) == parents
    return (raw, written, parents)

def reprove():
    assert (folder.lstat().st_dev, folder.lstat().st_ino, folder.lstat().st_mode) == folder_owner
    assert ancestry(folder) == folder_parents
    for path, (raw, original, parents) in held.items():
        assert fields(path.lstat()) == original and ancestry(path) == parents
        with path.open('rb') as stream:
            assert fields(os.fstat(stream.fileno())) == original
            actual = stream.read(len(raw)+1)
            assert actual == raw and fields(os.fstat(stream.fileno())) == original
        assert fields(path.lstat()) == original and ancestry(path) == parents

def api(path):
    result = subprocess.run(['gh', 'api', repo+path], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=120, check=True)
    assert len(result.stdout) <= 16*1024**2
    return json.loads(result.stdout)

run = api('/actions/runs/'+str(run_id))
assert run['head_sha'] == expected_head and run['run_attempt'] == 2
assert run['status'] == 'completed' and run['conclusion'] in ('success', 'failure')
assert run['event'] == 'push' and run['path'] == '.github/workflows/qualify-integration.yml'
artifacts_page = api('/actions/runs/'+str(run_id)+'/artifacts?per_page=100')
artifacts = artifacts_page['artifacts']
expected_names = {'exact-selected-integration-qualification'}
assert artifacts_page['total_count'] == len(artifacts) == 2
assert {a['name'] for a in artifacts} == expected_names
assert len({a['id'] for a in artifacts}) == 2
assert {a['id']:a['digest'] for a in artifacts} == {11664967977:'sha256:bf0fc9d31699540587b6154d581e0d696eeffcdd9511c595bf17c5a636a8e9e5',11664650744:'sha256:9ac2af32b1f01761c6a26fdf8238f64c20388fc35e6eb3c60891815a5a0cbe1d'}
assert next(a for a in artifacts if a['id']==11664967977)['created_at'] >= run['run_started_at']
assert next(a for a in artifacts if a['id']==11664650744)['created_at'] < run['run_started_at']
jobs = api('/actions/runs/'+str(run_id)+'/attempts/2/jobs?per_page=100')
assert jobs['total_count'] == len(jobs['jobs']) == 1
assert all(j['run_id'] == run_id and j['head_sha'] == expected_head for j in jobs['jobs'])
checks = api('/commits/'+expected_head+'/check-runs?per_page=100')
assert checks['total_count'] == len(checks['check_runs']) <= 100
folder = root/'.runtime/ci-799b-push-integration-original-archives'
folder_parents = ancestry(folder)
folder.mkdir(exist_ok=False)
folder_owner = (folder.lstat().st_dev, folder.lstat().st_ino, folder.lstat().st_mode)
assert ancestry(folder) == folder_parents
for name, value in (('RUN.json', run), ('ARTIFACTS.json', artifacts_page),
                    ('JOBS.json', jobs), ('CHECKS.json', checks)):
    raw = (json.dumps(value, indent=2)+'\n').encode()
    path = folder/name
    held[path] = owned(path, lambda stream, payload=raw: stream.write(payload))
prior_run = api('/actions/runs/'+str(run_id)+'/attempts/1')
assert prior_run['head_sha']==expected_head and prior_run['run_attempt']==1 and prior_run['conclusion']=='failure'
held[folder/'RUN-ATTEMPT1.json'] = owned(folder/'RUN-ATTEMPT1.json', lambda stream: stream.write((json.dumps(prior_run,indent=2)+'\n').encode()))
reprove()
allowed = {'.json', '.xml', '.txt', '.log', '.md', '.toml', '.yml', '.yaml',
           '.py', '.ini', '.tmp', '.csv'}

def retain(artifact):
    assert not artifact['expired'] and type(artifact['id']) is int
    assert 0 < artifact['size_in_bytes'] < 16*1024**2
    assert artifact['workflow_run']['id'] == run_id
    assert artifact['workflow_run']['head_sha'] == expected_head
    path = folder/(str(artifact['id'])+'.zip')
    def download(stream):
        subprocess.run(['gh', 'api', repo+'/actions/artifacts/'+str(artifact['id'])+'/zip'],
                       stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.PIPE,
                       timeout=120, check=True)
    proof = owned(path, download)
    raw = proof[0]
    digest = hashlib.sha256(raw).hexdigest()
    assert len(raw) == artifact['size_in_bytes'] and 'sha256:'+digest == artifact['digest']
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        assert len(infos) == len(set(archive.namelist())) <= 2000
        assert sum(i.file_size for i in infos) <= 64*1024**2
        for info in infos:
            member = pathlib.PurePosixPath(info.filename)
            assert not member.is_absolute() and '..' not in member.parts and '\\' not in info.filename
            if not info.is_dir():
                assert member.suffix in allowed and info.file_size <= 16*1024**2
        assert archive.testzip() is None
    return proof, {'artifact_id': artifact['id'], 'name': artifact['name'], 'path': str(path),
            'bytes': len(raw), 'sha256': digest, 'members': len(infos),
            'expanded_bytes': sum(i.file_size for i in infos), 'extracted': False}

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    results = list(pool.map(retain, artifacts))
rows = []
for proof, row in results:
    held[pathlib.Path(row['path'])] = proof
    rows.append(row)
reprove()
final_run = api('/actions/runs/'+str(run_id))
assert (final_run['head_sha'], final_run['run_attempt'], final_run['status'], final_run['conclusion']) == (
    expected_head, 2, 'completed', run['conclusion'])
reprove()
value = {'scope': 'original exact-head CI metadata archives; outcome not reclassified',
         'run_id': run_id, 'attempt': 2, 'head': expected_head,
         'status': run['conclusion'], 'archives': rows,
         'all_original_archive_digests_match': True, 'archive_count': 2,
         'extracted': False, 'merge_clearance': False}
value['artifact_attempts'] = {'11664967977': 2, '11664650744': 1}
value['previous_attempt_outcome'] = 'failure_preserved'
value['original_owners'] = [{'path':str(path), 'physical':proof[1],
                             'parents':proof[2], 'bytes':len(proof[0]),
                             'sha256':hashlib.sha256(proof[0]).hexdigest()}
                            for path,proof in held.items()]
receipt = folder/'RETAINED.json'
payload = (json.dumps(value, indent=2)+'\n').encode()
held[receipt] = owned(receipt, lambda stream: stream.write(payload))
reprove()
print(json.dumps({'folder': str(folder), 'archives': 2, 'status': run['conclusion'],
                  'all_original_archive_digests_match': True,
                  'bytes': sum(r['bytes'] for r in rows), 'merge_clearance': False}))

reprove()
