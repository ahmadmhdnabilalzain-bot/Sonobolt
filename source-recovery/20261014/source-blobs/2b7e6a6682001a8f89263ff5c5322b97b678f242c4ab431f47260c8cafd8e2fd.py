"""Apply five fixed source/metadata members; preserve identical existing leaves."""
from pathlib import Path
import hashlib
import json
import stat
import zipfile

root = Path.cwd().resolve()
archive_path = root / '.runtime/ci-veracity-source-packet.zip'
raw = archive_path.read_bytes()
assert len(raw) == 19454 and hashlib.sha256(raw).hexdigest() == 'ad6cca9dba142bc4794ce9a4bc82ec4d30e04073f361eda673e8f47aa31f83ef'
names = {'third_party/veracity-svd/model.py', 'third_party/veracity-svd/SOURCE.json',
         'third_party/veracity-svd/LICENSE', 'scripts/prepare_veracity_test_source.py', '.runtime/CI-VERACITY-SOURCE-PINS.json'}
with zipfile.ZipFile(archive_path) as archive:
    assert len(archive.namelist()) == len(names) and set(archive.namelist()) == names
    buffers = {name: archive.read(name) for name in names}
manifest = buffers['.runtime/CI-VERACITY-SOURCE-PINS.json']
assert len(manifest) == 36769 and hashlib.sha256(manifest).hexdigest() == '7a1fd1ee9d63864b68c3d66a5c82be4931d1ff8d263465bd1de74da6bee60ac0'
pins = json.loads(manifest)['files']
for name, data in buffers.items():
    if name in pins:
        assert len(data) == pins[name]['bytes'] and hashlib.sha256(data).hexdigest() == pins[name]['sha256']
created = []
preserved = []
for name in sorted(names):
    path = root / name
    for parent in reversed(path.parents):
        if parent == root or root in parent.parents:
            assert parent.is_dir() and not parent.is_symlink() and parent.resolve() == parent
    if path.exists():
        item = path.lstat()
        assert stat.S_ISREG(item.st_mode) and not path.is_symlink() and path.read_bytes() == buffers[name]
        preserved.append(name)
    else:
        with path.open('xb') as stream:
            stream.write(buffers[name])
        assert path.read_bytes() == buffers[name]
        created.append(name)
print(json.dumps({'created': created, 'identical_existing_preserved': preserved, 'runtime_packages_changed': False}))
