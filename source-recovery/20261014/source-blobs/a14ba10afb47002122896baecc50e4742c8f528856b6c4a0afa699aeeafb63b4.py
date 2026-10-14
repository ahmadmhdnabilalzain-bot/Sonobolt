"""Record physical JSON sizes and source hashes without emitting musical text."""
import hashlib
import json
from pathlib import Path

root = Path.cwd()
folder = root/'.runtime/verification/guarded-5e3c13382b7f4eb98ff677a39b40a3fa'
guard = json.loads((folder/'result.json').read_bytes())
assert guard['status'] == 'failed' and guard['returncode'] == 2
def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda:stream.read(1024**2),b''):
            value.update(part)
    return value.hexdigest()
rows = [{'path':str(path),'bytes':path.stat().st_size,'sha256':sha(path)}
        for path in sorted((folder/'worker').glob('**/*.json'))
        if path.stat().st_size > 16*1024**2 or path.name == 'analysis.json']
expected = guard['source_hashes_at_launch']
errors = [name for name, identity in expected.items() if sha(Path(name)) != identity]
result = {'guard':str(folder),'status':'read_only_terminal_size_and_source_audit',
          'oversized_or_analysis_json':rows,'source_hashes_checked':len(expected),
          'source_hash_errors':errors,'limits':'File size and hashes only; no transcript, gold, musical correctness or successful mix claim.'}
path = root/'.runtime/cloud-reports/jam-budget-authentic-fourth-size-audit.json'
assert not path.exists()
path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result))
