"""Root-only two-phase exact35 bodies plus final document publication. No CI/merge claim."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
MAX_LEAF = 16*1024**2
MAX_GIT = 64*1024**2
GIT_PATH = Path('C:/Program Files/Git/cmd/git.exe')
GIT_BYTES = 46920
GIT_SHA = '7b7971dd13f0c3a284e538601f2f9770b3a87dfaccb5fb52d68141c67ed22364'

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
    # The exact pinned external Git executable is read-only and has two original links.
    required_links = 2 if path == GIT_PATH else 1
    require(path.is_absolute() and path.resolve(strict=True) == path
            and not path.is_symlink() and stat.S_ISREG(first[2]) and first[3] == required_links
            and 0 <= first[4] <= MAX_LEAF, 'Original bounded leaf/exact link count required.')
    with path.open('rb') as stream:
        fd_first = fields(os.fstat(stream.fileno()))
        if path == GIT_PATH:
            # Windows synthesizes different executable permission bits on path and FD.
            require(stat.S_IFMT(fd_first[2]) == stat.S_IFMT(first[2])
                    and fd_first[:2]+fd_first[3:6] == first[:2]+first[3:6],
                    'Original external Git FD identity differs.')
        else:
            require(fd_first[:6] == first[:6], 'Original FD differs.')
        body = stream.read(first[4]+1)
        if path == GIT_PATH:
            require(fields(os.fstat(stream.fileno())) == fd_first,
                    'Original external Git FD changed while reading.')
        else:
            require(fields(os.fstat(stream.fileno()))[:6] == first[:6], 'FD changed while reading.')
    require(len(body) == first[4] and fields(path.lstat()) == first
            and ancestry(path) == parents, 'Original leaf/ancestors changed while reading.')
    if expected is not None:
        require(identity(body) == expected, 'Original bytes differ from exact pin.')
    return (body, first, parents, fd_first) if path == GIT_PATH else (body, first, parents)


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




HEAD = 'd6c69c509ddfffb2f489e1305cbb704da0475671'
BRANCH = 'codex/generated-intro-paired-verification'
REMOTE = 'https://github.com/ahmadmhdnabilalzain-bot/djai-engine.git'
BASE = '.runtime/ci-current126-final-publication-preparation'
INSTALL_BASE = '.runtime/ci-current126-final-installation-preparation'
INSTALL_ATTEMPT = '00ca17782b954be687b5f7e9f3ae925a'
PLAN = {'path':INSTALL_BASE+'/INSTALLATION-MANIFEST.json','bytes':26028,'sha256':'46f7dbbcb2bfc45d510c28559b847e398e4e33930d16a772ab639526dc150dc4'}
ALLOWLIST = {'path':BASE+'/PUBLICATION-MANIFEST.json','bytes':8519,'sha256':'cf8ec1c5b3b81e6598a0ab8e8d97b65ce02d2d8b3e7dfbb64074de67e63f3600'}
PROPOSAL = {'path':'development/ci-current116126-association-candidate/populated-126-final-queue-integrity/SOURCE-PROPOSAL.json','bytes':996639,'sha256':'b7ba612f6d857bc7bab913bc3ea229a71151d6d60a2a0e4c64c426c85906803d'}
STAGE_ATTEMPT = '2542948703f94d45aaf574cc93a535e0'
COMMIT_ATTEMPT = '1a8bd0b31f96406f9ec0710c90678a12'
MESSAGE = 'Admit queue116126 source and repair exact current CI fixture associations'


def normalized(value):
    return decode(encoded(value))


def snapshot(path, proof):
    return {'path':str(path),'bytes':len(proof[0]),'sha256':hashlib.sha256(proof[0]).hexdigest(),
            'physical':normalized(proof[1]),'parents':normalized(proof[2])}


def match_snapshot(path, proof, row):
    require(row == snapshot(path,proof),'Original receipt identity changed: '+str(path))


def indexed_blobs(git, names, expected):
    payload = git('cat-file','--batch',input=b''.join((':'+n+'\n').encode() for n in names))
    cursor = 0; rows = []
    for name in names:
        end = payload.index(b'\n',cursor); header = payload[cursor:end].decode(); cursor = end+1
        require(not header.endswith(' missing'),'Missing indexed blob.')
        oid,kind,size = header.split(); size = int(size)
        require(kind == 'blob' and 0 <= size <= MAX_LEAF,'Invalid indexed blob.')
        body = payload[cursor:cursor+size]; cursor += size
        require(payload[cursor:cursor+1] == b'\n','Malformed indexed payload.'); cursor += 1
        require(identity(body) == (expected[name]['bytes'],expected[name]['sha256']),
                'Indexed bytes differ: '+name)
        rows.append({'path':name,'bytes':size,'sha256':hashlib.sha256(body).hexdigest(),'git_blob':oid})
    require(cursor == len(payload),'Extra indexed payload.')
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--self-bytes',required=True,type=int)
    parser.add_argument('--self-sha256',required=True)
    parser.add_argument('--phase',required=True,choices=('stage','commit-push'))
    parser.add_argument('--installation-receipt-bytes',required=True,type=int)
    parser.add_argument('--installation-receipt-sha256',required=True)
    parser.add_argument('--doc-size',required=True,type=int)
    parser.add_argument('--doc-sha256',required=True)
    parser.add_argument('--stage-receipt-bytes',type=int)
    parser.add_argument('--stage-receipt-sha256')
    args = parser.parse_args(); root = args.root
    require(sys.version_info[:2] == (3,11),'Reviewed installed Python3.11 required.')
    require(root.is_absolute() and root.resolve(strict=True) == root
            and Path.cwd().resolve(strict=True) == root,'Exact repository/cwd required.')
    self_path = Path(__file__).absolute()
    require(self_path == root/BASE/'publish_ci126_and_doc_once.py','Original operator path differs.')
    held = {self_path:hold(self_path,(args.self_bytes,args.self_sha256))}
    def retain(row):
        row_shape(row); path = relative(root,row['path']); proof = hold(path,(row['bytes'],row['sha256']))
        require(path not in held or held[path] == proof,'Contradictory original authority.')
        held[path] = proof; return path,proof
    _,plan_proof=retain(PLAN);_,proposal_proof=retain(PROPOSAL);_,allow_proof=retain(ALLOWLIST)
    plan=decode(plan_proof[0]);proposal=decode(proposal_proof[0]);allow=decode(allow_proof[0])
    require(plan['schema']=='ci-current126-final-installation-plan-v1' and plan['source_proposal']==PROPOSAL,'Exact27 plan association differs.')
    require(proposal['schema']=='ci-current116126-populated-source-proposal-v1' and len(proposal['targets'])==30,'Whole original30 projection differs.')
    require(allow['schema']=='ci-current126-publication-allowlist-v1' and allow['head']==HEAD and allow['branch']==BRANCH and allow['source_proposal']==PROPOSAL and allow['installation_manifest']==PLAN and allow['unique_count_with_doc']==36,'Fixed allowlist association differs.')
    expected={r['path']:r for r in allow['targets']};require(len(expected)==35 and len(allow['targets'])==35,'Exact35 fixed bodies required.')
    projected={r['target']:dict(r['source'],path=r['target']) for r in proposal['targets']}
    canonical_names={'src/djai/automatic_analysis.py','src/djai/mix_job.py','tests/test_analysis_obligation_queue.py','tests/test_mix_automatic_job.py','tests/test_mix_job_integrity.py'}
    require(set(expected)==set(projected)|canonical_names and len(set(projected)&canonical_names)==0,'Unique30+5 publication union differs.')
    require(all(expected[p]==r for p,r in projected.items()),'Projected30 body identity differs.')
    for row in expected.values():retain(row)
    for row in proposal['targets']:retain(row['source'])
    _,epoch_proof=retain(allow['canonical_epoch_reference']);epoch=decode(epoch_proof[0])
    require(allow['canonical_epoch_reference']==plan['canonical_epoch_reference'] and epoch['row_count']==296 and epoch['counts']=={'source':116,'permanent_tests':126,'scripts':53,'pyproject':1},'Canonical296 association differs.')
    epoch_rows={r['path']:r for r in epoch['rows']};require(len(epoch_rows)==296 and all(expected[p]==epoch_rows[p] for p in canonical_names),'Five canonical after identities differ.')
    for row in epoch['rows']:retain(row)
    manifest_ref=dict(plan['current_publication_manifest_reference'],path='development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json')
    _,mp=retain(manifest_ref);manifest=decode(mp[0]);sources=manifest['production_members'];tests=manifest['permanent_test_members']
    require(len(manifest['current_closure'])==523 and len({r['path'] for r in manifest['current_closure']})==523 and len(manifest['code_files'])==326 and len(manifest['test_files'])==126,'Current closure membership differs.')
    for row in manifest['current_closure']:retain(row)
    def membership():
        require(len(sources)==116 and sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').glob('*.py'))==sources,'Canonical116 source membership changed.')
        require(len(tests)==126 and sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py'))==tests,'Canonical126 test membership changed.')
    membership();require(set(sources+tests)<={p.relative_to(root).as_posix() for p in held},'Canonical original proofs missing.')
    install_ref={'path':INSTALL_BASE+'/attempt-'+INSTALL_ATTEMPT+'/INSTALLED.json','bytes':args.installation_receipt_bytes,'sha256':args.installation_receipt_sha256}
    _,ip=retain(install_ref);installed=decode(ip[0])
    require(installed['schema']=='ci-current126-final27-installation-receipt-v1' and installed['status']=='source_installed_fresh_exact_commit_CI_pending' and installed['attempt']==INSTALL_ATTEMPT and installed['installation_manifest']==PLAN and installed['source_proposal']==PROPOSAL and installed['installed']==[e['after'] for e in plan['entries']] and len(installed['installed'])==27 and installed['source_members']==116 and installed['permanent_python_files']==126 and all(installed[k] is False for k in ('tests_executed','ci_execution','merge_clearance')),'Original27 actual installation receipt differs.')
    _,sp=retain(installed['strict_setup_installation']);strict=decode(sp[0])
    require(strict['schema']=='queue-current-pyin-three-target-installation-receipt-v1' and strict['status']=='strict_setup_installed_fresh_canonical28_pending' and sorted(strict['installed'],key=lambda r:r['path'])==sorted(plan['already_installed_strict_setup'],key=lambda r:r['path']) and installed['strict_setup_after']==plan['already_installed_strict_setup'],'Original strict3 receipt association differs.')
    _,original_strict_plan=retain(strict['installation_manifest'])
    require(sorted([e['after'] for e in decode(original_strict_plan[0])['entries']],key=lambda r:r['path'])==sorted(strict['installed'],key=lambda r:r['path']),'Strict3 original plan differs.')
    owners=installed['published_original_owners']+strict['published_original_owners']
    require(len(owners)==30 and len({o['path'] for o in owners})==30 and {o['path'] for o in owners}=={str(root/n) for n in projected},'Original30 publication owners missing or duplicated.')
    for owner in owners:
        proof=held[Path(owner['path'])]
        require(normalized(proof[1])==owner['physical'] and normalized(proof[2])==owner['parents'],'Installed original30 owner changed.')
    require(len(installed['original_backups'])==27 and len(installed['original_predecessor_owners'])==27,'Original27 history incomplete.')
    for receipt_value,attempt_base in ((installed,root/INSTALL_BASE/('attempt-'+INSTALL_ATTEMPT)),(strict,Path(strict['published_original_owners'][0]['path']).parents[0])):
        for row in receipt_value['original_backups']:
            path=Path(row['path']);require(path.is_relative_to(root/'.runtime'),'Original backup escaped runtime.')
            proof=hold(path,(row['bytes'],row['sha256']));held[path]=proof
            require(normalized(proof[1])==row['physical'] and normalized(proof[2])==row['parents'],'Original backup authority changed.')
    doc_ref={'path':'docs/PROGRESS.md','bytes':args.doc_size,'sha256':args.doc_sha256}
    retain(doc_ref);expected[doc_ref['path']]=doc_ref
    names=sorted(expected);require(len(names)==36,'Exact35 plus final doc required.')
    attrs = root/'.gitattributes'; held[attrs]=hold(attrs)
    git_proof = hold(GIT_PATH,(GIT_BYTES,GIT_SHA)); held[GIT_PATH]=git_proof
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0')
    def git(*argv,input=None):
        require(hold(GIT_PATH)==git_proof,'Original read-only Git changed.')
        result = subprocess.run([str(GIT_PATH),*argv],cwd=root,env=env,input=input,
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120,check=False)
        require(len(result.stdout)<=MAX_GIT and len(result.stderr)<=MAX_LEAF,'Git diagnostic exceeds bound.')
        require(hold(GIT_PATH)==git_proof,'Original Git changed after operation.')
        require(result.returncode==0,'Git failed '+str(argv)+': '+result.stderr.decode(errors='replace'))
        return result.stdout
    def repository_head(wanted):
        require(git('rev-parse','HEAD').decode().strip()==wanted,'Unexpected HEAD.')
        require(git('branch','--show-current').decode().strip()==BRANCH,'Unexpected branch.')
        require(Path(git('rev-parse','--show-toplevel').decode().strip()).resolve()==root,'Repository differs.')
        require(git('remote','get-url','origin').decode().strip()==REMOTE,'Original origin URL differs.')
        require(git('ls-files','--unmerged','-z')==b'','Unmerged index.')
    def terminal():
        membership(); reprove(held,{})
    repository_head(HEAD); terminal()
    index_path = Path(git('rev-parse','--git-path','index').decode().strip())
    if not index_path.is_absolute():index_path=root/index_path
    index_path=index_path.resolve(strict=True); index_before=hold(index_path)
    def index_check(proof):
        require(hold(index_path)==proof and not os.path.lexists(index_path.with_name(index_path.name+'.lock')),
                'Original index changed or lock present.')
    index_check(index_before)
    stage_path = root/BASE/('attempt-'+STAGE_ATTEMPT)/'STAGED.json'
    if args.phase=='stage':
        require(args.stage_receipt_bytes is None and args.stage_receipt_sha256 is None,'No future stage receipt in stage phase.')
        require(git('diff','--cached','--name-only','-z')==b'','Preexisting staged changes refused.')
        git('--literal-pathspecs','diff','--check','--',*names)
        terminal(); repository_head(HEAD); index_check(index_before)
        folder=stage_path.parent; parents=ancestry(folder)
        require(not os.path.lexists(folder),'Stage attempt already reserved.'); folder.mkdir()
        owner=fields(folder.lstat())[:3]
        def directory_proof():
            require(fields(folder.lstat())[:3]==owner and ancestry(folder)==parents
                    and folder.resolve(strict=True)==folder,'Original stage directory changed.')
        nul_path=folder/'allowlist.nul'
        nul=owned_write(nul_path,b''.join(n.encode()+b'\0' for n in names),ancestry(nul_path))
        receipt=None
        try:
            directory_proof(); terminal(); index_check(index_before)
            require(hold(nul_path)==nul and git('diff','--cached','--name-only','-z')==b'',
                    'Allowlist or preexisting index changed.')
            git('--literal-pathspecs','add','--pathspec-from-file='+str(nul_path),'--pathspec-file-nul')
            staged_index=hold(index_path); repository_head(HEAD); directory_proof(); terminal()
            actual=sorted(n for n in git('diff','--cached','--name-only','-z').decode().split('\0') if n)
            require(actual==names,'Missing or unrelated staged paths.')
            git('diff','--cached','--check')
            indexed=indexed_blobs(git,names,expected)
            directory_proof(); terminal(); index_check(staged_index)
            value={'schema':'ci-current126-publication-stage36-receipt-v1',
                   'status':'exact35_bodies_and_final_doc_staged_no_commit_or_push',
                   'head':HEAD,'branch':BRANCH,'origin':REMOTE,'installation_receipt':install_ref,
                   'installation_manifest':PLAN,'source_proposal':PROPOSAL,'final_doc':doc_ref,
                   'staged_changed_paths':names,'indexed_blobs':indexed,
                   'original_index_sha256':hashlib.sha256(index_before[0]).hexdigest(),
                   'staged_index':snapshot(index_path,staged_index),
                   'original_authorities':[snapshot(p,v) for p,v in held.items() if p!=GIT_PATH],
                   'stage_directory':{'path':str(folder),'owner':normalized(owner),'parents':normalized(parents)},
                   'source_members':116,'permanent_python_files':126,'commit':False,'push':False,
                   'CI':False,'merge_clearance':False}
            receipt=owned_write(stage_path,encoded(value),ancestry(stage_path))
            directory_proof(); terminal(); index_check(staged_index)
            require(hold(stage_path)==receipt and hold(nul_path)==nul,'Owned stage metadata changed.')
            print(json.dumps({'phase':'stage','staged':36,'receipt':str(stage_path),
                              'receipt_bytes':len(receipt[0]),'receipt_sha256':hashlib.sha256(receipt[0]).hexdigest(),
                              'commit':False,'push':False,'merge_clearance':False}),flush=True)
            directory_proof(); terminal(); index_check(staged_index)
            require(hold(stage_path)==receipt,'Stage receipt changed after footer.')
        except BaseException:
            if receipt is not None:remove_owned(stage_path,receipt[1][:4],receipt[2])
            # Preserve staged/partial index and original allowlist; never reset foreign state.
            raise
        return
    require(type(args.stage_receipt_bytes) is int and args.stage_receipt_bytes>0
            and re.fullmatch('[0-9a-f]{64}',args.stage_receipt_sha256 or ''),'Root-pinned stage receipt required.')
    stage_proof=hold(stage_path,(args.stage_receipt_bytes,args.stage_receipt_sha256)); held[stage_path]=stage_proof
    stage=decode(stage_proof[0])
    require(stage['schema']=='ci-current126-publication-stage36-receipt-v1'
            and stage['status']=='exact35_bodies_and_final_doc_staged_no_commit_or_push'
            and stage['head']==HEAD and stage['branch']==BRANCH and stage['origin']==REMOTE
            and stage['installation_receipt']==install_ref and stage['installation_manifest']==PLAN
            and stage['source_proposal']==PROPOSAL and stage['final_doc']==doc_ref
            and stage['staged_changed_paths']==names,'Original stage association differs.')
    match_snapshot(index_path,index_before,stage['staged_index'])
    authority_rows=stage['original_authorities']
    require(len({r['path'] for r in authority_rows})==len(authority_rows)
            and {r['path'] for r in authority_rows}=={str(p) for p in held if p not in (GIT_PATH,stage_path)},
            'Whole original stage authorities missing or extra.')
    for row in authority_rows:match_snapshot(Path(row['path']),held[Path(row['path'])],row)
    sd=stage['stage_directory']; folder=stage_path.parent
    require(sd['path']==str(folder) and normalized(fields(folder.lstat())[:3])==sd['owner']
            and normalized(ancestry(folder))==sd['parents'],'Original stage directory changed.')
    def staged_check():
        terminal(); repository_head(HEAD); index_check(index_before)
        require(sorted(n for n in git('diff','--cached','--name-only','-z').decode().split('\0') if n)==names,
                'Stage scope changed.')
        git('diff','--cached','--check')
        require(indexed_blobs(git,names,expected)==stage['indexed_blobs'],'Indexed original blobs changed.')
        terminal(); index_check(index_before)
    staged_check()
    remote_ref='refs/heads/'+BRANCH
    def remote_head(wanted):
        require(git('ls-remote','--heads','origin',remote_ref).decode().splitlines()==[wanted+'\t'+remote_ref],
                'Remote exact head differs; no force or rebase permitted.')
    remote_head(HEAD); staged_check()
    folder=root/BASE/('attempt-'+COMMIT_ATTEMPT); parents=ancestry(folder)
    require(not os.path.lexists(folder),'Commit/push attempt already reserved.'); folder.mkdir()
    owner=fields(folder.lstat())[:3]
    def commit_dir():
        require(fields(folder.lstat())[:3]==owner and ancestry(folder)==parents
                and folder.resolve(strict=True)==folder,'Original commit directory changed.')
    commit_dir(); staged_check(); remote_head(HEAD)
    # The final network lookup precedes original authority/index proof.
    commit_dir(); terminal(); index_check(index_before)
    git('commit','-m',MESSAGE)
    new_head=git('rev-parse','HEAD').decode().strip()
    require(re.fullmatch('[0-9a-f]{40}',new_head) and new_head!=HEAD,'New commit not observed.')
    require(git('rev-list','--parents','-n','1',new_head).decode().strip()==new_head+' '+HEAD,
            'Commit does not have exact original parent.')
    require(sorted(n for n in git('diff-tree','--no-commit-id','--name-only','-r','-z',new_head).decode().split('\0') if n)==names,
            'Committed change scope differs.')
    require(git('diff','--cached','--name-only','-z')==b'','Unexpected staged remainder.')
    require(indexed_blobs(git,names,expected)==stage['indexed_blobs'],'Committed/indexed bytes changed.')
    repository_head(new_head); commit_dir(); terminal()
    committed_index=hold(index_path); index_check(committed_index)
    value={'schema':'ci-current126-publication-commit36-receipt-v1','status':'exact36_committed_push_pending',
           'old_head':HEAD,'new_head':new_head,'branch':BRANCH,'paths':names,
           'stage_receipt':{'path':str(stage_path),'bytes':args.stage_receipt_bytes,'sha256':args.stage_receipt_sha256},
           'installation_receipt':install_ref,'final_doc':doc_ref,'CI':False,'merge_clearance':False}
    commit_path=folder/'COMMITTED.json'; cp=owned_write(commit_path,encoded(value),ancestry(commit_path))
    repository_head(new_head); commit_dir(); terminal(); index_check(committed_index)
    require(hold(commit_path)==cp,'Original commit receipt changed.')
    # A failed push leaves the committed receipt for root recovery; never recommit/reset/force.
    remote_head(HEAD); repository_head(new_head)
    require(git('diff','--cached','--name-only','-z')==b'','Index changed before push.')
    commit_dir(); terminal(); index_check(committed_index)
    require(hold(commit_path)==cp,'Original commit receipt changed before push.')
    git('push','origin','HEAD:'+remote_ref)
    remote_head(new_head); repository_head(new_head)
    require(git('diff','--cached','--name-only','-z')==b'','Final index scope changed.')
    commit_dir(); terminal(); index_check(committed_index)
    require(hold(commit_path)==cp,'Final commit receipt changed.')
    value.update(status='exact36_committed_and_normal_push_observed',origin=REMOTE,push=True,force=False)
    push_path=folder/'PUSHED.json'; pp=owned_write(push_path,encoded(value),ancestry(push_path))
    repository_head(new_head); remote_head(new_head)
    commit_dir(); terminal(); index_check(committed_index)
    require(hold(commit_path)==cp and hold(push_path)==pp,'Original publication receipts changed.')
    print(json.dumps({'phase':'commit-push','head':new_head,'paths':36,'receipt':str(push_path),
                      'receipt_bytes':len(pp[0]),'receipt_sha256':hashlib.sha256(pp[0]).hexdigest(),
                      'CI':False,'merge_clearance':False}),flush=True)
    repository_head(new_head); remote_head(new_head)
    commit_dir(); terminal(); index_check(committed_index)
    require(hold(commit_path)==cp and hold(push_path)==pp,'Publication receipts changed after footer.')


if __name__ == '__main__':
    main()
