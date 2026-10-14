"""Preserve literal separately earned RED/GREEN metadata, without project imports."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
mode = sys.argv[1]
assert mode in ('red', 'green', 'production')
family = sys.argv[2] if len(sys.argv) > 2 else 'local-pulse-planner'
assert family in ('local-pulse-planner', 'twenty-admission', 'music-planning')
assert family != 'music-planning' or mode == 'production'
prefix = family+'-'+mode
source = ROOT/'.runtime/cloud-reports'
destination = ROOT/'evidence/cloud/2026-10-08/postceef54b'/prefix
assert not destination.exists()
names = [prefix+'-guard.json', prefix+'-stdout.txt', prefix+'-stderr.txt', prefix+'-tests.xml']
guard = json.loads((source/names[0]).read_bytes())
tests = ET.fromstring((source/names[3]).read_bytes())
cases = list(tests.iter('testcase'))
outcomes = {kind: sum(c.find(kind) is not None for c in cases) for kind in ('failure', 'error', 'skipped')}
assert not outcomes['error'] and not outcomes['skipped']
if mode == 'red':
    assert guard['status'] == 'failed' and guard['returncode'] == 1
    assert len(cases) == (11 if family == 'local-pulse-planner' else 10) and outcomes['failure'] == (3 if family == 'local-pulse-planner' else 5)
    if family == 'local-pulse-planner':
        assert all('Local pulse irregularity requires a different transition policy.' in c.find('failure').text for c in cases if c.find('failure') is not None)
    else:
        assert {c.attrib['name'] for c in cases if c.find('failure') is not None} == {
            'test_sound_declares_conservative_ten_second_admission_policy',
            'test_twenty_track_short_sound_grant_defers_before_worker[0.0-2.0]',
            'test_twenty_track_short_sound_grant_defers_before_worker[40.0-1.75]',
            'test_twenty_track_short_sound_grant_defers_before_worker[100.0-1.375]',
            'test_last_resource_observation_cost_cannot_reauthorize_short_sound_grant'}
else:
    assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
    assert not outcomes['failure'] and (len(cases) == (11 if family == 'local-pulse-planner' else 10) if mode == 'green' else len(cases) > 11)
    if family == 'music-planning':
        assert len(cases) == 300
for kind, name in (('stdout', names[1]), ('stderr', names[2])):
    expected = guard.get(kind+'_sha256')
    if expected is not None:
        assert hashlib.sha256((source/name).read_bytes()).hexdigest() == expected
registry_path = ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json'
registry = json.loads(registry_path.read_bytes())
old = deepcopy(registry['files'])
key = family.replace('-', '_')+'_'+mode
assert key not in registry
destination.mkdir()
new = []
for name in names:
    raw = (source/name).read_bytes()
    with (destination/name).open('xb') as stream:
        stream.write(raw)
    assert (destination/name).read_bytes() == raw
    row = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
           'original_local_path': str(source/name), 'tracked_path': (destination/name).relative_to(ROOT).as_posix()}
    assert row['tracked_path'] not in {r['tracked_path'] for r in old}
    new.append(row)
registry['files'].extend(new)
registry[key] = {'guard': {k: guard[k] for k in ('status', 'returncode', 'elapsed_seconds',
    'peak_process_tree_rss_mib', 'minimum_sampled_available_memory_mib', 'limits')},
    'source_inventory_unchanged': guard.get('source_inventory_unchanged'),
    'test_cases': len(cases), 'outcomes': outcomes,
    'xml_seconds': [s.attrib['time'] for s in tests.iter('testsuite')],
    'scope': ('Integrated fourteen-module production software gate.' if family == 'music-planning' else 'Causal tiny owned-media technical path.' if family == 'local-pulse-planner' else
              'Declared conservative sound startup policy and controlled genuine adapter/owned-worker failure boundaries; no models, audio, or actual twenty-track execution.')+' No Arabic, universal genre or artistic acceptance.'}
assert registry['files'][:len(old)] == old
registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True)+'\n', encoding='utf-8')
passed = len(cases)-sum(outcomes.values())
text = ('\n## '+family.replace('-', ' ').capitalize()+' '+mode+' technical gate ('+str(len(registry['files']))+' receipts)\n\n'
    + 'Actual guard '+Path(guard['output_directory']).name.removeprefix('guarded-')+' '+guard['status']
    + ' return '+str(guard['returncode'])+'; '+str(len(cases))+' cases: '+str(passed)+' passed, '
    +str(outcomes['failure'])+' failed, zero errors/skips. Exact XML '+','.join(s.attrib['time'] for s in tests.iter('testsuite'))
    +'s; guard '+str(guard['elapsed_seconds'])+'s, sampled peak '+str(guard['peak_process_tree_rss_mib'])+' MiB. '
    + (('The three failures are exactly the original whole-track veto in the two out-of-overlap and nearby-exit cases. Eight controls pass. The failed guard has no final unchanged-source assertion; separate122 frozen identities matched afterward. This earns a staged repair only.' if mode == 'red' else
       'The successful guard records unchanged launch-source inventory. This verifies the explicitly exercised source-bound geometry, local interval/pair checks and real tiny-media renderer; it does not establish authentic song performance or musical quality.') if family == 'local-pulse-planner' else
       ('Five failures are the sound minimum declaration, three short-grant admissions and final resource-observation cost. Five fitting/unknown/fatal owned-worker controls pass. Failed guard has no final unchanged-source assertion; separate original packet and116external pins matched. This earns only a staged scheduling policy change.' if mode == 'red' else
        'The successful guard records unchanged launch-source inventory. This checks conservative ten-second sound admission while retaining fitting grants and genuine owned-worker fatal cleanup. Ten seconds is policy, not a measured startup guarantee; no actual twenty-track run is claimed.'))
    +'\n\nFour literal metadata copies preserve this separate run; all '+str(len(old))+' earlier receipt rows remain unchanged. '
    +'No universal genre, Arabic, chorus, learned-beat or expert-DJ acceptance follows.\n\n'
    +'[Exact XML](../2026-10-08/postceef54b/'+prefix+'/'+names[3]+').\n')
if family == 'music-planning':
    text = ('\n## Integrated music planning production gate (300 passes; '+str(len(registry['files']))+' receipts)\n\n'
       'Actual guard '+Path(guard['output_directory']).name.removeprefix('guarded-')+' completed0/source_inventory_unchanged=true. '
       'Fourteen selected modules collected300cases: all300passed, zero failures/errors/skips; exact XML59.986s. '
       'Guard61.102324342005886s, sampled process-tree peak307.4765625MiB. '
       'The new production planner and conservative sound-admission declaration are integrated. '
       'Both permanent regressions ran alongside existing planner/renderer/selector/proposal, compact persistence, automatic analysis and supervised mix-job regressions. '
       'All127 source/test pin rows separately matched afterward.\n\n'
       'Four literal metadata copies retain this run and all1059earlier registry rows unchanged. '
       'This is selected software verification. A fresh actual public20 export and authentic-song diagnostic remain pending; '
       'Arabic, chorus recognition, universal music understanding and expert-DJ quality remain unaccepted.\n\n'
       '[Exact production XML](../2026-10-08/postceef54b/'+prefix+'/'+names[3]+').\n')
readme = ROOT/'evidence/cloud/2026-10-07/README.md'
with readme.open('a', encoding='utf-8', newline='') as stream:
    stream.write(text)
progress = ROOT/'docs/PROGRESS.md'
with progress.open('a', encoding='utf-8', newline='') as stream:
    stream.write(text.replace('../2026-10-08/postceef54b/', '../evidence/cloud/2026-10-08/postceef54b/'))
print(json.dumps({'mode': mode, 'previous_receipts': len(old), 'new_receipts': len(registry['files']), 'literal_files': len(new), 'outcomes': outcomes}))
