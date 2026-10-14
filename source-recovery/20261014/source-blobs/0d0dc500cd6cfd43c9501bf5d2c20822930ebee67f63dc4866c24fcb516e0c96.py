"""One-use integration after exact causal GREEN, without project imports."""
import ast
import hashlib
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
packet = root/'.runtime/staged-optional-budget-allocation'
report_path = root/'.runtime/cloud-reports/optional-budget-integration.json'
assert not report_path.exists(), 'Do not replay integration.'

def identity(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

freeze = packet/'GREEN-FREEZE.json'
assert identity(freeze) == {'bytes': 7221, 'sha256': 'e749935d1016f66a0fd19ce661ca18d9090b9bcd1112e74098aa9164d2238e3a'}
data = json.loads(freeze.read_bytes())
for field, base in [('files', packet), ('external_files', root)]:
    for name, expected in data[field].items():
        assert identity(base/name) == expected, name
guard = json.loads((root/'.runtime/cloud-reports/optional-budget-allocation-green-guard.json').read_bytes())
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
assert guard['output_directory'].endswith('guarded-00169ffc3c074eae85ff9eb8081d3b07')
for stream in ('stdout', 'stderr'):
    assert identity(root/f'.runtime/cloud-reports/optional-budget-allocation-green-{stream}.txt')['sha256'] == guard[stream+'_sha256']
suite = ET.parse(root/'.runtime/cloud-reports/optional-budget-allocation-green-tests.xml').getroot().find('testsuite')
assert {name: int(suite.attrib[name]) for name in ('tests','failures','errors','skipped')} == {'tests':21,'failures':0,'errors':0,'skipped':0}

test_origin = (packet/'test_optional_budget_allocation.py').read_bytes()
old = b"HERE = Path(__file__).resolve().parent\nROOT = HERE.parents[1]"
new = b"ROOT = Path(__file__).resolve().parents[1]\nHERE = ROOT/'src/djai'"
assert test_origin.count(old) == 1
test_bytes = test_origin.replace(old, new)
def normalized(value):
    tree = ast.parse(value)
    tree.body = [node for node in tree.body if not (isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id in {'HERE','ROOT'} for target in node.targets))]
    return ast.dump(tree, include_attributes=False)
assert normalized(test_bytes) == normalized(test_origin)
test_path = root/'tests/test_optional_budget_allocation.py'
assert not test_path.exists(), 'Do not overwrite another test.'
copies = [(packet/name, root/'src/djai'/name) for name in ('automatic_analysis.py','jobs.py')]
before = {}
for source, target in copies:
    assert target.read_bytes() == (packet/'initial-red'/target.name).read_bytes()
    before[target.relative_to(root).as_posix()] = identity(target)
    ast.parse(source.read_bytes())
ast.parse(test_bytes)
for source, target in copies:
    temporary = target.with_suffix('.optional-budget.tmp')
    assert not temporary.exists()
    temporary.write_bytes(source.read_bytes())
    os.replace(temporary, target)
test_path.write_bytes(test_bytes)
paths = [target for _, target in copies] + [test_path]
pins = {path.relative_to(root).as_posix(): identity(path) for path in paths}
record = {'status':'integrated_exact_earned_candidate_pending_production_gate',
          'candidate_green_guard':guard['output_directory'], 'candidate_green_xml_seconds':suite.attrib['time'],
          'before':before, 'current':pins, 'permanent_test_mapping':'Only ROOT/HERE module constants changed; all other AST nodes identical.',
          'limits':'No local target import, test, numerical/model execution. Integrated production and authentic fit remain unverified.'}
(root/'.runtime/OPTIONAL-BUDGET-PRODUCTION-PINS.json').write_text(json.dumps({'files':pins},indent=2)+'\n',encoding='utf-8')
report_path.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
print(json.dumps(record))
