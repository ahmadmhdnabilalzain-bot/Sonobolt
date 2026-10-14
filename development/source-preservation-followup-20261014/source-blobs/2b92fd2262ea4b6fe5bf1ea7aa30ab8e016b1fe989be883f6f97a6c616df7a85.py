"""Bounded read-only progress for the owned fresh Tamil experiment."""
from pathlib import Path
import json
root = Path('/tmp/djai-tamil-first-voice-fresh-20261014')
for path in sorted((root/'repository/.runtime/verification').glob('guarded-*/result.json')):
    row = json.loads(path.read_text())
    print(json.dumps({'guard':path.parent.name, **{key:row.get(key) for key in
        ('status','returncode','error','elapsed_seconds','peak_process_tree_rss_mib','source_inventory_unchanged')}}))
    if row.get('status') in ('failed','complete'):
        output = path.parent/'stdout.txt'
        print(json.dumps({'stdout_bytes':output.stat().st_size,
                          'stderr_tail':(path.parent/'stderr.txt').read_text(errors='replace')[-1500:]}))
for name in ('separation.json','intro.json','grid.json'):
    for path in sorted((root/'output').rglob(name)):
        row = json.loads(path.read_text())
        print(json.dumps({'artifact':path.relative_to(root).as_posix(), **{key:row.get(key) for key in
            ('status','preparation_status','reason','sample_rate_hz','frames','source_sha256')}}))
