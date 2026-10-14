"""One-use integration of the exact earned compact-persistence candidate."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
packet = root/'.runtime/staged-compact-analysis'
record_path = root/'.runtime/cloud-reports/compact-analysis-integration.json'
assert not record_path.exists(), 'Do not replay integration.'

def identity(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

freeze = packet/'GREEN-FREEZE.json'
assert identity(freeze) == {'bytes': int(sys.argv[1]), 'sha256': sys.argv[2]}
data = json.loads(freeze.read_bytes())
for field, base in [('files', packet), ('external_files', root)]:
    for name, expected in data[field].items():
        assert identity(base/name) == expected, name
guard = json.loads((root/'.runtime/cloud-reports/compact-analysis-green-guard.json').read_bytes())
assert guard['status'] == 'complete' and guard['returncode'] == 0
assert guard['source_inventory_unchanged'] is True
assert guard['output_directory'].endswith('guarded-'+sys.argv[3])
for stream in ('stdout', 'stderr'):
    assert identity(root/f'.runtime/cloud-reports/compact-analysis-green-{stream}.txt')['sha256'] == guard[stream+'_sha256']
suite = ET.parse(root/'.runtime/cloud-reports/compact-analysis-green-tests.xml').getroot().find('testsuite')
assert {name: int(suite.attrib[name]) for name in ('tests','failures','errors','skipped')} == {'tests':11,'failures':0,'errors':0,'skipped':0}
origin = (packet/'test_compact_analysis.py').read_bytes()
assert origin == (packet/'initial-red/test_compact_analysis.py').read_bytes()
old = b'HERE = Path(__file__).resolve().parent\nROOT = HERE.parents[1]'
new = b"ROOT = Path(__file__).resolve().parents[1]\nHERE = ROOT/'src/djai'"
assert origin.count(old) == 1
permanent = origin.replace(old, new)
def normalized(raw):
    tree = ast.parse(raw)
    tree.body = [node for node in tree.body if not (isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id in {'HERE','ROOT'} for target in node.targets))]
    return ast.dump(tree, include_attributes=False)
assert normalized(permanent) == normalized(origin)
test_path = root/'tests/test_compact_analysis.py'
assert not test_path.exists()
copies = [(packet/name, root/'src/djai'/name) for name in ('automatic_analysis.py','mix_job.py')]
before = {}
for source, target in copies:
    assert target.read_bytes() == (packet/'initial-red'/target.name).read_bytes()
    before[target.relative_to(root).as_posix()] = identity(target)
    ast.parse(source.read_bytes())
ast.parse(permanent)
for source, target in copies:
    temporary = target.with_suffix('.compact-analysis.tmp')
    assert not temporary.exists()
    temporary.write_bytes(source.read_bytes())
    os.replace(temporary, target)
test_path.write_bytes(permanent)
current = {path.relative_to(root).as_posix(): identity(path) for path in [*[target for _,target in copies],test_path]}
record = {'status':'exact_earned_candidate_integrated_pending_production_gate','candidate_guard':guard['output_directory'], 'before':before,'current':current,'test_mapping':'Only ROOT/HERE constants changed; all other AST nodes equal. No local imports or tests.'}
record_path.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
print(json.dumps(record))
