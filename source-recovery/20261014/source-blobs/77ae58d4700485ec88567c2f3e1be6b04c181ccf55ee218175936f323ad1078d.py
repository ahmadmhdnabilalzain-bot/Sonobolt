import hashlib
from pathlib import Path
import shutil
import sys
import zipfile
archive,target = Path(sys.argv[1]),Path(sys.argv[2])
assert archive.resolve().is_relative_to('/tmp') and target.resolve().is_relative_to('/tmp')
assert hashlib.file_digest(archive.open('rb'),'sha256').hexdigest() == sys.argv[3]
assert not target.exists() and shutil.disk_usage('/tmp').free >= 2*1024**3
with zipfile.ZipFile(archive) as bundle:
    assert sum(item.file_size for item in bundle.infolist()) < 512*1024**2
    for item in bundle.infolist():
        assert (target/item.filename).resolve().is_relative_to(target)
        assert not item.is_dir() and item.file_size < 40*1024**2
    bundle.extractall(target)
print(str(target))
