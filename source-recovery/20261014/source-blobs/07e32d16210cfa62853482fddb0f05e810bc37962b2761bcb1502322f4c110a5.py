import hashlib
import json
import os
from pathlib import Path
import shutil

tools = []
for name in ('ffmpeg', 'ffprobe', 'node', 'rubberband'):
    requested = Path(shutil.which(name)).absolute()
    first = requested.lstat()
    resolved = requested.resolve(strict=True)
    item = resolved.stat()
    digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
    assert requested.lstat() == first and resolved.stat() == item
    tools.append({'name': name, 'requested': str(requested), 'requested_is_symlink': requested.is_symlink(),
        'resolved': str(resolved), 'bytes': item.st_size, 'sha256': digest,
        'requested_owner': [first.st_dev, first.st_ino, first.st_mode, first.st_nlink, first.st_size, first.st_mtime_ns, first.st_ctime_ns],
        'resolved_owner': [item.st_dev, item.st_ino, item.st_mode, item.st_nlink, item.st_size, item.st_mtime_ns, item.st_ctime_ns]})
print(json.dumps({'metadata_only': True, 'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
    'inherited_PATH': os.environ['PATH'], 'tools': tools}, sort_keys=True))
