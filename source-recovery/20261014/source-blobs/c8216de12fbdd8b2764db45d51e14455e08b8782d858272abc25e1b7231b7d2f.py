"""Read-only stdlib snapshot of currently active verification journals."""
import json
from pathlib import Path

for path in Path('.runtime/verification').glob('guarded-*/result.json'):
    value = json.loads(path.read_bytes())
    if value.get('status') not in {'running', 'preparing', 'waiting_for_headroom'}:
        continue
    print(json.dumps({'path': str(path), 'status': value['status'],
                      'mtime': path.stat().st_mtime,
                      'command': value.get('command')}, sort_keys=True))
    stdout = path.with_name('stdout.txt')
    if stdout.is_file():
        with stdout.open('rb') as stream:
            stream.seek(max(0, stdout.stat().st_size-1200))
            print(stream.read(1200).decode('utf-8', errors='replace'))
