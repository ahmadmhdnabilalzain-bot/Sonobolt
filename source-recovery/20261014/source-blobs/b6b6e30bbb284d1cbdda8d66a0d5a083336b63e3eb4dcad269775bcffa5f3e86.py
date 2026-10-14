"""Independent read-only metadata/AST audit. Writes only this reviewer's reports."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
from datetime import datetime, timezone

ROOT = Path('C:/Users/Opera/Projects/DJAI')
OUT = ROOT / '.runtime/architecture-review-independent-20261010'
EXPECTED = {
    '.runtime/public-deadline-addition-successor/installation/attempt-82f2b73bde7a4939a53e10b52f45781d/INSTALLED.json': (5842, '91fa9764a4b4f1293d275904fa9f43f8b73633edda064d045983ee36b38d2d54'),
    '.runtime/PUBLIC-DEADLINE-CLOUD-INSTALLED.json': (4704, '00ca64850c5c5f525a307909ed7012ee2837e7ac4c1001634f7bb9a0ff2b6aae'),
    '.runtime/public-deadline-addition-successor/SOURCE-FREEZE.json': (2405, 'd8e63896cb24e60a91d7e172c0391d5c63c100560e4f1b46d634ea616a2ca14a'),
    '.runtime/ci-current126-publication-independent/PUBLIC-DEADLINE-SOURCE-INSTALLER-REVIEW.json': (3621, 'f0a2499f83349cdad5a8587d213d0ca99f8d025cbb85983400a66537c9960075'),
    '.runtime/technique-parent-pitch-state-installation-preparation/SOURCE-ASSOCIATION.json': (3904, '05c9dbb3d7ec031e9137043173bf1ff9c53bf64f53cc0c75a2ba272dc0777d76'),
    '.runtime/technique-parent-pitch-state-independent/SOURCE-REVIEW.json': (3525, '20d0d10efa81e8a051223986924b96ddf30701598bcdbea228b24a00eee8f4ee'),
}
held = {}

def require(value, message):
    if not value:
        raise ValueError(message)

def physical(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def read(rel):
    path = ROOT / rel
    require(path.is_absolute() and path.resolve(strict=True).is_relative_to(ROOT), 'Outside review root')
    before = physical(path.lstat())
    require(stat.S_ISREG(before[2]) and not path.is_symlink() and before[3] == 1, 'Indirect file')
    with path.open('rb') as stream:
        require(physical(os.fstat(stream.fileno())) == before, 'FD mismatch')
        data = stream.read()
        require(physical(os.fstat(stream.fileno())) == before, 'File mutated during read')
    require(physical(path.lstat()) == before, 'Path mutated during read')
    snapshot = (data, before)
    if rel in held:
        require(held[rel] == snapshot, 'Originally observed file changed')
    held[rel] = snapshot
    return data

def identity(rel):
    data = read(rel)
    return {'path': rel, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def check(row):
    actual = identity(row['path'])
    require(actual == {k: row[k] for k in ('path', 'bytes', 'sha256')}, 'Byte pin mismatch: '+row['path'])
    return actual

def decode(rel):
    return json.loads(read(rel))

def ast_helpers(rel):
    return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(read(rel)) .body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name != 'main'}

def save(name, result):
    result['observed_at_utc'] = datetime.now(timezone.utc).isoformat()
    for rel in list(held):
        read(rel)
    destination = OUT / name
    with destination.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+'\n')
    data = destination.read_bytes()
    print(json.dumps({'path': destination.relative_to(ROOT).as_posix(), 'bytes': len(data),
                      'sha256': hashlib.sha256(data).hexdigest(), 'status': result['status']}))

for rel, pin in EXPECTED.items():
    check({'path': rel, 'bytes': pin[0], 'sha256': pin[1]})

deadline_base = '.runtime/public-deadline-addition-successor/'
freeze = decode(deadline_base+'SOURCE-FREEZE.json')
require(len(freeze['owned_files']) == 9, 'Nine frozen source bodies required')
for row in freeze['owned_files']:
    check(row)
review_rel = '.runtime/ci-current126-publication-independent/PUBLIC-DEADLINE-SOURCE-INSTALLER-REVIEW.json'
review = decode(review_rel)
require(review['status'] == 'CLEAR_source_only' and review['findings'] == [], 'Existing review not clear')
for key in ('source_freeze', 'source_proposal', 'installer', 'manifest', 'packet'):
    check(review[key])
manifest = decode(deadline_base+'installation/INSTALLATION-MANIFEST.json')
proposal = decode(deadline_base+'SOURCE-PROPOSAL.json')
before = decode(deadline_base+'BEFORE-EPOCH.json')
after = decode(deadline_base+'AFTER-EPOCH.json')
require(len(before['rows']) == len(after['rows']) == 243, 'Expected before/after243')
before_rows = {r['path']: r for r in before['rows']}
after_rows = {r['path']: r for r in after['rows']}
require(len(before_rows) == len(after_rows) == 243 and before_rows.keys() == after_rows.keys(), 'Epoch membership differs')
changed = [p for p in before_rows if before_rows[p] != after_rows[p]]
require(changed == ['scripts/verify_autonomous_mix.py'], 'Unexpected epoch delta')
for row in after['rows']:
    check(row)
for directory, key, count in (('src/djai', 'production_members', 116), ('tests', 'permanent_test_members', 126)):
    actual = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*.py'))
    require(actual == after[key] == before[key] and len(actual) == count, 'Canonical membership mismatch')
entry = manifest['entries'][0]
require(len(manifest['entries']) == 1 and entry['before'] == before_rows[entry['target']]
        and entry['after'] == after_rows[entry['target']], 'Manifest target does not join epochs')
receipts = {}
for host, rel in (
    ('local', deadline_base+'installation/attempt-82f2b73bde7a4939a53e10b52f45781d/INSTALLED.json'),
    ('cloud_download', '.runtime/PUBLIC-DEADLINE-CLOUD-INSTALLED.json'),
):
    receipt = decode(rel)
    require(receipt['status'] == 'verifier_installed_public_validation_pending', 'Wrong receipt state')
    require(receipt['installed'] == [entry['after']] and receipt['attempt'] == manifest['attempt'], 'Wrong installed target/attempt')
    require(receipt['before_epoch'] == manifest['before_epoch_reference']
            and receipt['after_epoch'] == manifest['after_epoch_reference']
            and receipt['source_proposal'] == manifest['source_proposal_reference']
            and receipt['installation_manifest'] == identity(deadline_base+'installation/INSTALLATION-MANIFEST.json'), 'Receipt/source association mismatch')
    require(receipt['source_members'] == 116 and receipt['permanent_python_files'] == 126
            and receipt['permanent_python_files_before'] == 126, 'Receipt inventory mismatch')
    for key in ('ci_execution', 'limits_changed', 'merge_clearance', 'permanent_tests_changed',
                'production_changed', 'public_outcome_earned', 'tests_executed'):
        require(receipt[key] is False, 'Receipt overclaims '+key)
    archive = receipt['preserved_original_metadata_archive']
    require(archive['path'] in manifest['archive_allowed_paths'] and
            {k: archive[k] for k in ('bytes', 'sha256')} == manifest['original_archive'], 'Original archive receipt mismatch')
    require(len(receipt['original_backups']) == len(receipt['original_predecessor_owners']) == len(receipt['published_original_owners']) == 1, 'Unexpected receipt ownership count')
    backup = receipt['original_backups'][0]
    require((backup['bytes'], backup['sha256']) == (entry['before']['bytes'], entry['before']['sha256']), 'Original backup mismatch')
    require(receipt['original_predecessor_owners'][0]['identity'] == entry['before'], 'Predecessor mismatches reviewed original')
    if host == 'local':
        check(archive)
        backup_rel = Path(backup['path']).relative_to(ROOT).as_posix()
        check({'path': backup_rel, 'bytes': backup['bytes'], 'sha256': backup['sha256']})
        require(tuple(backup['physical']) == held[backup_rel][1], 'Local backup owner changed')
        published = receipt['published_original_owners'][0]
        require(Path(published['path']) == ROOT/entry['target'] and tuple(published['physical']) == held[entry['target']][1], 'Local published owner changed')
    receipts[host] = identity(rel)
save('PUBLIC-DEADLINE-INSTALLATION-ASSOCIATION.json', {
    'schema': 'independent-public-deadline-installed-association-v1',
    'status': 'CLEAR_local_actual_and_cloud_receipt_association_only',
    'findings': [], 'receipts': receipts, 'freeze': identity(deadline_base+'SOURCE-FREEZE.json'),
    'existing_independent_source_review': identity(review_rel), 'installed': entry['after'],
    'checks': {'nine_frozen_owned_bodies_exact': True, 'source_review_all_references_exact': True,
               'both_receipts_join_exact_manifest_proposal_epochs': True,
               'sole_changed_epoch_row': changed, 'all243_current_local_after_rows_exact': True,
               'current_local_source_members': 116, 'current_local_permanent_python_members': 126,
               'local_backup_and_published_original_owner_tuples_exact': True,
               'local_original_failure_archive_exact': True},
    'limits': ['Cloud state is associated through the exact downloaded receipt; no independent live remote filesystem inspection.',
               'Parent reports cloud installer closed with exit 0; this reviewer did not observe that process.',
               'Receipt association is not fresh public execution, audio qualification, CI completion, or merge clearance.'],
    'scope_holds': {'cloud_calls': False, 'target_imports': False, 'DSP': False, 'tests': False,
                    'installer_invocation': False, 'canonical_mutation': False, 'public_pass': False, 'merge_clearance': False},
})

association_rel = '.runtime/technique-parent-pitch-state-installation-preparation/SOURCE-ASSOCIATION.json'
association = decode(association_rel)
cg_review_rel = '.runtime/technique-parent-pitch-state-independent/SOURCE-REVIEW.json'
cg_review = decode(cg_review_rel)
require(association['status'] == 'source_only_not_invoked' and association['targets'] == 2, 'Wrong installer source scope')
require(cg_review['status'] == 'clear_source_only_not_installed' and cg_review['findings'] == [], 'Existing CG source review not clear')
require(cg_review['proposal'] == association['source_proposal'], 'CG reviewed proposal mismatch')
check(association['source_proposal'])
check(association['basis'])
check(cg_review['failed_qualification'])
cg_proposal = decode(association['source_proposal']['path'])
require(cg_proposal['targets'] == cg_review['targets'], 'CG target definitions differ from reviewed source')
cg_before = cg_proposal['current_before_files']
require(len(cg_before) == len({r['path'] for r in cg_before}) == 247, 'CG before247 malformed')
for row in cg_before:
    check(row)
for item in cg_proposal['targets']:
    for name in ('before', 'body', 'original'):
        check(item[name])
check(cg_proposal['actual_failure_metadata'])
helpers = ast_helpers(association['basis']['path'])
require(len(helpers) == 12, 'Expected twelve inherited helpers')
for row in association['operators']:
    check(row)
    require(ast_helpers(row['path']) == helpers, 'Installer helper AST delta')
cloud_rel, local_rel = [r['path'] for r in association['operators']]
cloud_text = read(cloud_rel).decode('utf-8')
local_text = read(local_rel).decode('utf-8')
require(local_text.replace("ROOT = Path('C:/Users/Opera/Projects/DJAI')", "ROOT = Path('/workspaces/djai-engine')")
        .replace('install_parent_pitch_state_local_once.py', 'install_parent_pitch_state_cloud_once.py') == cloud_text,
        'Unreviewed host operator divergence')
for host in ('cloud', 'local'):
    row = association['operators'][0 if host == 'cloud' else 1]
    command = association['commands'][host]
    require(command[-4:] == ['--self-bytes', str(row['bytes']), '--self-sha256', row['sha256']], 'Command not pinned to source')
save('CG-PARENT-TWO-TARGET-INSTALLERS-SOURCE-REVIEW.json', {
    'schema': 'independent-parent-pitch-state-two-target-installer-source-review-v1',
    'status': 'CLEAR_source_only_not_invoked', 'findings': [],
    'source_association': identity(association_rel), 'existing_independent_source_review': identity(cg_review_rel),
    'proposal': association['source_proposal'], 'operators': association['operators'],
    'checks': {'all247_before_rows_current_and_exact': True, 'reviewed_target_definitions_exact': True,
               'retained_original_and_proposed_payloads_exact': True, 'inherited_helper_ASTs_exact': 12,
               'host_difference_only_ROOT_and_selfname': True, 'commands_bind_exact_source_pins': True},
    'manual_source_review': [
        'Both target originals and original247 ownership are held before the one-use installation directory is created; overlapping target capture must equal first owner.',
        'Current origin is joined to all247 exact rows; projected origin permits only reviewed fixture triple mutation and preserves all other fields.',
        'Complete116/126 memberships are checked before publication and every final proof.',
        'Both original backups and both owned staging leaves exist and are verified before the first replacement.',
        'Each replacement follows a full proof, then joins the published physical first six fields to the owned stage and its parents to original target parents.',
        'Receipt is written only after both target replacements and full proofs; full proof repeats after receipt and printed footer.',
        'On failure, only the original owned receipt is retracted; original backups, staging remnants, partial installed sources and foreign files are preserved.',
        'These are serialized owner/byte/ancestor checks, not kernel compare-and-swap or a multi-file atomic transaction.',
    ],
    'scope_holds': {'cloud_calls': False, 'target_imports': False, 'DSP': False, 'tests': False,
                    'installer_invocation': False, 'canonical_mutation': False, 'activation': False, 'merge_clearance': False},
})
