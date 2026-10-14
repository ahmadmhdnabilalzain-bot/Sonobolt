"""Explicit read/copy list for immutable cloud receipts; no model or media copy."""
from pathlib import Path
import hashlib
import json
import shutil

root = Path('/workspaces/djai-engine')
destination = root/'.runtime/cloud-reports/publication-receipts-bundle'
destination.mkdir(exist_ok=False)
guards = (
    'fd777550d30d440a8f770a517935c5ec',
    'a07de8679f1a4e629df6b036d0c60ccc',
    '1e359c1ef5dd4686ba16420ecd199c5c',
    '19ceaccf90004f288556ed358c81feb2',
    '39e9f1c7b6c74b72a030fbebc73e3a34',
    'c8737313238e47398f5834099dbcb87f',
    '35cb937c216d49b6852f559b554f2a62',
    '4024be14fe374437aaae745a6a52c919',
    'f8aa0a18def445a1ab0abe6ec11f5c2b',
    '88e860ca6baf4ef48d88d3cc9d1c0029',
)
sources = [(root/'.runtime/verification'/('guarded-'+key)/'result.json', 'guarded-'+key+'.json') for key in guards]
experiment = root/'benchmarks/autonomous-mix/evaluation-bbed661e5a2d4e64b4532b7382e97244'
sources += [(experiment/name, 'public-cli-first-'+name) for name in ('results.json','protocol.json','worker-results.json','worker.log')]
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
