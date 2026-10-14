from pathlib import Path
import hashlib, json, os, shutil, stat
root = Path('/workspaces/djai-engine')
result = {'scope':'stdlib metadata only; no target imports or executable calls', 'inherited_PATH':os.environ.get('PATH',''), 'tools':{}}
for name in ('ffmpeg','ffprobe','node'):
    local = root/'.runtime/ffmpeg'/name
    selected = str(local) if name != 'node' and local.exists() else shutil.which(name)
    assert selected
    path = Path(selected).resolve(strict=True)
    first = path.stat()
    assert stat.S_ISREG(first.st_mode) and first.st_size < 128*1024**2
    with path.open('rb') as stream:
        assert os.fstat(stream.fileno()) == first
        raw = stream.read()
        assert os.fstat(stream.fileno()) == first
    assert path.stat() == first
    result['tools'][name] = {'selected':selected,'resolved':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
print(json.dumps(result, sort_keys=True))
