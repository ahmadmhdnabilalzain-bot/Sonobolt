"""Inactive root-only discovery source installation; no target imports or tests."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys

ROOT = Path('/workspaces/djai-engine')
TMP_ROOT = Path('/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79')
PLAN = {'path': 'inputs/INSTALLATION-MANIFEST.json', 'bytes': 3358, 'sha256': '5a86bf5bf518b5a850375dc3781d94790b660493e637ff3296fce4df23927656'}
OPERATOR = "install_once.py"
PREPARATION = TMP_ROOT
ATTEMPT = '63c74c9931c14472b6014290c90b6e79'
BEFORE_EPOCH_PATH = 'inputs/BEFORE-EPOCH.json'
METADATA_PINS = {'inputs/prior/ORIGINAL-INSTALLER.py.txt': {'path': 'inputs/prior/ORIGINAL-INSTALLER.py.txt', 'bytes': 16392, 'sha256': '831761dde30b085e9e916d921d68292b3f7b1e6f3f640f91e714255236225d7e'}, 'inputs/prior/ORIGINAL-CONTROLS.py.txt': {'path': 'inputs/prior/ORIGINAL-CONTROLS.py.txt', 'bytes': 17297, 'sha256': 'fe0cd7bdac431e22af13eccff2abbb5f1017bcd4947747f5df5d378b31d7d755'}, 'inputs/prior/PRIVATE-QUALIFIED.json': {'path': 'inputs/prior/PRIVATE-QUALIFIED.json', 'bytes': 9498, 'sha256': 'cb1c241995e91f63e29c97aa158f7299e1d35012164a5d4c908e4873c515ea96'}, 'inputs/prior/RETENTION-SOURCE-REVIEW.json': {'path': 'inputs/prior/RETENTION-SOURCE-REVIEW.json', 'bytes': 4059, 'sha256': '7172563da45af6e228addd1b3b56b83c15f5b2fd2809fad9374aeba6778224a1'}, 'inputs/prior/PLAN.json': {'path': 'inputs/prior/PLAN.json', 'bytes': 18267, 'sha256': '7d8bab28a454f4d4f7df7d7c56113f91c9447e3bdeba0880345e3b8b9c368a0d'}, 'inputs/prior/PRIVATE-SOURCE-FREEZE.json': {'path': 'inputs/prior/PRIVATE-SOURCE-FREEZE.json', 'bytes': 52421, 'sha256': '10312bd4ae8818616d6b448d8b5a0716f13c16a63991671bdd1526112a517587'}, 'inputs/prior/PRIVATE-CONTROLS.py.txt': {'path': 'inputs/prior/PRIVATE-CONTROLS.py.txt', 'bytes': 14929, 'sha256': '74b093031f0b096897e5dfed47ca8ef769e74da173828990b237037bd6bd53b4'}, 'controls/test_discovery_proof_reuse.py': {'path': 'controls/test_discovery_proof_reuse.py', 'bytes': 18296, 'sha256': '22dab223eeb7e0a492455d5232ca8aa03407c98722caff5e7ca7deb985575bba'}, 'controls/CONTROL-MANIFEST.json': {'path': 'controls/CONTROL-MANIFEST.json', 'bytes': 4703, 'sha256': 'f77a7bc7021744395276ebd1048ec910b942e070857aa77d0bead4620114cb0f'}, 'controls/README.md': {'path': 'controls/README.md', 'bytes': 938, 'sha256': '87f6f691acd5d197de161ba26335f0f8f5b6de37fb9122fc8744f07d140d8d10'}, 'controls/SOURCE-FREEZE.json': {'path': 'controls/SOURCE-FREEZE.json', 'bytes': 1835, 'sha256': '6b5177488aecf86cbe5023aba7c81db73f83b01118d926ca02cf195692e8e444'}, 'inputs/EPOCH-CONTRACT.json': {'path': 'inputs/EPOCH-CONTRACT.json', 'bytes': 1772, 'sha256': '543f7ca23314282b2c3f7ace630a035beb525d2a2bd99d53cddc2334d1909502'}, 'inputs/SOURCE-PROPOSAL.json': {'path': 'inputs/SOURCE-PROPOSAL.json', 'bytes': 3398, 'sha256': '60af7761ba479394d37a8c89d07cb226e806423ccab220a3ef612938524eaabe'}, 'inputs/INSTALLATION-MANIFEST.json': {'path': 'inputs/INSTALLATION-MANIFEST.json', 'bytes': 3358, 'sha256': '5a86bf5bf518b5a850375dc3781d94790b660493e637ff3296fce4df23927656'}}
PRIVATE_INPUTS = {'development/automatic-discovery-proof-reuse-retention-successor/automatic_analysis.original.py.txt': {'path': 'development/automatic-discovery-proof-reuse-retention-successor/automatic_analysis.original.py.txt', 'bytes': 77008, 'sha256': 'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb'}, 'development/automatic-discovery-proof-reuse-retention-successor/automatic_analysis.py': {'path': 'development/automatic-discovery-proof-reuse-retention-successor/automatic_analysis.py', 'bytes': 85159, 'sha256': '2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'}}
TARGETS = ("src/djai/automatic_analysis.py",)
MAX_LEAF = 16*1024**2

def require(condition, message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def identity(body):
    return len(body), hashlib.sha256(body).hexdigest()


def fields(item):
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns)


def ancestry(path):
    rows = []
    for parent in path.parents:
        item = parent.lstat()
        require(stat.S_ISDIR(item.st_mode) and not parent.is_symlink()
                and parent.resolve(strict=True) == parent, 'Indirect ancestor.')
        rows.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return tuple(rows)


def hold(path, expected=None):
    parents = ancestry(path)
    first = fields(path.lstat())
    require(path.is_absolute() and path.resolve(strict=True) == path
            and not path.is_symlink() and stat.S_ISREG(first[2]) and first[3] == 1
            and 0 <= first[4] <= MAX_LEAF, 'Original bounded single-link leaf required.')
    with path.open('rb') as stream:
        require(fields(os.fstat(stream.fileno()))[:6] == first[:6], 'Original FD differs.')
        body = stream.read(first[4]+1)
        require(fields(os.fstat(stream.fileno()))[:6] == first[:6], 'FD changed while reading.')
    require(len(body) == first[4] and fields(path.lstat()) == first
            and ancestry(path) == parents, 'Original leaf/ancestors changed while reading.')
    if expected is not None:
        require(identity(body) == expected, 'Original bytes differ from exact pin.')
    return body, first, parents


def relative(root, spelling):
    require(type(spelling) is str and spelling, 'Explicit relative spelling required.')
    path = PurePosixPath(spelling)
    require(not path.is_absolute() and '..' not in path.parts and '\\' not in spelling
            and ':' not in spelling and str(path) == spelling, 'Unsafe proposal path.')
    return root.joinpath(*path.parts)


def decode(body):
    value = json.loads(body, parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    encoded(value)
    return value


def row_shape(row):
    require(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}
            and type(row['bytes']) is int and 0 <= row['bytes'] <= MAX_LEAF
            and type(row['sha256']) is str and re.fullmatch('[0-9a-f]{64}', row['sha256']),
            'Malformed original byte identity.')


def reprove(held, replacements):
    for path, original in held.items():
        expected = replacements.get(path, original)
        require(hold(path) == expected, 'Original authority changed: '+str(path))


def owned_write(path, body, parents):
    require(ancestry(path) == parents, 'Owned writer ancestor changed.')
    owner = None
    try:
        with path.open('xb') as stream:
            initial = fields(os.fstat(stream.fileno()))
            owner = initial[:4]
            require(stat.S_ISREG(owner[2]) and owner[3] == 1
                    and fields(path.lstat()) == initial and ancestry(path) == parents,
                    'Original writer/path differ.')
            stream.write(body); stream.flush(); os.fsync(stream.fileno())
            written = fields(os.fstat(stream.fileno()))
            require(written[:4] == owner and fields(path.lstat()) == written
                    and ancestry(path) == parents, 'Original writer changed after flush.')
            proof = hold(path, identity(body))
            require(proof[1][:6] == written[:6] and proof[2] == parents
                    and fields(os.fstat(stream.fileno()))[:6] == written[:6],
                    'Readback adopted a different original writer.')
        require(hold(path) == proof, 'Original writer changed at close.')
        return proof
    except BaseException:
        if owner is not None:
            remove_owned(path, owner, parents)
        raise


def remove_owned(path, owner, parents):
    try:
        if fields(path.lstat())[:4] == owner and ancestry(path) == parents:
            path.unlink()
    except (OSError, ValueError):
        pass


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--self-bytes',required=True,type=int)
    parser.add_argument('--self-sha256',required=True)
    parser.add_argument('--before-epoch-path',required=True)
    parser.add_argument('--before-epoch-bytes',required=True,type=int)
    parser.add_argument('--before-epoch-sha256',required=True)
    parser.add_argument('--install',required=True,action='store_true')
    args=parser.parse_args();root=args.root
    require(sys.version_info[:2]==(3,11),'Use reviewed Python3.11.')
    require(root==ROOT and root.is_absolute() and root.resolve(strict=True)==root and Path.cwd().resolve(strict=True)==root,'Use exact active cwd.')
    require(TMP_ROOT.resolve(strict=True)==TMP_ROOT,'Use exact fixed TMP metadata root.')
    self_path=Path(__file__).absolute();require(self_path==TMP_ROOT/OPERATOR,'Operator path changed.')
    held={self_path:hold(self_path,(args.self_bytes,args.self_sha256))}
    canonical_rows={};dynamic_before_ref=None
    def retain(row):
        row_shape(row);spelling=row['path']
        if spelling in METADATA_PINS:
            require(row==METADATA_PINS[spelling],'Frozen metadata pin differs.')
            path=relative(TMP_ROOT,spelling)
        elif spelling==BEFORE_EPOCH_PATH:
            require(row==dynamic_before_ref,'Fresh before epoch pin differs.')
            path=relative(TMP_ROOT,spelling)
        elif spelling in PRIVATE_INPUTS:
            require(row==PRIVATE_INPUTS[spelling],'Existing private buffer pin differs.')
            path=relative(root,spelling)
        else:
            require(spelling in canonical_rows and row==canonical_rows[spelling], 'Input is outside fixed metadata/private/canonical allowlist.')
            path=relative(root,spelling)
        proof=hold(path,(row['bytes'],row['sha256']))
        if path in held:require(held[path]==proof,'Contradictory original authority.')
        else:held[path]=proof
        return path,proof
    for frozen_row in METADATA_PINS.values():retain(frozen_row)
    _,proof=retain(PLAN);plan=decode(proof[0])
    require(plan['metadata_root']==str(TMP_ROOT),'Metadata root differs.')
    require(plan['schema']=='discovery-retention-one-source-installation-manifest-v1'
            and plan['status']=='prospective_root_only_requires_fresh_epoch' and plan['attempt']==ATTEMPT
            and [e['target'] for e in plan['entries']]==list(TARGETS),'One-target plan differs.')
    _,proof=retain(plan['source_proposal_reference']);proposal=decode(proof[0])
    require(proposal['schema']=='discovery-retention-canonical-one-target-source-proposal-v1'
            and proposal['status']=='held_source_only_uninstalled','Reviewed source proposal differs.')
    retain(plan['epoch_contract_reference']);retain(proposal['retention_source_review']);retain(proposal['plan_reference'])
    require(plan['epoch_contract_reference']==proposal['epoch_contract']
            and plan['historical_private_qualification_reference']==proposal['historical_private_qualification']
            and plan['canonical_controls_freeze']==proposal['canonical_controls_freeze']
            and plan['canonical_controls_manifest']==proposal['canonical_controls_manifest'], 'Original proposal joins differ.')
    _,proof=retain(plan['historical_private_qualification_reference']);q=decode(proof[0])
    require(q['schema']=='automatic-discovery-proof-reuse-retention-ten-controls-qualified-v1'
            and q['status']=='qualified_actual_private_ten_software_controls_only'
            and q['outcome']['counts']=={'passed':10,'failed':0,'errors':0,'skipped':0}
            and q['subject_reference']==proposal['qualified_private_subject'], 'Exact historical private10 prerequisite differs.')
    _,qualified=retain(proposal['qualified_private_subject'])
    _,proof=retain(plan['canonical_controls_freeze']);controls=decode(proof[0])
    control_rows=controls['owned_files']+controls['external_files']
    require(controls['schema']=='automatic-discovery-canonical-controls-source-freeze-v1'
            and controls['status']=='held_source_only_requires_root_current_epoch'
            and len(control_rows)==controls['row_count']==len({r['path'] for r in control_rows}), 'Frozen sibling controls differ.')
    for row in control_rows:retain(row)
    _,proof=retain(plan['canonical_controls_manifest']);command=decode(proof[0])
    require(command['schema']=='automatic-discovery-proof-reuse-canonical-ten-controls-v1'
            and command['expected_count']==10 and len(command['expected_cases'])==10
            and command['private_fallback_allowed'] is False
            and command['subject_reference']==controls['canonical_subject_reference']==proposal['target_after'],
            'Canonical ten-control import association differs.')
    before_ref={'path':args.before_epoch_path,'bytes':args.before_epoch_bytes,'sha256':args.before_epoch_sha256}
    require(args.before_epoch_path==BEFORE_EPOCH_PATH, 'Fresh epoch must be the exact fixed TMP metadata input.')
    dynamic_before_ref=before_ref
    _,proof=retain(before_ref);baseline=decode(proof[0])
    require(baseline['schema']=='discovery-retention-before-canonical-epoch-v1'
            and baseline['status']=='root_pinned_current_before_install'
            and baseline['row_count']==len(baseline['rows'])==242
            and len({x['path'] for x in baseline['rows']})==242, 'Complete fresh before epoch differs.')
    sources=baseline['production_source_members'];tests=baseline['permanent_test_members']
    require(len(sources)==116 and len(tests)==126 and sources==sorted(set(sources)) and tests==sorted(set(tests))
            and {x['path'] for x in baseline['rows']}==set(sources+tests), 'Whole116/126 epoch membership differs.')
    canonical_rows={row['path']:row for row in baseline['rows']}
    for spelling in canonical_rows:
        require((spelling.startswith('src/djai/') or spelling.startswith('tests/')) and spelling.endswith('.py'), 'Canonical epoch scope differs.')
    for row in baseline['rows']:retain(row)
    entry=plan['entries'][0];target=relative(root,entry['target'])
    require(entry['kind']=='existing' and entry['before']==proposal['target_before']
            and entry['after']==proposal['target_after'] and entry['preserved_original']==proposal['original']
            and entry['proposed_body']==proposal['proposed']
            and entry['before']['path']==entry['after']['path']==TARGETS[0]
            and next(x for x in baseline['rows'] if x['path']==TARGETS[0])==entry['before'], 'Exact one-target association differs.')
    _,original=retain(entry['before']);_,backup=retain(entry['preserved_original']);_,proposed=retain(entry['proposed_body'])
    require(original[0]==backup[0] and proposed[0]==qualified[0]
            and identity(original[0])==(77008,'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb')
            and identity(proposed[0])==(85159,'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114')
            and identity(proposed[0])==(entry['after']['bytes'],entry['after']['sha256']), 'Qualified original/proposed source bytes differ.')
    projected={x['path']:x for x in baseline['rows']};projected[TARGETS[0]]=entry['after']
    after={'schema':'discovery-retention-current-canonical-epoch-v1','status':'retained_current_canonical_epoch',
        'row_count':242,'production_source_members':sources,'permanent_test_members':tests,
        'rows':[projected[name] for name in sorted(projected)],'changed_rows':[entry['after']],
        'before_epoch_reference':before_ref,'installation_manifest_reference':PLAN,
        'scope':'Exact post-install byte epoch only; canonical tests, performance and natural completion unearned.'}
    def membership(published):
        require(sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').rglob('*.py'))==sources
                and sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py'))==tests,
                'Whole source/permanent-test membership changed.')
    membership({});reprove(held,{})
    folder=TMP_ROOT/('attempt-'+ATTEMPT);folder_parents=ancestry(folder)
    require(not os.path.lexists(folder),'One-use attempt already exists.');folder.mkdir()
    folder_owner=(folder.lstat().st_dev,folder.lstat().st_ino,folder.lstat().st_mode)
    def directory_proof():
        s=folder.lstat()
        require((s.st_dev,s.st_ino,s.st_mode)==folder_owner and stat.S_ISDIR(s.st_mode)
                and folder.resolve(strict=True)==folder and ancestry(folder)==folder_parents,'Original attempt directory changed.')
    staged={};backups={};published={};receipt=None;current_epoch=None
    try:
        directory_proof();reprove(held,{});membership({})
        backup_path=folder/'00-original.txt';backups[backup_path]=owned_write(backup_path,held[target][0],ancestry(backup_path))
        temporary=target.with_name(target.name+'.discovery-retention-'+ATTEMPT+'.tmp')
        require(not os.path.lexists(temporary),'Staging collision.')
        staged[target]=(temporary,owned_write(temporary,proposed[0],held[target][2]))
        require(len(backups)==len(staged)==1,'Backup and stage must precede publication.')
        require(staged[target][1][1][0]==held[target][1][0], 'Stage must remain on target filesystem.')
        directory_proof();reprove(held,{});reprove(backups,{});membership({})
        temporary,staging=staged[target];require(hold(temporary)==staging,'Original stage changed.')
        require(ancestry(target)==held[target][2] and hold(target)==held[target],'Original predecessor changed.')
        # Serialized writer proof, not a kernel compare-and-swap claim.
        os.replace(temporary,target);result=hold(target,identity(proposed[0]))
        require(result[1][:6]==staging[1][:6] and result[2]==staging[2],'Publication lost original stage owner.')
        published[target]=result
        directory_proof();reprove(held,published);reprove(published,{});reprove(backups,{});membership(published)
        epoch_path=folder/'CURRENT-EPOCH.json';current_epoch=(epoch_path,owned_write(epoch_path,encoded(after),ancestry(epoch_path)))
        epoch_ref={'path':str(epoch_path),'bytes':len(current_epoch[1][0]),'sha256':hashlib.sha256(current_epoch[1][0]).hexdigest()}
        value={'schema':'discovery-retention-one-source-installation-receipt-v1','status':'source_installed_canonical_controls_and_natural_completion_pending',
            'attempt':ATTEMPT,'installation_manifest':PLAN,'source_proposal':plan['source_proposal_reference'],
            'before_epoch':before_ref,'current_epoch':epoch_ref,'historical_private_qualification':plan['historical_private_qualification_reference'],
            'installed':[entry['after']],
            'original_predecessor_owners':[{'identity':entry['before'],'physical':held[target][1],'parents':held[target][2]}],
            'original_backups':[{'path':str(p),'bytes':len(v[0]),'sha256':hashlib.sha256(v[0]).hexdigest(),'physical':v[1],'parents':v[2]} for p,v in backups.items()],
            'published_original_owners':[{'path':str(p),'physical':v[1],'parents':v[2]} for p,v in published.items()],
            'current_epoch_original_owner':{'physical':current_epoch[1][1],'parents':current_epoch[1][2]},
            'source_members_before_after':116,'permanent_python_files_before_after':126,
            'tests_executed':False,'ci_execution':False,'natural_completion_earned':False,'speedup_earned':False,'merge_clearance':False}
        receipt_path=folder/'INSTALLED.json';receipt=(receipt_path,owned_write(receipt_path,encoded(value),ancestry(receipt_path)))
        directory_proof();reprove(held,published);reprove(published,{});reprove(backups,{});membership(published)
        require(hold(current_epoch[0])==current_epoch[1] and hold(receipt[0])==receipt[1], 'Original epoch or receipt changed.')
        print(json.dumps({'installed':1,'receipt':str(receipt[0]),'receipt_bytes':len(receipt[1][0]),
            'receipt_sha256':hashlib.sha256(receipt[1][0]).hexdigest(),'current_epoch':epoch_ref,'tests_executed':False}),flush=True)
        directory_proof();reprove(held,published);reprove(published,{});reprove(backups,{});membership(published)
        require(hold(current_epoch[0])==current_epoch[1] and hold(receipt[0])==receipt[1], 'Original epoch or receipt changed after footer.')
    except BaseException:
        if receipt is not None:remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        if current_epoch is not None:remove_owned(current_epoch[0],current_epoch[1][1][:4],current_epoch[1][2])
        for temporary,proof in staged.values():remove_owned(temporary,proof[1][:4],proof[2])
        # Preserve original backups, completed publication and every foreign leaf.
        raise

if __name__=='__main__':
    main()
