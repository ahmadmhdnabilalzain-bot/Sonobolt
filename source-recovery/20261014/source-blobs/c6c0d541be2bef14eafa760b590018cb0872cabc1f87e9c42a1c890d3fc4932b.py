import json
from pathlib import Path
import shutil

root = Path('/workspaces/djai-engine')
rows = []
for item in Path('/proc').iterdir():
    if not item.name.isdigit():
        continue
    try:
        arguments = (item / 'cmdline').read_bytes().replace(b'\0', b' ').decode(errors='replace')
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        continue
    if any(term in arguments for term in ('pytest', 'djai.mix_job_worker', 'djai.rhythm_worker', 'djai.stems_worker', 'djai.pcm_normalize_worker', 'guarded_verify.py')):
        rows.append({'pid': int(item.name), 'command': arguments})
print(json.dumps({'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
    'tmp_free_bytes': shutil.disk_usage('/tmp').free, 'root_free_bytes': shutil.disk_usage(root).free,
    'available_memory': [line for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:')],
    'numerical_processes': rows, 'interpreter_exists': (root / '.venv/bin/python').is_file(),
    'metadata_only': True}, sort_keys=True))
