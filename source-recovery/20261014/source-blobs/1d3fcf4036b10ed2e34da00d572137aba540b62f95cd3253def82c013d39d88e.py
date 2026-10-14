"""Preserve original pre-CI qualification failure before any later attempt."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import zipfile
root = Path(__file__).resolve().parents[1]
out = root / '.runtime/ci-96c1e07-review/qualification-attempt1'
assert not out.exists()
prefix = 'repos/ahmadmhdnabilalzain-bot/djai-engine/'
def get(name):
    result = subprocess.run(['gh', 'api', prefix + name], cwd=root, capture_output=True, timeout=60, check=True)
    assert len(result.stdout) <= 4*1024**2
    return result.stdout
runraw = get('actions/runs/37937747078')
run = json.loads(runraw)
assert run['head_sha'] == '96c1e07c34925614801fabf9b7c168e2de0d67b8'
assert run['run_attempt'] == 1 and run['status'] == 'completed' and run['conclusion'] == 'failure'
artifacts_raw = get('actions/runs/37937747078/artifacts?per_page=100')
artifacts = json.loads(artifacts_raw)
assert artifacts['total_count'] == 1
artifact = artifacts['artifacts'][0]
assert artifact['id'] == 11619021568 and not artifact['expired']
archive = get('actions/artifacts/11619021568/zip')
assert hashlib.sha256(archive).hexdigest() == '23a4507448060563a2252cd6397bc98857f9ba4fb56885420245ccb2d15c6b95'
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
save('artifacts.json', artifacts_raw)
save('original.zip', archive)
with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
    assert len(bundle.infolist()) <= 8
    for item in bundle.infolist():
        name = PurePosixPath(item.filename)
        assert not name.is_absolute() and '..' not in name.parts and '\\' not in item.filename
        if item.is_dir():
            continue
        assert name.suffix == '.json' and item.file_size <= 65536
        save('extracted/' + str(name), bundle.read(item))
assert json.loads(get('actions/artifacts/11619021568')) == artifact
assert json.loads(get('actions/runs/37937747078')) == run
with (out / 'INTAKE.json').open('x', encoding='utf-8') as stream:
    stream.write(json.dumps({'status': 'original_pre_CI_qualification_failure_preserved', 'run_id': 37937747078,
        'attempt': 1, 'head_sha': run['head_sha'], 'files': rows, 'merge_clearance': False}, indent=2) + '\n')
print(json.dumps({'retained_original_attempt': 1, 'files': len(rows), 'conclusion': 'failure'}))
