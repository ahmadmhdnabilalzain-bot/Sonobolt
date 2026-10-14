"""One-use exact promotion of two separately earned repairs; stdlib only."""
import ast
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT/'.runtime/MUSIC-PLANNING-PRODUCTION-PINS.json'
assert not PIN.exists(), 'One-use integration; do not replay.'

def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def verified_candidate(prefix, count):
    folder = ROOT/'.runtime/cloud-reports'
    guard = json.loads((folder/(prefix+'-guard.json')).read_bytes())
    assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
    cases = list(ET.fromstring((folder/(prefix+'-tests.xml')).read_bytes()).iter('testcase'))
    assert len(cases) == count and all(all(c.find(k) is None for k in ('failure','error','skipped')) for c in cases)

verified_candidate('local-pulse-planner-green', 11)
verified_candidate('twenty-admission-green', 10)
prior = json.loads((ROOT/'.runtime/COMPACT-ANALYSIS-PRODUCTION-PINS.json').read_bytes())
for name, expected in prior['files'].items():
    assert identity(ROOT/name) == expected, name
assert len([name for name in prior['files'] if name.startswith('src/')]) == 113
for folder in ('local-pulse-planner-candidate', 'twenty-admission-candidate'):
    path = ROOT/'development'/folder/'ARCHIVE-FREEZE.json'
    archive = json.loads(path.read_bytes())
    for key, base in (('files',path.parent), ('external_files',ROOT)):
        for name, expected in archive.get(key,{}).items():
            assert identity(base/name) == expected, name
changes = {
 'src/djai/set_planner.py': ('development/local-pulse-planner-candidate/set_planner.py', 12497, 'd6930c18eb3b21454b70c2ad61799ceb298502d59aed4f5c031892a9e6cd4267'),
 'src/djai/automatic_analysis.py': ('development/twenty-admission-candidate/originals/automatic_analysis.py', 43549, 'b8dc5d03a875ab8b06031d40e7f4abd7f1e937685d90a1176b17a79a8349e7f7')}
for target, (candidate, length, sha) in changes.items():
    assert identity(ROOT/candidate) == {'bytes': length, 'sha256': sha}
    ast.parse((ROOT/candidate).read_bytes())
assert (ROOT/'tests/test_local_pulse_planner.py').is_file() and (ROOT/'tests/test_twenty_admission.py').is_file()
for target, (candidate, _, _) in changes.items():
    (ROOT/target).write_bytes((ROOT/candidate).read_bytes())
files = dict(prior['files'])
for name in changes:
    files[name] = identity(ROOT/name)
selection = prior['test_selection']+[
    'tests/test_local_pulse_planner.py','tests/test_twenty_admission.py',
    'tests/test_set_planner.py','tests/test_scheduled_render.py',
    'tests/test_technique_selection.py','tests/test_candidate_proposals.py']
assert len(selection) == len(set(selection)) == 14
for name in selection:
    ast.parse((ROOT/name).read_bytes())
    files[name] = identity(ROOT/name)
assert len(files) == 127
for name, expected in files.items():
    assert identity(ROOT/name) == expected
value = {'status': 'two_separate_candidate_greens_integrated_production_gate_pending',
    'files': files, 'test_selection': selection,
    'changed_core': list(changes),
    'limits': 'Exact two-source promotion and static syntax only. Fresh fourteen-module production regression and real public/authentic runs remain pending.'}
raw = (json.dumps(value, indent=2, sort_keys=True)+'\n').encode('utf-8')
with PIN.open('xb') as stream:
    stream.write(raw)
copy = ROOT/'development/MUSIC-PLANNING-PRODUCTION-PINS.json'
with copy.open('xb') as stream:
    stream.write(raw)
print(json.dumps({'changed_core': list(changes), 'pin_bytes': len(raw), 'pin_sha256': hashlib.sha256(raw).hexdigest(), 'files':127, 'test_modules':14}))
