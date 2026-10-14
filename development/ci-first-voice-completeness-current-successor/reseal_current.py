"""Reseal only the explicit current admissions after actual 4be Base XML.

No historical receipt, baseline epoch, guard, source code or test is edited.
The script stages and validates every planned live identity before writing it.
"""
from pathlib import Path
import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path('/tmp/djai-intro-final-source-integration-4be-20261014')
HEAD = '4be4c2f3f1dde6381b10dd7e5b79ee1b38e35787'
PREFIX = 'development/ci-first-voice-completeness-current-successor'
SOURCE = 'src/djai/intro_selection.py'
TEST = 'tests/test_intro_selection.py'
NEW = {SOURCE: 'a2deb75bf77f14288d15f34f74733495982ebef96b02b793f909612da7f32cf9',
       TEST: 'd1c8db06d28a73fa5b964939f48ef3bc096eb284b18ffe460a57052dad005175'}
OLD = {SOURCE: '43adf8cfdde94fb292f3eae0ddf8634095c98284960c6b70dbb7e81cb791be70',
       TEST: '4b758e6df815eaab4f1d27dffffec63c0ec421a19f65ace0c3056ea21d051602'}
SETUP = 'development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'
PYIN = 'development/pyin-production-ci-candidate/CURRENT-SOURCE-ASSOCIATION.json'
ARABIC = 'development/ci-arabic-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json'
SELECTOR = 'development/ci-selector-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json'
CONNECTED = 'development/ci-connected-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json'
LIBRARY = 'development/adjacent-tempo-set-performance-candidate/CURRENT-SOURCE-ORIGIN.json'
PROCESS = 'development/adjacent-tempo-set-performance-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json'
TWENTY = 'development/adjacent-tempo-set-twenty-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json'
POLICY = 'development/pyin-production-ci-candidate/POLICY.json'
LIVE = [SETUP, PYIN, ARABIC, SELECTOR, CONNECTED, LIBRARY, PROCESS, TWENTY, POLICY]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return {'bytes': len(raw), 'sha256': digest(raw)}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)+'\n').encode()


def main():
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if head != HEAD or subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True):
        raise ValueError('Reseal requires the exact clean published 4be source head.')
    source_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    test_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    if len(source_members) != 121 or len(test_members) != 134:
        raise ValueError('Permanent membership changed.')
    for name, expected in NEW.items():
        if digest((ROOT/name).read_bytes()) != expected:
            raise ValueError('Published canonical bytes changed.')
    receipt_path = ROOT/'.runtime/ci-first-vocal-base-execution/BASE-EXECUTION.json'
    execution = json.loads(receipt_path.read_bytes())
    if (execution['head'] != HEAD or execution['guard_exit_code'] != 0
            or execution['child_exit_code'] != 0 or execution['guard_status'] != 'complete'
            or execution['source_inventory_unchanged'] is not True):
        raise ValueError('Actual exact-head Base execution did not pass.')
    xml = Path(execution['junit_path'])
    if digest(xml.read_bytes()) != execution['junit_sha256']:
        raise ValueError('Base XML changed.')
    cases = list(ET.parse(xml).getroot().iter('testcase'))
    if len(cases) != execution['testcase_elements'] or any(
            c.find('failure') is not None or c.find('error') is not None for c in cases):
        raise ValueError('Base cardinality or outcomes differ.')
    collection = json.loads((ROOT/'.runtime/ci-first-vocal-base-only-collection/COLLECTION.json').read_bytes())
    if collection['head'] != HEAD or collection['exit_code'] != 0:
        raise ValueError('Current collection evidence missing.')
    originals = {name: (ROOT/name).read_bytes() for name in LIVE}
    objects = {name: json.loads(raw) for name, raw in originals.items()}
    if objects[POLICY]['case_counts']['base'] != 1926:
        raise ValueError('Original live Base count is not the inspected predecessor.')
    planned = {}
    mutations = []
    protected_private = {}
    for owner in [PROCESS, TWENTY]:
        for value in objects[owner]['files']:
            if value['path'].startswith('.runtime/'):
                protected_private[(owner, value['path'])] = dict(value)

    def actual(name):
        return planned[name] if name in planned else (ROOT/name).read_bytes()

    def row(container, name):
        if isinstance(container, dict):
            return container[name]
        found = [r for r in container if r.get('path') == name]
        if len(found) != 1:
            raise ValueError('Missing/duplicate explicit identity row: '+name)
        return found[0]

    def change(owner, container, name, *, expected_digest):
        current = row(container, name)
        if current['sha256'] != expected_digest:
            raise ValueError('Original named row differs: '+owner+' / '+name)
        before = {'bytes': current['bytes'], 'sha256': current['sha256']}
        after = identity(actual(name))
        current.update(after)
        mutations.append({'owner': owner, 'subject': name, 'before': before, 'after': after})

    def pair(owner, container):
        for name in [SOURCE, TEST]:
            change(owner, container, name, expected_digest=OLD[name])

    # Only integrated epochs change; baseline and qualification bodies remain literal.
    setup = objects[SETUP]
    change(SETUP, setup['production_epochs']['integrated']['files'], SOURCE, expected_digest=OLD[SOURCE])
    change(SETUP, setup['permanent_test_epochs']['integrated']['files'], TEST, expected_digest=OLD[TEST])
    planned[SETUP] = encode(setup)
    pyin = objects[PYIN]
    change(PYIN, pyin['production_files'], SOURCE, expected_digest=OLD[SOURCE])
    change(PYIN, pyin['permanent_test_files'], TEST, expected_digest=OLD[TEST])
    ref = pyin['setup_current_source_association_reference']
    if ref['path'] != SETUP or {k: ref[k] for k in ['bytes', 'sha256']} != identity(originals[SETUP]):
        raise ValueError('Original setup association reference differs.')
    ref.update(identity(planned[SETUP]))
    planned[PYIN] = encode(pyin)
    for owner in [ARABIC, SELECTOR, CONNECTED, LIBRARY]:
        pair(owner, objects[owner]['files'])
        planned[owner] = encode(objects[owner])
    pair(PROCESS, objects[PROCESS]['files'])
    change(PROCESS, objects[PROCESS]['files'], LIBRARY, expected_digest=digest(originals[LIBRARY]))
    planned[PROCESS] = encode(objects[PROCESS])
    pair(TWENTY, objects[TWENTY]['files'])
    for name in [LIBRARY, PROCESS]:
        change(TWENTY, objects[TWENTY]['files'], name, expected_digest=digest(originals[name]))
    planned[TWENTY] = encode(objects[TWENTY])
    policy = objects[POLICY]
    policy['case_counts']['base'] = len(cases)
    policy['count_provenance'] = (
        f'Fresh exact Base-command execution XML cardinality {len(cases)} for published source {HEAD}; '
        f'XML SHA256 {execution["junit_sha256"]}. Exact workflow collection selected '
        f'{collection["selected_case_count"]} cases with {collection["deselected"]} declared deselections; '
        'execution XML includes module-level collection skips. Original 1926 policy bytes are preserved '
        f'under {PREFIX}/predecessor/{POLICY}.txt. Skip exclusions are unchanged and never PASS. '
        'Cloud software execution is not GitHub CI or merge qualification.')
    planned[POLICY] = encode(policy)
    # Strict full live inventories before any mutation, including nested current DAG rows.
    for owner in [ARABIC, SELECTOR, CONNECTED, LIBRARY, PROCESS, TWENTY]:
        leaves = objects[owner]['files']
        entries = leaves.items() if isinstance(leaves, dict) else ((x['path'], x) for x in leaves)
        for name, value in entries:
            if (owner, name) in protected_private:
                if value != protected_private[(owner, name)] or name in planned:
                    raise ValueError('Protected historical private reference changed.')
                # This is a preserved historical reference, not a new body pass.
                # Cold clones intentionally lack these prior runtime receipts.
                continue
            if {k: value[k] for k in ['bytes', 'sha256']} != identity(actual(name)):
                raise ValueError('Prospective full current inventory differs: '+owner+' / '+name)
    for epoch_key, directory in [('production_epochs', source_members), ('permanent_test_epochs', test_members)]:
        epoch = setup[epoch_key]['integrated']
        if epoch['members'] != directory:
            raise ValueError('Integrated epoch membership differs.')
        for name, value in epoch['files'].items():
            if value.get('path') != name or {k: value[k] for k in ['bytes', 'sha256']} != identity(actual(name)):
                raise ValueError('Integrated source/test row differs.')
    for key in ['production_files', 'permanent_test_files', 'pyin_control_files']:
        for value in pyin[key]:
            if {k: value[k] for k in ['bytes', 'sha256']} != identity(actual(value['path'])):
                raise ValueError('Current pyin association leaf differs.')
    preservation = ROOT/PREFIX
    preservation.mkdir(parents=True, exist_ok=False)
    records = []
    for name, raw in originals.items():
        target = preservation/'predecessor'/(name+'.txt')
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
        if target.read_bytes() != raw:
            raise ValueError('Predecessor preservation differs.')
        records.append({'original_path': name, 'preserved_path': target.relative_to(ROOT).as_posix(), **identity(raw)})
    manifest = {'schema': 'first-voice-current-reseal-predecessor-v1', 'base_commit': HEAD,
                'files': records, 'existing_predecessor_manifest_unchanged': True,
                'historical_qualified_receipts_extended': False}
    (preservation/'PREDECESSOR-MANIFEST.json').write_bytes(encode(manifest))
    for name, raw in planned.items():
        (ROOT/name).write_bytes(raw)
        if (ROOT/name).read_bytes() != raw:
            raise ValueError('Live reseal readback differs.')
    delta = {'schema': 'first-voice-current-reseal-delta-v1', 'status': 'current_source_metadata_resealed_requires_exact_head_ci',
             'base_commit': HEAD, 'files': [{'path': n, 'before': identity(originals[n]), 'after': identity(planned[n])} for n in LIVE],
             'named_identity_updates': mutations, 'actual_base_xml_count': len(cases),
             'actual_base_selected_count': collection['selected_case_count'], 'base_execution_xml_sha256': execution['junit_sha256'],
             'source_membership': 121, 'permanent_test_membership': 134,
             'protected_private_references': [{'owner': owner, **value,
                 'status': 'unchanged_published_historical_reference_body_not_newly_verified'}
                 for (owner, _), value in protected_private.items()],
             'skip_thresholds_and_guards_changed': False, 'historical_qualification_extended': False, 'CI_green': False}
    (preservation/'DELTA.json').write_bytes(encode(delta))
    print(json.dumps(delta))


if __name__ == '__main__':
    main()
