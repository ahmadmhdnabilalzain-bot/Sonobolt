"""Read-only explicit receipt copies; no models, media or runtime mutation."""
from pathlib import Path
import hashlib
import json
import shutil

root = Path('/workspaces/djai-engine')
destination = root/'.runtime/cloud-reports/pyin-publication-receipts'
destination.mkdir(exist_ok=False)
guards = ('cb23a5f5da5f43ab8e3618b29d490de2', 'bc76d97d3f80455c9fb3fe59d60a7279',
          '258c2fc3910347068f792be363017890', '3fd37bd2389d4bdaad6975129095b721',
          '45e4f8a75d60416e965d31e1c19f59b9')
sources = [(root/'.runtime/verification'/('guarded-'+key)/'result.json',
            'guarded-'+key+'.json') for key in guards]
experiment = root/'benchmarks/autonomous-mix/evaluation-62d203778e714bbb98acc8347ddf2f3d'
sources += [(experiment/name, 'public-cli-second-'+name)
            for name in ('results.json','protocol.json','worker-results.json','worker.log')]
names = ('optional-pyin-startup-red.xml', 'optional-pyin-startup-green.xml',
         'spleeter-worker-environment-red.xml', 'recurrence-technique-pyin-full-green.xml')
sources += [(root/'.runtime/cloud-reports'/name, name) for name in names]
records = []
for source, name in sources:
    if source.is_symlink() or not source.is_file():
        raise ValueError('Explicit receipt is unavailable: '+str(source))
    before = source.read_bytes()
    target = destination/name
    shutil.copyfile(source, target)
    if source.read_bytes() != before or target.read_bytes() != before:
        raise ValueError('Receipt changed during transfer')
    records.append({'remote_source': str(source), 'copied_name': name, 'bytes': len(before),
                    'sha256': hashlib.sha256(before).hexdigest()})
(destination/'TRANSFER.json').write_text(json.dumps({'records': records}, indent=2), encoding='utf-8')
print('Copied '+str(len(records))+' explicitly selected receipts to '+str(destination))
