"""Preserve literal terminal metadata and separately label the unadmitted attempt."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
registry_path = ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json'
registry = json.loads(registry_path.read_bytes())
old = deepcopy(registry['files'])
assert len(old) == 1074 and 'public20_local_pulse_epoch' not in registry
src = ROOT/'.runtime/cloud-reports'
base = ROOT/'evidence/cloud/2026-10-08/posta63c4a9'
def sha(raw): return hashlib.sha256(raw).hexdigest()
def guard(prefix):
    value = json.loads((src/(prefix+'guard.json')).read_bytes())
    assert value['status'] == 'complete' and value['returncode'] == 0
    assert value['source_inventory_unchanged'] is True
    for stream in ('stdout','stderr'):
        assert sha((src/(prefix+stream+'.txt')).read_bytes()) == value[stream+'_sha256']
    return value
public_guard = guard('public-twenty-current-')
result = json.loads((src/'public-twenty-current-result.json').read_bytes())
assert result['status'] == 'complete' and result['frozen_inputs_unchanged'] is True
assert sha((src/'public-twenty-current-protocol.json').read_bytes()) == result['protocol_sha256']
assert sha((src/'public-twenty-current-worker-results.json').read_bytes()) == result['worker_results_sha256']
assert len(result['cases']) == 1
case = result['cases'][0]
assert case['actual_frames'] == case['requested_frames'] == 5312110
assert case['planned_source_count'] == case['prepared_source_count'] == 20
assert case['status'] == case['validation_status'] == 'complete'
assert len(case['actual_source_carrier_checks']) == 20
assert result['cleanup']['cleanup_complete'] and not result['cleanup']['errors']
review_dir = ROOT/'.runtime/public-twenty-terminal-review'
review = json.loads((review_dir/'REVIEW.json').read_bytes())
assert len(review['checks']) == 39 and all(review['checks'].values())
alias_guard = guard('jam-local-pulse-alias7-')
unadmitted_guard = guard('jam-local-pulse-alias7-unadmitted-')
for prefix in ('jam-local-pulse-alias7-', 'jam-local-pulse-alias7-unadmitted-'):
    cases = list(ET.parse(src/(prefix+'tests.xml')).iter('testcase'))
    assert len(cases) == 7 and all(not list(c) for c in cases)
groups = {
    'public-twenty-current': [src/('public-twenty-current-'+s) for s in
       ('guard.json','stdout.txt','stderr.txt','protocol.json','result.json','worker-results.json','worker.log')]
       + [review_dir/'REVIEW.json', review_dir/'REVIEW.md'],
    'jam-local-pulse-alias7': [src/('jam-local-pulse-alias7-'+s) for s in ('guard.json','stdout.txt','stderr.txt','tests.xml')],
    'jam-local-pulse-alias7-unadmitted': [src/('jam-local-pulse-alias7-unadmitted-'+s) for s in ('guard.json','stdout.txt','stderr.txt','tests.xml')]}
prior = {row['tracked_path'] for row in old}
for name, paths in groups.items():
    dest = base/name
    assert not dest.exists()
    dest.mkdir()
    for source in paths:
        raw = source.read_bytes()
        target = dest/source.name
        with target.open('xb') as stream: stream.write(raw)
        assert target.read_bytes() == raw
        rel = target.relative_to(ROOT).as_posix()
        assert rel not in prior
        registry['files'].append({'bytes': len(raw), 'sha256': sha(raw),
            'original_local_path': str(source), 'tracked_path': rel})
def summary(value):
    return {k:value[k] for k in ('status','returncode','source_inventory_unchanged',
        'elapsed_seconds','peak_process_tree_rss_mib','limits')}
registry['public20_local_pulse_epoch'] = {
    'guard': summary(public_guard), 'experiment': result['output_directory'],
    'one_case': '20-source', 'frames': 5312110, 'duration_seconds': 120.456,
    'source_count': 20, 'carrier_checks': 20, 'independent_metadata_checks': 39,
    'postflight_identities': 137,
    'scope': 'Genuine supervised public CLI export with exactly original owned synthetic sources. Partial analyses. No expert DJ, Arabic, chorus or universal musical acceptance. Independent local review does not reopen cloud leaves.'}
registry['local_pulse_alias7'] = {'guard': summary(alias_guard), 'test_cases': 7,
    'xml_seconds': '0.505', 'preflight_and_postflight_identities': 190,
    'scope': 'Properly admitted separate child alias software gate, not authentic-song execution.'}
registry['local_pulse_alias7_unadmitted_attempt'] = {
    'guard': summary(unadmitted_guard), 'test_cases': 7,
    'admission_accepted': False, 'release_authority': False,
    'reason': 'Root dispatched despite failed remote preflight: three runtime metadata copies were missing. Original receipts remained intact. Exact missing copies were restored, 190 preflight passed, then fresh 4232a7 gate ran. dbd6f957 is retained but not used for family release.'}
assert registry['files'][:len(old)] == old
registry_path.write_text(json.dumps(registry,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
paragraph = ('\n## Public twenty-source export and separately admitted child gate\n\n'
    'Actual public20 outer guard e920bb234cf34e298040ce1a0e2c2b9b completed with '
    'return 0 and unchanged source inventory. The single original 20-source case '
    'exported 5,312,110 frames at 44.1 kHz stereo for requested 120.456 seconds, '
    'prepared/planned all 20 tracks and passed all 20 carrier checks. '
    'Observed PID/birth cleanup recorded 203 identities and zero survivors/errors. '
    'Outer guard 239.737750465s /771.64453125 MiB; diagnostic 235.705149578s '
    '/734.14453125 MiB. All137 packet identities matched afterward. '
    'Independent metadata review passed39checks; it checked the frozen driver and '
    'recorded associations, without reopening cloud media or downstream leaves. '
    'All20 analyses were partial. This verifies a synthetic technical customer route; '
    'it does not establish expert DJ performance or broad music understanding.\n\n'
    'Fresh child alias guard4232a7bde98b40fe80df5563b796c8f8 completed0 with unchanged '
    'source inventory:7passed/0fail/error/skip, XML.505s, guard1.611833809s, '
    'sampled peak61.64453125MiB. All190 identities matched before and after this run. '
    'Earlier dbd6f957b657438fb0fc7093691b2bc6 passed its seven tests but root had '
    'dispatched it despite failed preflight due to three missing metadata copies. '
    'It is retained separately and excluded from release authority. After exact '
    'copy restoration, the successful preflight and fresh4232 run earned this gate. '
    'Default10 and alias7 are separate executions. Seventeen literal metadata/review '
    'copies extend the registry to1091, preserving all1074 earlier rows. '
    'The authentic-song trial remains pending; Arabic, chorus and expert quality remain open.\n')
for target in (ROOT/'docs/PROGRESS.md', ROOT/'evidence/cloud/2026-10-07/README.md'):
    with target.open('a',encoding='utf-8',newline='') as stream: stream.write(paragraph)
print(json.dumps({'previous':len(old),'current':len(registry['files']),'new_files':17,'review_checks':39,'public20_status':result['status']}))
