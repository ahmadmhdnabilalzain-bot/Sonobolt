"""Root-only exact27 CI126 installation after original strict3 admission; no tests/Git."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
MAX_LEAF = 16*1024**2
PLAN = {'path': '.runtime/ci-current126-final-installation-preparation/INSTALLATION-MANIFEST.json', 'bytes': 26028, 'sha256': '46f7dbbcb2bfc45d510c28559b847e398e4e33930d16a772ab639526dc150dc4'}
PREPARATION = '.runtime/ci-current126-final-installation-preparation'
ATTEMPT = '00ca17782b954be687b5f7e9f3ae925a'
TARGETS = ('.github/workflows/verify.yml', 'development/adjacent-tempo-set-performance-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/adjacent-tempo-set-performance-candidate/reuse.py', 'development/adjacent-tempo-set-performance-candidate/test_set_connection.py', 'development/adjacent-tempo-set-performance-subprocess-candidate/CURRENT-LIBRARY-PINS.json', 'development/adjacent-tempo-set-performance-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/adjacent-tempo-set-performance-subprocess-candidate/authority.py', 'development/adjacent-tempo-set-performance-subprocess-candidate/test_set_subprocess.py', 'development/adjacent-tempo-set-twenty-subprocess-candidate/CURRENT-PREREQUISITE.json', 'development/adjacent-tempo-set-twenty-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/adjacent-tempo-set-twenty-subprocess-candidate/test_twenty_subprocess.py', 'development/ci-arabic-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/ci-arabic-stems25-current-candidate/conftest.py', 'development/ci-connected-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/ci-connected-stems25-current-candidate/publisher-reference-CURRENT-SOURCE-PINS.json', 'development/ci-connected-stems25-current-candidate/transition-diagnostic-CURRENT-SOURCE-PINS.json', 'development/ci-selector-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/ci-selector-stems25-current-candidate/conftest.py', 'development/pyin-production-ci-candidate/CONTROL-SOURCE-ORIGIN.json', 'development/pyin-production-ci-candidate/CURRENT-SOURCE-ASSOCIATION.json', 'development/pyin-production-ci-candidate/POLICY.json', 'development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json', 'development/pyin-production-ci-candidate/discover_and_qualify.py', 'development/pyin-production-ci-candidate/prepare_current_ci.py', 'development/pyin-production-ci-candidate/qualify.py', 'development/pyin-production-ci-candidate/test_current_gate_controls.py', 'development/technique-integration-candidate/test_parent_publication.py')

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
    parser.add_argument('--strict-receipt',required=True)
    parser.add_argument('--strict-receipt-bytes',required=True,type=int)
    parser.add_argument('--strict-receipt-sha256',required=True)
    parser.add_argument('--install',required=True,action='store_true')
    args=parser.parse_args();root=args.root
    require(sys.version_info[:2]==(3,11),'Use root pinned Python3.11 stdlib runtime.')
    require(root.is_absolute() and root.resolve(strict=True)==root and Path.cwd().resolve(strict=True)==root,'Exact repository cwd required.')
    self_path=Path(__file__).absolute()
    require(self_path==root/PREPARATION/'install_ci126_once.py','Operator path changed.')
    held={self_path:hold(self_path,(args.self_bytes,args.self_sha256))}
    def retain(row):
        row_shape(row);path=relative(root,row['path']);proof=hold(path,(row['bytes'],row['sha256']))
        require(path not in held or held[path]==proof,'Contradictory original authority.')
        held[path]=proof;return path,proof
    _,plan_proof=retain(PLAN);plan=decode(plan_proof[0]);_,proposal_proof=retain(plan['source_proposal']);proposal=decode(proposal_proof[0])
    require(plan['schema']=='ci-current126-final-installation-plan-v1' and plan['status']=='prospective_root_only_no_execution','Plan schema differs.')
    require(proposal['schema']=='ci-current116126-populated-source-proposal-v1' and proposal['status']=='inactive_reviewable_not_installed_not_executed','Proposal schema differs.')
    require(len(plan['entries'])==27 and [e['target'] for e in plan['entries']]==list(TARGETS) and len(set(TARGETS))==27,'Exact27 allowlist differs.')
    require(len(proposal['targets'])==30 and proposal['counts']==plan['counts']=={'production':116,'permanent_tests':126,'code_files':326,'current_closure':523,'control_origin':246,'selected_base_prospective':1587},'Original30 projected membership differs.')
    source_targets={r['target']:r for r in proposal['targets']}
    require(len(source_targets)==30 and set(source_targets)==set(TARGETS)|{r['path'] for r in plan['already_installed_strict_setup']},'Three external setups/27 targets differ.')
    for r in proposal['targets']:
        retain(r['source'])
    strict_ref={'path':args.strict_receipt,'bytes':args.strict_receipt_bytes,'sha256':args.strict_receipt_sha256}
    _,strict_proof=retain(strict_ref);strict=decode(strict_proof[0]);strict_rows=plan['already_installed_strict_setup']
    require(strict['schema']=='queue-current-pyin-three-target-installation-receipt-v1' and strict['status']=='strict_setup_installed_fresh_canonical28_pending','Actual strict3 installation scope differs.')
    require(sorted(strict['installed'],key=lambda r:r['path'])==sorted(strict_rows,key=lambda r:r['path']) and strict['source_members']==116 and strict['permanent_python_files']==126,'Strict3 exact after bindings differ.')
    _,strict_plan_proof=retain(strict['installation_manifest']);strict_plan=decode(strict_plan_proof[0])
    require(sorted([e['after'] for e in strict_plan['entries']],key=lambda r:r['path'])==sorted(strict_rows,key=lambda r:r['path']),'Original strict3 plan differs.')
    strict_owners={r['path']:r for r in strict['published_original_owners']}
    require(len(strict_owners)==3 and set(strict_owners)=={str(root/r['path']) for r in strict_rows},'Original strict3 owners differ.')
    for r in strict_rows:
        path,proof=retain(r);owner=strict_owners[str(path)]
        require(encoded(proof[1])==encoded(owner['physical']) and encoded(proof[2])==encoded(owner['parents']),'Strict3 physical continuity not retained.')
    _,epoch_proof=retain(plan['canonical_epoch_reference']);epoch=decode(epoch_proof[0])
    require(epoch['row_count']==296 and epoch['counts']=={'source':116,'permanent_tests':126,'scripts':53,'pyproject':1},'Whole canonical296 epoch differs.')
    for r in epoch['rows']:retain(r)
    _,manifest_proof=retain(plan['current_publication_manifest_reference']);manifest=decode(manifest_proof[0])
    materials=[]
    for entry in plan['entries']:
        row=source_targets[entry['target']]
        require(entry['before']==row['before'] and entry['proposed_body']==row['source'] and entry['after']==dict(row['source'],path=entry['target']),'Projection target binding differs.')
        require(entry['before']['path']==entry['target']==entry['after']['path'],'Target path binding differs.')
        require(entry['target'].startswith(('development/','.github/workflows/')) and entry['target'] in TARGETS,'Forbidden target.')
        path,original=retain(entry['before']);_,proposed=retain(entry['proposed_body']);row_shape(entry['after'])
        require(identity(proposed[0])==(entry['after']['bytes'],entry['after']['sha256']),'Proposed after bytes differ.')
        materials.append((path,proposed[0],entry))
    virtual={e['target']:e['after'] for e in plan['entries']}
    require(len(manifest['current_closure'])==523 and len(manifest['code_files'])==326 and len(manifest['test_files'])==126,'Published closure counts differ.')
    require(len({r['path'] for r in manifest['current_closure']})==523,'Published closure repeats an original.')
    for r in manifest['current_closure']:
        if r['path'] in virtual:require(r==virtual[r['path']],'Projected closure target pin differs.')
        else:retain(r)
    sources=manifest['production_members'];tests=manifest['permanent_test_members']
    def membership():
        require(len(sources)==116 and sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').glob('*.py'))==sources,'Whole116 source membership changed.')
        require(len(tests)==126 and sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py'))==tests,'Whole126 test membership changed.')
    membership();require(set(sources+tests)<={p.relative_to(root).as_posix() for p in held},'Whole source/test originals missing.')
    reprove(held,{})
    folder=root/PREPARATION/('attempt-'+ATTEMPT);folder_parents=ancestry(folder)
    require(not os.path.lexists(folder),'One-use attempt exists.');folder.mkdir()
    item=folder.lstat();folder_owner=(item.st_dev,item.st_ino,item.st_mode)
    def directory_proof():
        item=folder.lstat();require((item.st_dev,item.st_ino,item.st_mode)==folder_owner and stat.S_ISDIR(item.st_mode) and folder.resolve(strict=True)==folder and ancestry(folder)==folder_parents,'Original attempt directory changed.')
    staged={};backups={};published={};receipt=None
    try:
        directory_proof();reprove(held,{});membership()
        for index,(target,body,entry) in enumerate(materials):
            directory_proof();backup=folder/(str(index).zfill(2)+'-original.txt')
            backups[backup]=owned_write(backup,held[target][0],ancestry(backup))
            temporary=target.with_name(target.name+'.ci126-'+ATTEMPT+'.tmp')
            require(not os.path.lexists(temporary),'Foreign stage collision.')
            staged[target]=(temporary,owned_write(temporary,body,held[target][2]))
        directory_proof();reprove(held,{});reprove(backups,{});membership()
        for target,body,entry in materials:
            directory_proof();reprove(held,published);reprove(backups,{});membership()
            temporary,stage=staged[target]
            require(hold(temporary)==stage and ancestry(target)==held[target][2] and hold(target)==held[target],'Original stage/predecessor changed.')
            os.replace(temporary,target);after=hold(target,identity(body))
            require(after[1][:6]==stage[1][:6] and after[2]==stage[2],'Original stage owner lost at replacement.')
            published[target]=after
        directory_proof();reprove(held,published);reprove(backups,{});membership()
        value={'schema':'ci-current126-final27-installation-receipt-v1','status':'source_installed_fresh_exact_commit_CI_pending','attempt':ATTEMPT,
            'installation_manifest':PLAN,'source_proposal':plan['source_proposal'],'strict_setup_installation':strict_ref,
            'strict_setup_after':strict_rows,'canonical_epoch_reference':plan['canonical_epoch_reference'],
            'installed':[e['after'] for _,_,e in materials],
            'original_predecessor_owners':[{'identity':e['before'],'physical':held[t][1],'parents':held[t][2]} for t,_,e in materials],
            'published_original_owners':[{'path':str(p),'physical':v[1],'parents':v[2]} for p,v in published.items()],
            'original_backups':[{'path':str(p),'bytes':len(v[0]),'sha256':hashlib.sha256(v[0]).hexdigest(),'physical':v[1],'parents':v[2]} for p,v in backups.items()],
            'source_members':116,'permanent_python_files':126,'tests_executed':False,'ci_execution':False,'merge_clearance':False}
        receipt_path=folder/'INSTALLED.json';receipt=(receipt_path,owned_write(receipt_path,encoded(value),ancestry(receipt_path)))
        directory_proof();reprove(held,published);reprove(backups,{});membership();require(hold(receipt[0])==receipt[1],'Original receipt changed before footer.')
        print(json.dumps({'installed':27,'external_strict_setups':3,'receipt':str(receipt[0]),'receipt_bytes':len(receipt[1][0]),'receipt_sha256':hashlib.sha256(receipt[1][0]).hexdigest(),'tests_executed':False,'CI_success':False,'merge_clearance':False}),flush=True)
        directory_proof();reprove(held,published);reprove(backups,{});membership();require(hold(receipt[0])==receipt[1],'Original receipt changed after footer.')
    except BaseException:
        if receipt is not None:remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        for temporary,proof in staged.values():remove_owned(temporary,proof[1][:4],proof[2])
        # Retain completed replacements and all backups for root; never overwrite a foreign recovery target.
        raise

if __name__=='__main__':
    main()
