"""Read-only metadata preflight; do not import numerical packages."""
import json
import os
from pathlib import Path
import shutil
import subprocess

root = Path('/workspaces/djai-engine')
mem = dict((line.split(':')[0], int(line.split()[1])) for line in Path('/proc/meminfo').read_text().splitlines())
models = []
for name in ('hdemucs-musdb', 'htdemucs-original', 'beat-this-small0', 'allinone-ensemble',
             'allinone-fold0', 'whisper-large-v3-turbo-int8', 'panns-cnn6', 'panns-cnn14'):
    folder = root / 'models' / name
    models.append({'name': name, 'exists': folder.is_dir(), 'files': [
        {'path': str(p), 'bytes': p.stat().st_size} for p in sorted(folder.glob('*')) if p.is_file()]})
processes = []
for p in Path('/proc').iterdir():
    if not p.name.isdecimal():
        continue
    try:
        if p.stat().st_uid != os.getuid():
            continue
        command = (p / 'comm').read_text().strip()
        if command in ('python', 'python3', 'ffmpeg', 'rubberband'):
            processes.append({'pid': int(p.name), 'comm': command})
    except FileNotFoundError:
        pass
print(json.dumps({'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
    'memory_available_mib': mem['MemAvailable'] / 1024,
    'root_free_bytes': shutil.disk_usage(root).free, 'tmp_free_bytes': shutil.disk_usage('/tmp').free,
    'head': subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip(),
    'models': models, 'observable_same_user_numerical_processes': processes}, indent=2))
