"""Build a separate metadata-only successor; never invoke its GitHub operations."""
from pathlib import Path
import ast, hashlib
root = Path(__file__).absolute().parent.parent
old_path = root/'.runtime/retain_ci_d6c_original_archives.py'
old = old_path.read_bytes()
assert len(old) == 4876 and hashlib.sha256(old).hexdigest() == 'adf582c65c0947a06dfbf5703d29109bf4c62526c43305ccf5f8e0ff3cb9df9d'
source = old.decode()
source = source.replace('import concurrent.futures, hashlib, json, pathlib, subprocess, zipfile',
                        'import concurrent.futures, hashlib, io, json, os, pathlib, stat, subprocess, zipfile', 1)
helpers = '''held = {}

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

'''
marker = 'def api(path):\n'
assert source.count(marker) == 1
source = source.replace(marker, helpers+marker)
before = '''folder.mkdir(exist_ok=False)
for name, value in (('RUN.json', run), ('ARTIFACTS.json', artifacts_page),
                    ('JOBS.json', jobs), ('CHECKS.json', checks)):
    with (folder/name).open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(value, indent=2)+'\\n')'''
after = '''folder_parents = ancestry(folder)
folder.mkdir(exist_ok=False)
folder_owner = (folder.lstat().st_dev, folder.lstat().st_ino, folder.lstat().st_mode)
assert ancestry(folder) == folder_parents
for name, value in (('RUN.json', run), ('ARTIFACTS.json', artifacts_page),
                    ('JOBS.json', jobs), ('CHECKS.json', checks)):
    raw = (json.dumps(value, indent=2)+'\\n').encode()
    path = folder/name
    held[path] = owned(path, lambda stream, payload=raw: stream.write(payload))
reprove()'''
assert source.count(before) == 1
source = source.replace(before, after)
before = '''    with path.open('xb') as stream:
        subprocess.run(['gh', 'api', repo+'/actions/artifacts/'+str(artifact['id'])+'/zip'],
                       stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.PIPE,
                       timeout=120, check=True)
    raw = path.read_bytes()'''
after = '''    def download(stream):
        subprocess.run(['gh', 'api', repo+'/actions/artifacts/'+str(artifact['id'])+'/zip'],
                       stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.PIPE,
                       timeout=120, check=True)
    proof = owned(path, download)
    raw = proof[0]'''
assert source.count(before) == 1
source = source.replace(before, after)
source = source.replace('with zipfile.ZipFile(path) as archive:', 'with zipfile.ZipFile(io.BytesIO(raw)) as archive:', 1)
source = source.replace("    return {'artifact_id': artifact['id']", "    return proof, {'artifact_id': artifact['id']", 1)
before = '''with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    rows = list(pool.map(retain, artifacts))'''
after = '''with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    results = list(pool.map(retain, artifacts))
rows = []
for proof, row in results:
    held[pathlib.Path(row['path'])] = proof
    rows.append(row)
reprove()'''
assert source.count(before) == 1
source = source.replace(before, after)
source = source.replace("    expected_head, 1, 'completed', run['conclusion'])\nvalue =", "    expected_head, 1, 'completed', run['conclusion'])\nreprove()\nvalue =", 1)
before = '''with (folder/'RETAINED.json').open('x', encoding='utf-8') as stream:
    stream.write(json.dumps(value, indent=2)+'\\n')'''
after = '''value['original_owners'] = [{'path':str(path), 'physical':proof[1],
                             'parents':proof[2], 'bytes':len(proof[0]),
                             'sha256':hashlib.sha256(proof[0]).hexdigest()}
                            for path,proof in held.items()]
receipt = folder/'RETAINED.json'
payload = (json.dumps(value, indent=2)+'\\n').encode()
held[receipt] = owned(receipt, lambda stream: stream.write(payload))
reprove()'''
assert source.count(before) == 1
source = source.replace(before, after)
source += '\nreprove()\n'
raw = source.encode()
ast.parse(raw)
compile(raw, '<owned original CI metadata retention>', 'exec')
target = root/'.runtime/retain_ci_d6c_original_archives_owned.py'
with target.open('xb') as stream:
    stream.write(raw)
assert target.read_bytes() == raw and old_path.read_bytes() == old
print({'path':str(target), 'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest(),
       'invoked':False, 'original_preserved':True})
