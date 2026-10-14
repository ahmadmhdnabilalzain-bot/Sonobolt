import hashlib
from pathlib import Path
import shutil
import sys
import zipfile
archive = Path('/tmp/djai-el-haraka-phase-job-20261014.zip')
assert hashlib.file_digest(archive.open('rb'),'sha256').hexdigest() == sys.argv[1]
target = Path('/tmp/djai-el-haraka-phase-20261014')
assert not target.exists()
assert shutil.disk_usage('/tmp').free >= 2*1024**3
with zipfile.ZipFile(archive) as bundle:
    for item in bundle.infolist():
        assert (target/item.filename).resolve().is_relative_to(target)
        assert not item.is_dir() and item.file_size < 40*1024**2
    bundle.extractall(target)
print(str(target))
