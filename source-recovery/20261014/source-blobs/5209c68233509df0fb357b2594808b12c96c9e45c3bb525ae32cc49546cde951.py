"""Build inactive source/metadata only; never import or invoke installer/targets/tests."""
import ast
import hashlib
import json
import math
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
OUT = ROOT/'.runtime/discovery-retention-tmp-installation-successor'
PACKET = OUT/'packet'
ATTEMPT = '63c74c9931c14472b6014290c90b6e79'
TMP = '/tmp/djai-discovery-retention-'+ATTEMPT
WORK = '/workspaces/djai-engine'
PREVIOUS = ROOT/'.runtime/discovery-retention-canonical-installation-preparation'
OLD_CONTROLS = ROOT/'development/automatic-discovery-proof-reuse-canonical-controls'
PRIVATE = 'development/automatic-discovery-proof-reuse-retention-successor'
ORIGINAL = PRIVATE+'/automatic_analysis.original.py.txt'
CANDIDATE = PRIVATE+'/automatic_analysis.py'
BEFORE_PATH = 'inputs/BEFORE-EPOCH.json'
owned = []

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def row(path, data):
    return {'path': path, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def put(name, data):
    if not isinstance(data, bytes):
        data = encode(data)
    destination = PACKET/name
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('xb') as stream:
        stream.write(data)
    owned.append(name)
    return row(name, data)

def read_json(path):
    return json.loads(path.read_bytes())

def functions(data):
    return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(data).body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}

def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)

assert not PACKET.exists(), 'Do not overwrite an already frozen source packet'
old_installer = (PREVIOUS/'install_once.py').read_bytes()
old_tests = (OLD_CONTROLS/'test_discovery_proof_reuse.py').read_bytes()
assert row('', old_installer)['sha256'] == '831761dde30b085e9e916d921d68292b3f7b1e6f3f640f91e714255236225d7e'
assert row('', old_tests)['sha256'] == 'fe0cd7bdac431e22af13eccff2abbb5f1017bcd4947747f5df5d378b31d7d755'
original_ref = row(ORIGINAL, (ROOT/ORIGINAL).read_bytes())
candidate_ref = row(CANDIDATE, (ROOT/CANDIDATE).read_bytes())
assert (original_ref['bytes'], original_ref['sha256']) == (77008, 'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb')
assert (candidate_ref['bytes'], candidate_ref['sha256']) == (85159, '2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114')
prior_inputs = {
    'inputs/prior/ORIGINAL-INSTALLER.py.txt': PREVIOUS/'install_once.py',
    'inputs/prior/ORIGINAL-CONTROLS.py.txt': OLD_CONTROLS/'test_discovery_proof_reuse.py',
    'inputs/prior/PRIVATE-QUALIFIED.json': ROOT/'.runtime/discovery-retention262-actual/QUALIFIED.json',
    'inputs/prior/RETENTION-SOURCE-REVIEW.json': ROOT/'.runtime/automatic-discovery-proof-reuse-independent/RETENTION262-SOURCE-REVIEW.json',
    'inputs/prior/PLAN.json': ROOT/'.runtime/discovery-retention-canonical-integration-preparation/PLAN.json',
    'inputs/prior/PRIVATE-SOURCE-FREEZE.json': ROOT/PRIVATE/'SOURCE-FREEZE.json',
    'inputs/prior/PRIVATE-CONTROLS.py.txt': ROOT/PRIVATE/'test_discovery_proof_reuse.py',
}
pins = {name: put(name, path.read_bytes()) for name, path in prior_inputs.items()}
controls_metadata = ('controls/CONTROL-MANIFEST.json', 'controls/README.md',
                     'controls/test_discovery_proof_reuse.py',
                     'inputs/prior/PRIVATE-CONTROLS.py.txt', 'inputs/prior/PRIVATE-SOURCE-FREEZE.json',
                     'inputs/prior/PRIVATE-QUALIFIED.json')
test_text = old_tests.decode()
test_text = replace_once(test_text, 'ROOT = HERE.parents[1]',
    f"ROOT = Path({WORK!r})\nTMP_ROOT = Path({TMP!r})\nORIGINAL = ROOT/{ORIGINAL!r}\nMETADATA_PATHS = {controls_metadata!r}")
test_text = replace_once(test_text, "    frozen = _hold(HERE/'SOURCE-FREEZE.json')",
    "    assert HERE == TMP_ROOT/'controls' and HERE.resolve(strict=True) == HERE\n"
    "    assert ROOT.resolve(strict=True) == ROOT and TMP_ROOT.resolve(strict=True) == TMP_ROOT\n"
    "    frozen = _hold(HERE/'SOURCE-FREEZE.json')")
test_text = replace_once(test_text, "    for row in rows:\n        proof = _hold(ROOT/row['path'])",
    "    assert freeze['metadata_root'] == str(TMP_ROOT)\n"
    "    assert {r['path'] for r in rows} == set(METADATA_PATHS) | {ORIGINAL.relative_to(ROOT).as_posix()}\n"
    "    for row in rows:\n"
    "        if row['path'] in METADATA_PATHS:\n"
    "            path = TMP_ROOT/row['path']\n"
    "        else:\n"
    "            assert row['path'] == ORIGINAL.relative_to(ROOT).as_posix()\n"
    "            path = ORIGINAL\n"
    "        proof = _hold(path)")
test_text = replace_once(test_text, "    assert epoch_path.is_absolute() and epoch_path.is_relative_to(ROOT/'.runtime')",
    f"    assert epoch_path == TMP_ROOT/'attempt-{ATTEMPT}/CURRENT-EPOCH.json'")
test_text = replace_once(test_text, "Path(r['path']).relative_to(HERE.relative_to(ROOT)).as_posix()",
    "Path(r['path']).relative_to('controls').as_posix()")
test_text = replace_once(test_text, "original = _load('_discovery_reuse_original', HERE/'automatic_analysis.original.py.txt', monkeypatch)",
    "assert _hold(ORIGINAL) == next(p for p in held if p[0] == ORIGINAL)\n"
    "    original = _load('_discovery_reuse_original', ORIGINAL, monkeypatch)")
test_ref = put('controls/test_discovery_proof_reuse.py', test_text.encode())
old_ast, new_ast = functions(old_tests), functions(test_text)
cases = [name for name in old_ast if name.startswith('test_')]
assert len(cases) == 10 and all(old_ast[name] == new_ast[name] for name in cases)
assert [name for name in old_ast if old_ast[name] != new_ast[name]] == ['subject']
manifest = read_json(OLD_CONTROLS/'CONTROL-MANIFEST.json')
manifest['attempt'] = ATTEMPT
manifest['test_reference'] = test_ref
manifest['original_subject_reference'] = original_ref
manifest['historical_private_qualification'] = pins['inputs/prior/PRIVATE-QUALIFIED.json']
manifest['predecessor_freeze'] = pins['inputs/prior/PRIVATE-SOURCE-FREEZE.json']
manifest['metadata_root'] = TMP
manifest['required_epoch_path'] = TMP+'/attempt-'+ATTEMPT+'/CURRENT-EPOCH.json'
manifest['command'] = [WORK+'/.venv/bin/python', '-B', WORK+'/scripts/run_guarded_check.py',
    '--minimum-launch-mib', '1536', '--', WORK+'/.venv/bin/python', '-B', '-m', 'pytest', '-q',
    TMP+'/controls/test_discovery_proof_reuse.py', '--rootdir='+TMP, '-p', 'no:cacheprovider',
    '--basetemp='+TMP+'/control-runtime-'+ATTEMPT,
    '--junitxml='+TMP+'/canonical-controls-'+ATTEMPT+'.xml']
manifest['fresh_paths_must_be_absent'] = [TMP+'/control-runtime-'+ATTEMPT, TMP+'/canonical-controls-'+ATTEMPT+'.xml']
for case in manifest['expected_cases']:
    case['classname'] = 'controls.test_discovery_proof_reuse'
controls_manifest = put('controls/CONTROL-MANIFEST.json', manifest)
controls_readme = put('controls/README.md', (
    '# Inactive fixed-TMP canonical controls\n\n'
    'All ten complete test-case ASTs and non-fixture helpers/classes are unchanged from '
    'the preserved canonical controls. Only subject fixture path routing and explicit fixed roots differ. '
    'The actual canonical djai.automatic_analysis is required; no private candidate fallback. '
    'The preserved comparator remains the existing private original77008, pinned in the freeze.\n\n'
    f'The only admissible epoch is {TMP}/attempt-{ATTEMPT}/CURRENT-EPOCH.json, with exact root-supplied '
    'DJAI_DISCOVERY_EPOCH_BYTES/SHA256. Full116 production/126 permanent-test membership, bytes, '
    'file identity and ancestor checks remain before and after each case. '
    'The future guarded command places scratch/JUnit in this fixed TMP root and disables pytest cache writes. '
    'No control collection or execution occurred. Existing resource limits remain unchanged.\n').encode())
controls_freeze_value = {
    'schema': 'automatic-discovery-canonical-controls-source-freeze-v1',
    'status': 'held_source_only_requires_root_current_epoch', 'activation': False,
    'metadata_root': TMP, 'canonical_subject_reference': manifest['subject_reference'],
    'owned_files': [test_ref, controls_manifest, controls_readme],
    'external_files': [original_ref, pins['inputs/prior/PRIVATE-CONTROLS.py.txt'],
                       pins['inputs/prior/PRIVATE-SOURCE-FREEZE.json'], pins['inputs/prior/PRIVATE-QUALIFIED.json']],
    'row_count': 7, 'parent_associations_not_rebased': True, 'whole_current_epoch_is_required_separately': True,
}
controls_freeze = put('controls/SOURCE-FREEZE.json', controls_freeze_value)
epoch = read_json(PREVIOUS/'EPOCH-CONTRACT.json')
epoch['runtime_input'] = f'Root must freshly capture exact full116/126 before epoch into {TMP}/{BEFORE_PATH}; supply its exact length/SHA. This source packet contains no BEFORE-EPOCH.json.'
epoch['exact_future_input_path'] = TMP+'/'+BEFORE_PATH
epoch['exact_future_output_path'] = manifest['required_epoch_path']
epoch_ref = put('inputs/EPOCH-CONTRACT.json', epoch)
proposal = read_json(PREVIOUS/'SOURCE-PROPOSAL.json')
proposal.update({'canonical_controls_freeze': controls_freeze, 'canonical_controls_manifest': controls_manifest,
    'epoch_contract': epoch_ref, 'historical_private_qualification': pins['inputs/prior/PRIVATE-QUALIFIED.json'],
    'original': original_ref, 'proposed': candidate_ref,
    'plan_reference': pins['inputs/prior/PLAN.json'], 'retention_source_review': pins['inputs/prior/RETENTION-SOURCE-REVIEW.json'],
    'metadata_root': TMP, 'original_source_operator': pins['inputs/prior/ORIGINAL-INSTALLER.py.txt'],
    'original_controls_source': pins['inputs/prior/ORIGINAL-CONTROLS.py.txt'],
    'disk_scope': 'Only same-parent85159-byte stage is newly written in workspace; metadata/backup/epochs/receipt use fixed TMP root.'})
proposal_ref = put('inputs/SOURCE-PROPOSAL.json', proposal)
plan = read_json(PREVIOUS/'INSTALLATION-MANIFEST.json')
plan.update({'attempt': ATTEMPT, 'canonical_controls_freeze': controls_freeze,
    'canonical_controls_manifest': controls_manifest, 'epoch_contract_reference': epoch_ref,
    'historical_private_qualification_reference': pins['inputs/prior/PRIVATE-QUALIFIED.json'],
    'source_proposal_reference': proposal_ref, 'metadata_root': TMP,
    'before_epoch_cli': 'Only inputs/BEFORE-EPOCH.json beneath the fixed metadata root; fresh full116/126 exact bytes supplied separately.',
    'preserved_installer_reference': pins['inputs/prior/ORIGINAL-INSTALLER.py.txt'],
    'preserved_controls_reference': pins['inputs/prior/ORIGINAL-CONTROLS.py.txt']})
plan['entries'][0]['preserved_original'] = original_ref
plan['entries'][0]['proposed_body'] = candidate_ref
plan_ref = put('inputs/INSTALLATION-MANIFEST.json', plan)
metadata_pins = {name: row(name, (PACKET/name).read_bytes()) for name in owned}
text = old_installer.decode()
start = text.index('PLAN = ')
end = text.index('TARGETS = ', start)
text = text[:start]+('ROOT = Path('+repr(WORK)+')\nTMP_ROOT = Path('+repr(TMP)+')\n'
    'PLAN = '+repr(plan_ref)+'\nOPERATOR = "install_once.py"\nPREPARATION = TMP_ROOT\nATTEMPT = '+repr(ATTEMPT)+'\n'
    'BEFORE_EPOCH_PATH = '+repr(BEFORE_PATH)+'\nMETADATA_PINS = '+repr(metadata_pins)+'\n'
    'PRIVATE_INPUTS = '+repr({ORIGINAL: original_ref, CANDIDATE: candidate_ref})+'\n')+text[end:]
text = replace_once(text, "require(root.is_absolute() and root.resolve(strict=True)==root and Path.cwd().resolve(strict=True)==root,'Use exact active cwd.')",
    "require(root==ROOT and root.is_absolute() and root.resolve(strict=True)==root and Path.cwd().resolve(strict=True)==root,'Use exact active cwd.')\n"
    "    require(TMP_ROOT.resolve(strict=True)==TMP_ROOT,'Use exact fixed TMP metadata root.')")
text = replace_once(text, "require(self_path==root/OPERATOR,'Operator path changed.')", "require(self_path==TMP_ROOT/OPERATOR,'Operator path changed.')")
text = replace_once(text, "    def retain(row):\n        row_shape(row);path=relative(root,row['path']);proof=hold(path,(row['bytes'],row['sha256']))",
    "    canonical_rows={};dynamic_before_ref=None\n"
    "    def retain(row):\n"
    "        row_shape(row);spelling=row['path']\n"
    "        if spelling in METADATA_PINS:\n"
    "            require(row==METADATA_PINS[spelling],'Frozen metadata pin differs.')\n"
    "            path=relative(TMP_ROOT,spelling)\n"
    "        elif spelling==BEFORE_EPOCH_PATH:\n"
    "            require(row==dynamic_before_ref,'Fresh before epoch pin differs.')\n"
    "            path=relative(TMP_ROOT,spelling)\n"
    "        elif spelling in PRIVATE_INPUTS:\n"
    "            require(row==PRIVATE_INPUTS[spelling],'Existing private buffer pin differs.')\n"
    "            path=relative(root,spelling)\n"
    "        else:\n"
    "            require(spelling in canonical_rows and row==canonical_rows[spelling], 'Input is outside fixed metadata/private/canonical allowlist.')\n"
    "            path=relative(root,spelling)\n"
    "        proof=hold(path,(row['bytes'],row['sha256']))")
text = replace_once(text, "    _,proof=retain(PLAN);plan=decode(proof[0])",
    "    for frozen_row in METADATA_PINS.values():retain(frozen_row)\n"
    "    _,proof=retain(PLAN);plan=decode(proof[0])\n"
    "    require(plan['metadata_root']==str(TMP_ROOT),'Metadata root differs.')")
text = replace_once(text, "    require(relative(root,args.before_epoch_path).is_relative_to(root/'.runtime'), 'Fresh epoch must be explicit root-owned runtime metadata.')",
    "    require(args.before_epoch_path==BEFORE_EPOCH_PATH, 'Fresh epoch must be the exact fixed TMP metadata input.')\n"
    "    dynamic_before_ref=before_ref")
text = replace_once(text, "    for row in baseline['rows']:retain(row)",
    "    canonical_rows={row['path']:row for row in baseline['rows']}\n"
    "    for spelling in canonical_rows:\n"
    "        require((spelling.startswith('src/djai/') or spelling.startswith('tests/')) and spelling.endswith('.py'), 'Canonical epoch scope differs.')\n"
    "    for row in baseline['rows']:retain(row)")
text = replace_once(text, "folder=root/PREPARATION/('attempt-'+ATTEMPT)", "folder=TMP_ROOT/('attempt-'+ATTEMPT)")
text = replace_once(text, "        require(len(backups)==len(staged)==1,'Backup and stage must precede publication.')",
    "        require(len(backups)==len(staged)==1,'Backup and stage must precede publication.')\n"
    "        require(staged[target][1][1][0]==held[target][1][0], 'Stage must remain on target filesystem.')")
installer_ref = put('install_once.py', text.encode())
old_helpers, new_helpers = functions(old_installer), functions(text)
assert len(old_helpers) == 13 and [k for k in old_helpers if old_helpers[k] != new_helpers[k]] == ['main']
ast.parse(text);ast.parse(test_text)
compile(text, 'inactive-TMP-install-source', 'exec');compile(test_text, 'inactive-TMP-controls-source', 'exec')
freeze = {'schema': 'discovery-retention-fixed-tmp-source-freeze-v1', 'status': 'source_only_uninvoked',
    'cloud_metadata_root': TMP, 'workspace_root': WORK,
    'transfer_files': [row(name, (PACKET/name).read_bytes()) for name in sorted(owned)],
    'existing_workspace_inputs': [original_ref, candidate_ref],
    'fresh_before_epoch_not_in_packet': TMP+'/'+BEFORE_PATH,
    'sole_canonical_target': plan['entries'][0], 'activation': False, 'tests_executed': False}
freeze_ref = put('SOURCE-FREEZE.json', freeze)
transfer = [row(name, (PACKET/name).read_bytes()) for name in sorted(owned)]
association = {'schema': 'discovery-retention-fixed-tmp-inactive-source-association-v1',
    'status': 'source_only_ready_for_independent_review', 'cloud_metadata_root': TMP,
    'installer': installer_ref, 'canonical_controls': test_ref, 'source_freeze': freeze_ref,
    'transfer_allowlist': transfer, 'existing_workspace_inputs': [original_ref,candidate_ref],
    'preserved_predecessor_installer': row('.runtime/discovery-retention-canonical-installation-preparation/install_once.py',old_installer),
    'preserved_predecessor_controls': row('development/automatic-discovery-proof-reuse-canonical-controls/test_discovery_proof_reuse.py',old_tests),
    'all_ten_complete_case_ASTs_unchanged': cases, 'all_other_control_helpers_classes_ASTs_unchanged': True,
    'twelve_installer_helper_ASTs_unchanged': [k for k in old_helpers if k != 'main'],
    'future_install_argv': [WORK+'/.venv/bin/python','-I','-B',TMP+'/install_once.py',
        '--root',WORK,'--self-bytes',str(installer_ref['bytes']),'--self-sha256',installer_ref['sha256'],
        '--before-epoch-path',BEFORE_PATH,'--before-epoch-bytes','ROOT_MUST_SUPPLY_FRESH_EXACT_LENGTH',
        '--before-epoch-sha256','ROOT_MUST_SUPPLY_FRESH_EXACT_SHA256','--install'],
    'disk_requirements': {'workspace_only_new_regular_file': 'src/djai/automatic_analysis.py.discovery-retention-'+ATTEMPT+'.tmp',
        'workspace_stage_payload_bytes': 85159, 'workspace_stage_allocation_at_4KiB_blocks': math.ceil(85159/4096)*4096,
        'metadata_transfer_payload_bytes': sum(r['bytes'] for r in transfer),
        'tmp_additional_original_backup_payload_bytes': 77008,
        'tmp_future_epoch_and_receipt_bytes': 'Fresh full242 before/current epochs and physical receipts; actual sizes are root-pinned at runtime.',
        'qualification': 'Allocation figures exclude filesystem directory/journal/quota overhead. Stage capacity must be available before invoking. No disk capacity was tested or guaranteed.'},
    'unchanged_limits': plan['limits_unchanged'], 'no_cloud_no_imports_no_tests_no_activation': True,
    'proof_scope': 'Owner/ancestor/bytes proofs are serialized, not kernel CAS. No current CI or consumer associations are changed.'}
(OUT/'SOURCE-ASSOCIATION.json').write_bytes(encode(association))
(OUT/'README.md').write_text(
    '# Inactive thin TMP metadata successor\n\n'
    f'Fixed cloud metadata root: `{TMP}`. Fixed workspace root: `{WORK}`. '
    'Transfer only SOURCE-ASSOCIATION.json transfer_allowlist into that TMP root preserving relative paths; '
    'the association itself is a local review record. Do not create symlinks or duplicate source buffers.\n\n'
    'The root must independently review the exact packet, then freshly capture full116/126 canonical membership '
    f'and source pins into `{TMP}/{BEFORE_PATH}` under inputs/EPOCH-CONTRACT.json. '
    'That epoch is intentionally absent: no historical source state is represented as current. '
    'An installation command template exists with explicit unfilled epoch pin fields. No command was invoked.\n\n'
    'All static metadata input names and bytes are fixed in the operator. The only additional input is the exact '
    'fresh BEFORE-EPOCH path and root-supplied byte/hash pin. Existing private original77008 and candidate85159 '
    'are the only noncanonical workspace buffers read. All242 before sources/tests remain held and checked '
    'before/after publication; exact116/126 membership remains enforced.\n\n'
    'The original backup, CURRENT-EPOCH and INSTALLED receipt are under the fixed TMP attempt directory. '
    'The85159-byte original-owned stage stays alongside the sole canonical target, with an explicit same-device '
    'check. On a4096-byte allocation unit that stage alone needs86016 bytes of additional workspace allocation, '
    'plus filesystem overhead and any concurrent use. Moving metadata does not remove this remaining requirement. '
    'Failure preserves original backups, partial publication and foreign leaves; no generic fallback exists.\n\n'
    'Future controls use exact fixed TMP epoch and existing private comparator, preserve all10 complete case ASTs, '
    'import the real canonical module and reprove whole116/126 before/after. Scratch/JUnit use TMP; cache is disabled. '
    'No production source, tests, CI association, current consumer or prior scaffold was modified. '
    'Source-only parsing/AST/hash/compile checks are not control execution, performance evidence or installation.\n', encoding='utf-8')
with zipfile.ZipFile(OUT/'source-packet.zip','x',compression=zipfile.ZIP_DEFLATED) as archive:
    for item in transfer:
        archive.writestr(item['path'],(PACKET/item['path']).read_bytes())
with zipfile.ZipFile(OUT/'source-packet.zip') as archive:
    assert archive.testzip() is None and sorted(archive.namelist()) == [r['path'] for r in transfer]
    for item in transfer:
        assert row(item['path'],archive.read(item['path'])) == item
assert (PREVIOUS/'install_once.py').read_bytes() == old_installer
assert (OLD_CONTROLS/'test_discovery_proof_reuse.py').read_bytes() == old_tests
assert row('src/djai/automatic_analysis.py',(ROOT/'src/djai/automatic_analysis.py').read_bytes()) == plan['entries'][0]['before']
for name in ('SOURCE-ASSOCIATION.json','source-packet.zip'):
    print(json.dumps(row((OUT/name).relative_to(ROOT).as_posix(), (OUT/name).read_bytes())))
print(json.dumps({'installer':installer_ref,'controls':test_ref,'freeze':freeze_ref,'tmp_root':TMP,'transfer_files':len(transfer)}))
