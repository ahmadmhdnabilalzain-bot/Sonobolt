"""Bind test-only QA successor to byte-identical audio implementation."""
from pathlib import Path
import json,hashlib,subprocess
audio=Path('/tmp/djai-intro-combined-candidate-20261014')
qa=Path('/tmp/djai-intro-candidate-qa-20261014')
old=json.loads((audio/'SOURCE-FREEZE.json').read_text())
actual={p.relative_to(qa).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((qa/'src/djai').glob('*.py'))}
assert actual==old['source_files_sha256']
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=qa,text=True).strip()
assert head=='ac8ccd3db2e05f7cd96a77cd52224bf923843c99'
assert not subprocess.check_output(['git','status','--porcelain','--','src','tests'],cwd=qa,text=True).strip()
f={'status':'frozen_unpublished_qa_candidate','candidate_commit':head,'audio_candidate_commit':old['candidate_commit'],
   'audio_implementation_byte_identity':True,'source_files_sha256':actual,'published':False,'ci_qualified':False,
   'professional_qualified':False}
with (qa/'SOURCE-FREEZE.json').open('x') as stream:json.dump(f,stream,indent=2)
print(json.dumps({'status':f['status'],'candidate_commit':head,'audio_implementation_byte_identity':True}))
