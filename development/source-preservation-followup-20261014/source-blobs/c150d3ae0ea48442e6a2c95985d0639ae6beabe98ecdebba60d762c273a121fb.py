"""Run the GitHub-published peak-copy implementation on the accepted WAV."""
from pathlib import Path
import json
import hashlib
import subprocess
from djai.quality import master_peak_copy

root = Path('/tmp/djai-peak-source-20261014')
commit = subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'], text=True).strip()
assert commit == '25895a79fe0328fe981e8564ac95d897c324376d'
assert not subprocess.check_output(['git','-C',str(root),'diff','--name-only'], text=True).strip()
source = Path('/tmp/djai-intro-combined-candidate-20261014/demo-output/one-in-a-million-candidate-20261014/One In A Million - eight bar DJ intro.wav')
receipt = json.loads(Path('/tmp/djai-aaliyah-human-acceptance.json').read_text(encoding='utf-8-sig'))
expected = next(r['sha256'] for r in receipt['audio'] if r['file'].endswith('.wav'))
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()
assert digest(source) == expected
destination = Path('/tmp/djai-aaliyah-peak-minus3-20261014')
result = master_peak_copy(source,destination)
assert result['source_file_bytes_preserved'] and digest(source) == expected
assert result['wav_levels']['true_peak_dbfs'] <= -3.1
assert result['mp3_levels']['true_peak_dbfs'] <= -3.1
result['github_source_commit'] = commit
result['accepted_arrangement_source_sha256'] = expected
result['human_acceptance_receipt_sha256'] = digest(Path('/tmp/djai-aaliyah-human-acceptance.json'))
result['ci_merge_clearance'] = False
(destination/'run-association.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:result[k] for k in ('status','github_source_commit','applied_gain_db','output_sha256')}))
print(json.dumps({'wav_peak':result['wav_levels']['true_peak_dbfs'],'mp3_peak':result['mp3_levels']['true_peak_dbfs']}))
