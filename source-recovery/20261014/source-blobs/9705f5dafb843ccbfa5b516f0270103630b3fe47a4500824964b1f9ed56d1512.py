"""One-use explicit source/evidence publication preparation; no job or deletion."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
measurement = ROOT/'development/jam-alt-compact-authentic-rhythm-audit.py'
assert not measurement.exists()
raw = (ROOT/'.runtime/audit_compact_authentic_fifth.py').read_bytes()
with measurement.open('xb') as stream:
    stream.write(raw)
assert measurement.read_bytes() == raw
checkpoint = ROOT/'docs/ACTIVE-CHECKPOINT.md'
raw = checkpoint.read_bytes()
old = b'### Current compact publication and authentic trial'
assert raw.count(old) == 1
text = '''### Integrated music-planning epoch: production gate earned

The two separately earned candidates are integrated: set_planner12497B/d6930c18
and automatic_analysis43549B/b8dc5d03. Only local overlap interval checks and
the conservative ten-second sound admission declaration changed. Original
native clock, jobs/grants/caps/models, full maps and complete report identities
remain unchanged. Both permanent regressions retain their original test bodies.
Exact current127source/test pin19585B/db4ae1ce binds113core+14selected tests;
the runtime and development copies match. Historical compact121/source pins
remain historical and must not be rebound or used to admit this source epoch.

Actual production guardacdea7f297ea4ee7a792fc6a6462e460 completed0,
source_inventory_unchanged=true/61.102324342s/307.4765625MiB; selected14modules
collected300 and passed300/0fail/error/skip, XML59.986s. All127 identities
separately matched remotely afterward and four literal copies ended0.
Local pulse staged11GREEN0321 and sound admission staged10GREEN763b were
separate runs; no combined21-case execution is inferred. Registry1063 literal
records retains every prior row; source/evidence update is ready for publication.

The prepared public20 diagnostic reuses exactly the original20 owned14sWAVs
in fixed carrier order, one120.456s/5312110frame case. CURRENT-FREEZE21756B/
d18b955c binds137 source/fixture identities, independently CLEAR. It remains
unexecuted until root completes remote copying and source admission. Fresh
inactive local-pulse pilot default10/alias7 and an authentic diagnostic are
pending; old pilot releases cannot admit new code. No numerical job is running.
No public20 success, authentic mix, Arabic/chorus/universal accuracy or expert
musical acceptance is claimed. Full customer objective remains unfinished.

Seventh cleanup is complete and independently verified:32redundant staging
files/425352logicalB,192retained original physical/hash authorities, zero
directories. Cumulative1152files/209605921logicalB. Exact historical records
are under evidence/cleanup/postceef54b; no physical disk-free delta measured.
Only fresh proven duplicates may be removed after verified publication.

### Published compact epoch and its authentic failure (historical)
'''
newline = b'\r\n' if b'\r\n' in raw else b'\n'
checkpoint.write_bytes(raw.replace(old, text.encode('utf-8').replace(b'\n',newline)))
paths = ['src/djai/set_planner.py','src/djai/automatic_analysis.py',
    'tests/test_local_pulse_planner.py','tests/test_twenty_admission.py',
    'docs/ACTIVE-CHECKPOINT.md','docs/PROGRESS.md','docs/REPOSITORY-TRANSFER.md',
    'evidence/cloud/2026-10-07/README.md','evidence/cloud/2026-10-07/RECEIPTS.json',
    'development/MUSIC-PLANNING-PRODUCTION-PINS.json',
    measurement.relative_to(ROOT).as_posix()]
for folder in ('development/local-pulse-planner-candidate',
               'development/twenty-admission-candidate',
               'development/public-twenty-current-candidate',
               'evidence/cleanup/postceef54b'):
    for path in sorted((ROOT/folder).rglob('*')):
        if path.is_file():
            assert not path.is_symlink() and path.suffix in {'.py','.json','.md','.txt','.xml','.ps1'}
            paths.append(path.relative_to(ROOT).as_posix())
registry = json.loads((ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json').read_bytes())['files']
assert len(registry) == 1063
for row in registry:
    raw = (ROOT/row['tracked_path']).read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest()) == (row['bytes'],row['sha256'])
    if row['tracked_path'].startswith('evidence/cloud/2026-10-08/postceef54b/'):
        paths.append(row['tracked_path'])
assert len(paths) == len(set(paths))
force = [p for p in paths if p.startswith('evidence/cloud/2026-10-08/postceef54b/ci/') and '/verification/' in p]
assert len(force) == 5
ordinary = [p for p in paths if p not in force]
for offset in range(0,len(ordinary),40):
    subprocess.run(['git','add','--',*ordinary[offset:offset+40]],cwd=ROOT,check=True)
subprocess.run(['git','add','-f','--',*force],cwd=ROOT,check=True)
print(json.dumps({'explicit_paths':len(paths),'receipts_checked':len(registry),'force_metadata_paths':force,
    'excluded_unpublished': 'new inactive authentic pilot family remains outside this publication'}))
