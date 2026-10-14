"""Copy exact final customer receipts after completion; leave audio in cloud."""
from pathlib import Path
import hashlib
import json
import shutil
root = Path('/workspaces/djai-engine')
destination = root/'.runtime/cloud-reports/customer-repeat-final'
destination.mkdir(exist_ok=False)
experiment = root/'benchmarks/autonomous-mix/evaluation-f6019b9121944f5c9b3b780a6cd495d1'
sources = [(experiment/name,name) for name in ('results.json','protocol.json','worker-results.json','worker.log')]
sources += [(root/'.runtime/verification/guarded-2024495ed8514aedb76edb1cffa14cf6/result.json','guard.json')]
records = []
for source, name in sources:
    if source.is_symlink() or not source.is_file():
        raise ValueError('Explicit receipt is unavailable: '+str(source))
    before = source.read_bytes()
    target = destination/name
    shutil.copyfile(source,target)
    if source.read_bytes() != before or target.read_bytes() != before:
        raise ValueError('Receipt changed during transfer')
    records.append({'remote_source':str(source),'copied_name':name,'bytes':len(before),
                    'sha256':hashlib.sha256(before).hexdigest()})
(destination/'TRANSFER.json').write_text(json.dumps({'records':records},indent=2),encoding='utf-8')
print('Copied five final receipts with retained original identities.')
