"""Preserve original successful attempt2; metadata-only GitHub API intake."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
import zipfile
root = Path(__file__).resolve().parents[1]
out = root / '.runtime/ci-96c1e07-review/qualification-attempt2'
assert not out.exists()
prefix = 'repos/ahmadmhdnabilalzain-bot/djai-engine/'
def get(name):
    result = subprocess.run(['gh', 'api', prefix + name], cwd=root, capture_output=True, timeout=60, check=True)
    assert len(result.stdout) <= 4*1024**2
    return result.stdout
runraw = get('actions/runs/37937747078')
run = json.loads(runraw)
assert run['head_sha'] == '96c1e07c34925614801fabf9b7c168e2de0d67b8'
assert run['run_attempt'] == 2 and run['status'] == 'completed' and run['conclusion'] == 'success'
jobsraw = get('actions/runs/37937747078/attempts/2/jobs?per_page=100')
jobs = json.loads(jobsraw)
assert jobs['total_count'] == 1 and jobs['jobs'][0]['name'] == 'Verified integration'
assert jobs['jobs'][0]['conclusion'] == 'success' and jobs['jobs'][0]['run_attempt'] == 2
artifacts_raw = get('actions/runs/37937747078/artifacts?per_page=100')
artifacts = json.loads(artifacts_raw)
assert artifacts['total_count'] == 1
artifact = artifacts['artifacts'][0]
assert artifact['id'] == 11620412665 and not artifact['expired']
archive = get('actions/artifacts/11620412665/zip')
assert hashlib.sha256(archive).hexdigest() == '648ad897ea22df71e7d00c544c574c2f6d999e9ef9fddcb8773800bac503a110'
assert artifact['digest'] == 'sha256:' + hashlib.sha256(archive).hexdigest()
out.mkdir()
rows = []
def save(name, raw):
    path = out / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
    assert path.read_bytes() == raw
    rows.append({'path': path.relative_to(root).as_posix(), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
save('run.json', runraw)
save('jobs.json', jobsraw)
save('artifacts.json', artifacts_raw)
save('original.zip', archive)
with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
    assert len(bundle.infolist()) <= 8
    for item in bundle.infolist():
        name = PurePosixPath(item.filename)
        assert not name.is_absolute() and '..' not in name.parts and '\\' not in item.filename
        assert not stat.S_ISLNK(item.external_attr >> 16)
        if item.is_dir():
            continue
        assert name.suffix == '.json' and item.file_size <= 1048576
        save('extracted/' + str(name), bundle.read(item))
assert json.loads(get('actions/artifacts/11620412665')) == artifact
assert json.loads(get('actions/runs/37937747078')) == run
with (out / 'INTAKE.json').open('x', encoding='utf-8') as stream:
    stream.write(json.dumps({'status': 'original_qualification_attempt2_success_intaken_peer_review_pending',
        'run_id': 37937747078, 'attempt': 2, 'head_sha': run['head_sha'], 'files': rows,
        'prior_failure_preserved': '.runtime/ci-96c1e07-review/qualification-attempt1/INTAKE.json',
        'merge_clearance': False}, indent=2) + '\n')
print(json.dumps({'retained_original_attempt': 2, 'files': len(rows), 'conclusion': 'success', 'peer_review': 'pending'}))
