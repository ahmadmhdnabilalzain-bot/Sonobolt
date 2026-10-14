import json
import os
from pathlib import Path
import sys
root = Path('/tmp/djai-el-haraka-intro-20261014')
sys.path.insert(0,str(root/'src'))
os.environ['PYTHONPATH'] = str(root/'src')
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
from djai.cache import file_hash
from djai.jobs import run_worker
from djai.intro_preparation import grid_from_report, prepare_intro
separation_path = next((root/'output/analysis').rglob('separation.json'))
separation = json.loads(separation_path.read_text())
original = root/'source.mp3'
assert file_hash(original) == separation['source_sha256']
drums = next(row for row in separation['stems'] if row['name'] == 'drums')
path = Path(drums['path'])
assert file_hash(path) == drums['sha256']
report = run_worker(path,root/'drum-grid-analysis',module='djai.intro_rhythm_worker',
                    result_name='intro-rhythm.json',parameters={},timeout_seconds=600,memory_mib=3072)
grid = grid_from_report(report,44100)
assert report['source_sha256'] == drums['sha256']
grid['rhythm_input_sha256'] = drums['sha256']
grid['source_sha256'] = separation['source_sha256']
grid['lineage'] = {'rhythm_input':'source-separated drums', 'separation_sha256':file_hash(separation_path),
                   'source_sha256':file_hash(original), 'drums_sha256':file_hash(path),
                   'rhythm_result_sha256':file_hash(Path(report['result_path']))}
assert file_hash(path) == drums['sha256']
grid_path = root/'drum-grid.json'
assert not grid_path.exists()
grid_path.write_text(json.dumps(grid,indent=2))
print(json.dumps({'grid_status':grid['status'],'reason':grid.get('reason'),'bpm':report['analysis']['rhythm']['bpm']}),flush=True)
if grid['status'] != 'estimated':
    raise ValueError('Drum-derived grid remains unsupported; no threshold relaxed.')
result = prepare_intro(original,root/'recovered-output',separation_path=separation_path,grid_path=grid_path)
(root/'recovered-result.json').write_text(json.dumps(result,indent=2))
print(json.dumps({'preparation_status':result['preparation_status'],'selection':result['selection']}),flush=True)
