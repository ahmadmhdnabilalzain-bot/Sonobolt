"""Root-only exact workflow installation and index staging; never commit or push."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess

MAX_LEAF = 16*1024**2
MAX_GIT = 64*1024**2
PLAN = {'path': 'development/turbo-current-ci-publication-stage-successor/STAGE-PLAN.json', 'bytes': 536074, 'sha256': '5408686c00afa1ef918acfa143c98d3478c0dda8d312480102fa9a5f5ee660df'}
WORKFLOWS = {'bytes': 2514, 'path': 'development/turbo-current-ci-publication-stage-successor/WORKFLOW-REPLACEMENTS.json', 'sha256': '5c7baff7e54eae9aed9bc68c199984e4c04792a0a807e5e5a6846e5bdd2585c4'}
ATTEMPT = '602c80f1a5694a67bfd2f6a18677c665'
GIT_PATH = Path('C:/Program Files/Git/cmd/git.exe')
GIT_BYTES = 46920
GIT_SHA = '7b7971dd13f0c3a284e538601f2f9770b3a87dfaccb5fb52d68141c67ed22364'
WORKFLOW_TARGETS = ('.github/workflows/verify.yml', '.github/workflows/qualify-integration.yml')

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



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--self-bytes', required=True, type=int)
    parser.add_argument('--self-sha256', required=True)
    parser.add_argument('--install-and-stage', required=True, action='store_true')
    args = parser.parse_args(); root = args.root
    require(root.is_absolute() and root.resolve(strict=True) == root
            and Path.cwd().resolve(strict=True) == root, 'Exact repository/cwd required.')
    self_path = Path(__file__).absolute()
    require(self_path == root/'.runtime/turbo-current-ci-stage-git-interface-successor/install_workflows_and_stage_once.py',
            'Original operator path differs.')
    require(not any(name.startswith('GIT_') for name in os.environ), 'Caller Git injection environment refused.')
    held = {self_path:hold(self_path,(args.self_bytes,args.self_sha256))}
    def retain(row):
        row_shape(row); path = relative(root,row['path']); proof = hold(path,(row['bytes'],row['sha256']))
        require(path not in held or held[path] == proof,'Contradictory original authority.')
        held[path] = proof; return path,proof
    _,pp = retain(PLAN); _,wp = retain(WORKFLOWS)
    plan = decode(pp[0]); workflows = decode(wp[0])
    require(plan['status'] == 'source_only_doc_refreshed_post_install14_not_staged'
            and plan['counts']['distinct_allowed_paths'] == 624 and len(plan['rows']) == 624,
            'Exact reviewed stage plan differs.')
    rows = plan['rows']; names = [row['expected']['path'] for row in rows]
    require(names == sorted(set(names)) and not any(name.startswith(('.runtime/','models/','.venv/')) for name in names),
            'Unsafe or duplicate staging allowlist.')
    expected = {row['expected']['path']:row['expected'] for row in rows}
    changed = {row['expected']['path'] for row in rows if row['prospective_change_against_head']}
    require(len(changed) == plan['counts']['proposed_changed_paths_against_head'] == 64,
            'Exact prospective change subset differs.')
    require([e['target'] for e in workflows['entries']] == list(WORKFLOW_TARGETS)
            and workflows['head'] == plan['head'], 'Exact workflow2 plan differs.')
    retain(plan['source_successor']); retain(plan['installation_manifest'])
    retain(plan['installed14_original_receipt']); retain(plan['full1624_qualification'])
    for row in rows:
        retain(row['material'])
        if row['expected']['path'] not in WORKFLOW_TARGETS: retain(row['expected'])
    before = {}; materials = []
    for entry in workflows['entries']:
        target,original = retain(entry['before']); _,copy = retain(entry['preserved_original']); _,body = retain(entry['material'])
        require(original[0] == copy[0] and identity(body[0]) == (entry['after']['bytes'],entry['after']['sha256'])
                and entry['after'] == expected[entry['target']], 'Original workflow association differs.')
        before[target] = original; materials.append((target,body[0],entry))
    attrs = root/'.gitattributes'; held[attrs] = hold(attrs)
    git_proof = hold(GIT_PATH,(GIT_BYTES,GIT_SHA)); held[GIT_PATH] = git_proof
    env = dict(os.environ); env['GIT_OPTIONAL_LOCKS'] = '0'
    def git(*argv,input=None):
        require(hold(GIT_PATH) == git_proof,'Original Git executable changed.')
        result = subprocess.run([str(GIT_PATH),*argv],cwd=root,env=env,input=input,
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120,check=False)
        require(result.returncode == 0 and len(result.stdout) <= MAX_GIT and len(result.stderr) <= MAX_LEAF,
                'Bounded Git operation failed: '+str(argv))
        require(hold(GIT_PATH) == git_proof,'Original Git executable changed after operation.')
        return result.stdout
    require(git('rev-parse','HEAD').decode().strip() == plan['head'],'Original HEAD changed.')
    require(Path(git('rev-parse','--show-toplevel').decode().strip()).resolve() == root,'Git repository differs.')
    require(git('diff','--cached','--name-only','-z') == b'' and git('ls-files','--unmerged','-z') == b'',
            'Index must be clean and merged before any workflow write.')
    index_spelling = git('rev-parse','--git-path','index').decode().strip()
    index_path = Path(index_spelling); index_path = index_path if index_path.is_absolute() else root/index_path
    index_path = index_path.resolve(strict=True); index_before = hold(index_path)
    require(not os.path.lexists(index_path.with_name(index_path.name+'.lock')),'Index lock already exists.')
    source_members = sorted(name for name in expected if name.startswith('src/djai/') and name.endswith('.py'))
    test_members = sorted(name for name in expected if name.startswith('tests/') and name.endswith('.py'))
    require(len(source_members) == 116 and len(test_members) == 125,'Full canonical epoch absent.')
    def membership():
        require(sorted(q.relative_to(root).as_posix() for q in (root/'src/djai').glob('*.py')) == source_members
                and sorted(q.relative_to(root).as_posix() for q in (root/'tests').rglob('*.py')) == test_members,
                'Whole source/test membership changed.')
    membership(); reprove(held,{})
    _,nul = retain(plan['nul_allowlist'])
    require(nul[0] == b''.join(name.encode()+b'\0' for name in names),'Exact NUL pathspec differs.')
    folder = root/'.runtime/turbo-current-ci-stage-git-interface-successor'/('attempt-'+ATTEMPT)
    parents = ancestry(folder); require(not os.path.lexists(folder),'One-use attempt already exists.'); folder.mkdir()
    owner = fields(folder.lstat())[:3]
    def directory_proof():
        require(fields(folder.lstat())[:3] == owner and ancestry(folder) == parents
                and folder.resolve(strict=True) == folder,'Original attempt directory changed.')
    stages = {}; backups = {}; published = {}; receipt = None
    try:
        for number,(target,body,entry) in enumerate(materials):
            directory_proof(); reprove(held,{}); membership()
            path = folder/(str(number)+'-workflow-original.txt'); backups[path] = owned_write(path,held[target][0],ancestry(path))
            temporary = target.with_name(target.name+'.stage-'+ATTEMPT+'.tmp')
            require(not os.path.lexists(temporary),'Original workflow staging collision.')
            stages[target] = (temporary,owned_write(temporary,body,held[target][2]))
        directory_proof(); reprove(held,{}); reprove(backups,{}); membership()
        require(hold(index_path) == index_before and git('diff','--cached','--name-only','-z') == b'',
                'Index changed before workflow publication.')
        for target,body,entry in materials:
            directory_proof(); reprove(held,published); reprove(backups,{}); membership()
            temporary,proof = stages[target]
            require(hold(target) == before[target] and hold(temporary) == proof,'Original workflow owner changed.')
            os.replace(temporary,target); current = hold(target,identity(body))
            require(current[1][:6] == proof[1][:6] and current[2] == proof[2],'Published workflow lost original stage owner.')
            published[target] = current
        directory_proof(); reprove(held,published); reprove(backups,{}); membership()
        require(hold(index_path) == index_before and git('diff','--cached','--name-only','-z') == b'',
                'Foreign index mutation before exact staging.')
        # Explicit exact NUL allowlist only; no blanket add and no commit/push.
        git('--literal-pathspecs','add','--pathspec-from-file='+str(root/plan['nul_allowlist']['path']),'--pathspec-file-nul')
        # Capture the Git-produced epoch before all independent scope/blob validation.
        staged_index = hold(index_path)
        require(git('rev-parse','HEAD').decode().strip() == plan['head'],'HEAD changed during staging.')
        require(git('ls-files','--unmerged','-z') == b'','Unmerged index after staging.')
        actual = {name for name in git('diff','--cached','--name-only','-z').decode().split('\0') if name}
        require(actual == changed,'Unexpected or missing staged changes.')
        payload = git('cat-file','--batch',input=b''.join((':'+name+'\n').encode() for name in names))
        cursor = 0; indexed = []
        for name in names:
            end = payload.index(b'\n',cursor); header = payload[cursor:end].decode(); cursor = end+1
            require(not header.endswith(' missing'),'Required indexed blob missing.')
            oid,kind,size = header.split(); require(kind == 'blob','Indexed authority is not a blob.'); size = int(size)
            body = payload[cursor:cursor+size]; cursor += size
            require(payload[cursor:cursor+1] == b'\n','Malformed index batch.'); cursor += 1
            require(identity(body) == (expected[name]['bytes'],expected[name]['sha256']),'Indexed bytes differ: '+name)
            indexed.append({'path':name,'bytes':size,'sha256':hashlib.sha256(body).hexdigest(),'git_blob':oid})
        require(cursor == len(payload),'Extra index batch output.')
        directory_proof(); reprove(held,published); reprove(backups,{}); membership()
        require(hold(index_path) == staged_index,'Git-produced index changed during scope/blob validation.')
        require(not os.path.lexists(index_path.with_name(index_path.name+'.lock')),'Git index lock remains.')
        value = {'schema':'turbo-current-workflow2-stage624-receipt-v1','status':'workflows_installed_exact_index_staged_no_commit_or_push',
                 'head':plan['head'],'attempt':ATTEMPT,'stage_plan':PLAN,'staged_changed_paths':sorted(actual),
                 'indexed_all624':indexed,'original_index_sha256':hashlib.sha256(index_before[0]).hexdigest(),
                 'verified_new_index_sha256':hashlib.sha256(staged_index[0]).hexdigest(),
                 'original_workflow_owners':[{'identity':entry['before'],'physical':before[target][1],'parents':before[target][2]} for target,_,entry in materials],
                 'workflow_backups':[{'path':str(q),'physical':proof[1],'parents':proof[2],'sha256':hashlib.sha256(proof[0]).hexdigest()} for q,proof in backups.items()],
                 'published_workflow_owners':[{'path':str(q),'physical':proof[1],'parents':proof[2]} for q,proof in published.items()],
                 'commit':False,'push':False,'tests':False,'CI':False,'merge_clearance':False}
        receipt_path = folder/'STAGED.json'; receipt = (receipt_path,owned_write(receipt_path,encoded(value),ancestry(receipt_path)))
        directory_proof(); reprove(held,published); reprove(backups,{}); membership()
        require(hold(index_path) == staged_index and hold(receipt_path) == receipt[1],'Final index/receipt changed.')
        print(json.dumps({'staged_changed':len(actual),'verified_indexed':len(indexed),'receipt':str(receipt_path),
                          'receipt_bytes':len(receipt[1][0]),'receipt_sha256':hashlib.sha256(receipt[1][0]).hexdigest(),
                          'commit':False,'push':False,'CI':False,'merge_clearance':False}),flush=True)
        directory_proof(); reprove(held,published); reprove(backups,{}); membership()
        require(hold(index_path) == staged_index and hold(receipt_path) == receipt[1],'Final index/receipt changed after footer.')
    except BaseException:
        if receipt is not None:remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        for temporary,proof in stages.values():remove_owned(temporary,proof[1][:4],proof[2])
        # Never reset the index or overwrite foreign changes. Preserve partial state for root review.
        raise


if __name__ == '__main__':
    main()
