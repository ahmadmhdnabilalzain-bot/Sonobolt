"""Preserve explicit setup/test metadata only; leave binary assets in cloud."""
from pathlib import Path
import hashlib
import json
import shutil
root = Path('/workspaces/djai-engine')
destination = root/'.runtime/cloud-reports/stem-setup-receipts'
destination.mkdir(exist_ok=False)
guards = ('b50429a109354663b4c500714d81f0e8','ab6236e98c93425683410016a70d3c45',
          '012c455143bf4160a69b53a0fdddf804','59598b06932948a5ada2789f4e9c41ac',
          'c7e7c34b861543be9d2941861a7167b1','2acbd8bae9d24dfab1110db839fd9652',
          'b1fb69331a2542da87464ef9e921898e','e984e603be0047d1af05f42e4c488736',
          '9eee958ad70e49c2bf0691b2bb2a5f97','f404b095c9c14c24b2e88da4486dc0c4',
          '9768363cc6a24d96ac6a94ddcb317888','38bc6645f7df40ea9d4a1c6c0eff249f',
          'ac81343bc5324fe8b0e4fa3b00035c1a','ece19f8fcc0e41cd9ac834497839bcec',
          '42d722176bad49e88ead3aa5333b0a75','3cae4e09f0c149f4bcb30d4adf01722f')
sources = [(root/'.runtime/verification'/('guarded-'+key)/'result.json',
            'guarded-'+key+'.json') for key in guards]
checks = ('spleeter-worker-authority-red.xml','spleeter-environment-runtime-worker-green.xml',
          'spleeter-official-sidecar-red.xml','spleeter-official-sidecar-green.xml',
          'spleeter-environment-runtime-worker-final.xml','arabic-diagnostic-red.xml',
          'publication-candidate-scope.xml','spleeter-backend-entry-red.xml')
sources += [(root/'.runtime/cloud-reports'/name,name) for name in checks]
sources += [(root/'.runtime/spleeter-archive-inspection/inventory.json','official-archive-inventory.json'),
            (root/'.runtime/spleeter-4stems-verified/install-manifest.json','actual-model-install.json')]
sources += [(root/'.runtime/spleeter-setup'/name,'setup-'+name)
            for name in ('pip-resolution.json','reviewed.json','wheel-receipt.json','requirements.lock','alias-review.json')]
sources += [(root/'.runtime/verification/guarded-ab6236e98c93425683410016a70d3c45/stderr.txt','official-first-rejection.txt'),
            (root/'.runtime/verification/guarded-ac81343bc5324fe8b0e4fa3b00035c1a/stdout.txt','dependency-check.txt')]
records = []
for source,name in sources:
    if source.is_symlink() or not source.is_file():
        raise ValueError('Explicit receipt unavailable: '+str(source))
    before = source.read_bytes()
    if len(before) > 16*1024**2: raise ValueError('Metadata exceeds budget')
    target = destination/name
    shutil.copyfile(source,target)
    if source.read_bytes() != before or target.read_bytes() != before:
        raise ValueError('Receipt changed during transfer')
    records.append({'remote_source':str(source),'copied_name':name,'bytes':len(before),
                    'sha256':hashlib.sha256(before).hexdigest()})
(destination/'TRANSFER.json').write_text(json.dumps({'records':records},indent=2),encoding='utf-8')
print('Copied '+str(len(records))+' immutable metadata receipts; no weights/wheels/audio.')
