"""One-use literal CI and fresh default-loader preservation, stdlib only."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
registry_path = ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json'
registry = json.loads(registry_path.read_bytes())
old = deepcopy(registry['files'])
assert len(old) == 1063 and 'posta63_ci_and_default10' not in registry
base = ROOT/'evidence/cloud/2026-10-08/posta63c4a9'
ci = sorted((base/'ci').rglob('*'))
ci = [p for p in ci if p.is_file()]
assert len(ci) == 7
counts = []
for platform in ('ubuntu-24.04', 'windows-2022'):
    xml = ET.parse(base/'ci'/platform/'verification/base-tests.xml')
    cases = list(xml.iter('testcase'))
    counts.append({'platform': platform, 'cases': len(cases),
                   'failure': sum(c.find('failure') is not None for c in cases),
                   'error': sum(c.find('error') is not None for c in cases),
                   'skipped': sum(c.find('skipped') is not None for c in cases)})
    assert counts[-1] == {'platform': platform, 'cases': 1523,
                         'failure': 0, 'error': 0, 'skipped': 12}
source = ROOT/'.runtime/cloud-reports'
names = ['jam-local-pulse-default10-'+suffix for suffix in
         ('guard.json', 'stdout.txt', 'stderr.txt', 'tests.xml')]
guard = json.loads((source/names[0]).read_bytes())
assert guard['status'] == 'complete' and guard['returncode'] == 0
assert guard['source_inventory_unchanged'] is True
for kind in ('stdout', 'stderr'):
    assert hashlib.sha256((source/('jam-local-pulse-default10-'+kind+'.txt')).read_bytes()).hexdigest() == guard[kind+'_sha256']
cases = list(ET.parse(source/names[3]).iter('testcase'))
assert len(cases) == 10 and all(not list(c) for c in cases)
dest = base/'jam-local-pulse-default10'
assert not dest.exists()
dest.mkdir()
for name in names:
    raw = (source/name).read_bytes()
    with (dest/name).open('xb') as stream:
        stream.write(raw)
    assert (dest/name).read_bytes() == raw
new = ci + [dest/name for name in names]
prior_paths = {r['tracked_path'] for r in old}
for path in new:
    raw = path.read_bytes()
    rel = path.relative_to(ROOT).as_posix()
    assert rel not in prior_paths
    registry['files'].append({'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                             'original_local_path': str(path if path in ci else source/path.name),
                             'tracked_path': rel})
registry['posta63_ci_and_default10'] = {
    'commit': 'a63c4a9ef0c7097d9e36e31fc131e621c2c1550f',
    'ci_run': 37797446611, 'ci_outcomes': counts,
    'canceled_duplicate': 37797445320,
    'default10_guard': {k: guard[k] for k in ('status','returncode','source_inventory_unchanged',
        'elapsed_seconds','peak_process_tree_rss_mib','limits')},
    'default10_tests': 10, 'default10_xml_seconds': '0.726',
    'postflight_packet_identities': 180,
    'scope': 'Selected base CI and fresh inactive default-loader software gate. Canceled duplicate is separate. No authentic-song or expert musical acceptance.'}
assert registry['files'][:len(old)] == old
registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True)+'\n', encoding='utf-8')
paragraph = ('\n## Published a63 source checks and fresh default loader\n\n'
    'Source commit a63c4a9ef0c7097d9e36e31fc131e621c2c1550f passed GitHub run '
    '37797446611. Both Linux and Windows collected 1,523 cases: 1,511 passed, '
    '12 skipped and zero failures/errors. XML times were 131.912s and 193.607s. '
    'Both new planner and admission regressions passed. Five optional jobs were skipped; '
    'learned-model, public and native gates were not selected. The canceled duplicate '
    '37797445320 remains a separate observation.\n\n'
    'Fresh default-loader guard b9fddc4493764d5c818c4c17bd7a87d3 completed with return 0 '
    'and unchanged source inventory: 10 passed, zero failures/errors/skips; XML 0.726s, '
    'guard 1.6122937859981903s, sampled peak 124.21484375 MiB. All 180 frozen packet '
    'identities separately matched afterward. This earns launcher release preparation; '
    'the alias gate and authentic-song execution remain separate. Eleven literal metadata '
    'files extend the registry to 1,074 while preserving all earlier 1,063 rows. '
    'No universal, Arabic, chorus or expert DJ acceptance follows.\n')
for target in (ROOT/'docs/PROGRESS.md', ROOT/'evidence/cloud/2026-10-07/README.md'):
    with target.open('a', encoding='utf-8', newline='') as stream:
        stream.write(paragraph)
print(json.dumps({'previous': len(old), 'current': len(registry['files']), 'new_files': len(new), 'ci': counts, 'default10_passes': 10}))
