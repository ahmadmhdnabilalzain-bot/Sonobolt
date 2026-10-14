"""One fixed native prune-packed operation after proof of packed duplicates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import zlib

ROOT=Path('/workspaces/djai-engine')
META=Path('/tmp/djai-packed-duplicate-recovery-615e7527334147009806304de7467d6c')
HEAD='d6bd40df73700ace9a5b6f9b5a8a6617d9d4d73d'
GIT=Path('/usr/bin/git')
START=time.monotonic()
HELD={}
WRITTEN={}
COMMANDS=[]
MUTATION_STARTED=False

def sha(body):return hashlib.sha256(body).hexdigest()
def encode(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def identity(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def parents(path):
    result=[]
    for p in path.parents:
        s=p.lstat();assert stat.S_ISDIR(s.st_mode) and p.resolve(strict=True)==p
        result.append((str(p),s.st_dev,s.st_ino,s.st_mode))
    return result
def read(path,maximum=128*1024**2):
    path=Path(path);s=path.lstat();ancestry=parents(path)
    assert stat.S_ISREG(s.st_mode) and not path.is_symlink() and s.st_nlink==1 and s.st_size<=maximum
    with path.open('rb') as f:
        assert identity(os.fstat(f.fileno()))==identity(s)
        body=f.read(maximum+1)
        assert identity(os.fstat(f.fileno()))==identity(s)
    assert len(body)==s.st_size and identity(path.lstat())==identity(s) and parents(path)==ancestry
    return body,dict(path=str(path),bytes=len(body),sha256=sha(body),identity=identity(s),ancestors=ancestry,allocated_bytes=s.st_blocks*512)
def hold(path,expected=None):
    body,row=read(path)
    if expected:assert (row['bytes'],row['sha256'])==(expected['bytes'],expected['sha256']),str(path)
    if str(path) in HELD:assert HELD[str(path)]==row,str(path)
    else:HELD[str(path)]=row
    return body
def rehold():
    for path,row in HELD.items():assert read(Path(path))[1]==row,path
def write_new(name,value):
    body=value if isinstance(value,bytes) else encode(value)
    p=META/name;ancestry=parents(p)
    with p.open('xb') as f:
        initial=os.fstat(f.fileno());owner=identity(initial)[:4]
        WRITTEN[str(p)]=(owner,ancestry)
        assert stat.S_ISREG(initial.st_mode) and initial.st_nlink==1
        assert identity(p.lstat())[:4]==owner and parents(p)==ancestry
        assert f.write(body)==len(body)
        f.flush();os.fsync(f.fileno());final=identity(os.fstat(f.fileno()))
        assert final[:4]==owner and final[4]==len(body)
        assert identity(p.lstat())==final and parents(p)==ancestry
    actual,row=read(p)
    assert actual==body and row['identity']==final and row['ancestors']==ancestry
    assert str(p) not in HELD;HELD[str(p)]=row
    return dict(path=str(p),bytes=len(body),sha256=sha(body))
def retract_complete():
    p=META/'COMPLETE.json';original=WRITTEN.get(str(p))
    if not os.path.lexists(p):return True
    if original is None:return False
    owner,ancestry=original
    assert identity(p.lstat())[:4]==owner and parents(p)==ancestry
    p.unlink()
    return not os.path.lexists(p)
def git(*args):
    assert GIT.resolve(strict=True)==GIT
    remaining=300-(time.monotonic()-START);assert remaining>0
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_OPTIONAL_LOCKS='0',LC_ALL='C',LANG='C')
    command=[str(GIT),'--no-optional-locks','-c','gc.auto=0','-c','maintenance.auto=false',*args]
    p=subprocess.run(command,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=min(60,remaining),check=False)
    assert len(p.stdout)+len(p.stderr)<=16*1024**2
    n=len(COMMANDS);out=write_new(f'command-{n:02d}.stdout',p.stdout);err=write_new(f'command-{n:02d}.stderr',p.stderr)
    COMMANDS.append(dict(argv=command,returncode=p.returncode,stdout=out,stderr=err))
    assert p.returncode==0,(args,p.returncode,p.stderr.decode(errors='replace')[:500])
    return p.stdout
def dryrun(body):
    lines=body.decode('ascii').splitlines()
    pattern=re.compile(r'rm -f (\.git/objects/[0-9a-f]{2}/[0-9a-f]{38})\Z')
    paths=[]
    for line in lines:
        match=pattern.fullmatch(line);assert match,line;paths.append(match.group(1))
    assert len(paths)==len(set(paths))
    return sorted(paths)
def loose_snapshot():
    rows={}
    for folder in sorted((ROOT/'.git/objects').iterdir()):
        if not re.fullmatch('[0-9a-f]{2}',folder.name):continue
        assert folder.is_dir() and not folder.is_symlink()
        for p in sorted(folder.iterdir()):
            assert re.fullmatch('[0-9a-f]{38}',p.name),str(p)
            _,row=read(p,16*1024**2);rows[p.relative_to(ROOT).as_posix()]=row
    return rows
def metadata_members():
    rows=[]
    for p in sorted((ROOT/'.git').rglob('*')):
        relative=p.relative_to(ROOT/'.git').as_posix()
        if relative.startswith('objects/'):continue
        assert not p.is_symlink(),str(p)
        if p.is_file():assert not p.name.endswith('.lock'),str(p);rows.append(relative)
    return rows
def pack_members():
    folder=ROOT/'.git/objects/pack'
    rows=[]
    for p in sorted(folder.iterdir()):
        assert p.is_file() and not p.is_symlink(),str(p)
        assert re.fullmatch(r'pack-[0-9a-f]{40}\.(?:pack|idx|rev|bitmap|keep|promisor)',p.name),p.name
        rows.append(p.name)
    return rows
def source_members(folder):
    return sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))

def main():
    global MUTATION_STARTED
    parser=argparse.ArgumentParser()
    parser.add_argument('--operator-sha256',required=True)
    parser.add_argument('--input-sha256',required=True)
    parser.add_argument('--no-other-git-writers',action='store_true',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and Path.cwd()==ROOT and Path(__file__).absolute()==META/'prune_packed_once.py'
    own=hold(Path(__file__));assert sha(own)==args.operator_sha256
    raw=hold(META/'INPUT.json');assert sha(raw)==args.input_sha256
    spec=json.loads(raw);assert spec['expected_head']==HEAD and len(spec['expected_duplicate_paths'])==341
    expected=spec['expected_duplicate_paths'];assert expected==sorted(set(expected))
    assert all(re.fullmatch(r'\.git/objects/[0-9a-f]{2}/[0-9a-f]{38}',n) for n in expected)
    assert spec['source_freeze']['sha256']=='38012486ac6eb8efbffc52ed2eeb334424691acd3d9958e7cd6025c597205419'
    assert len(spec['external_source_rows'])==314
    hold(GIT)
    assert git('rev-parse','--absolute-git-dir').decode().strip()==str(ROOT/'.git')
    assert git('rev-parse','HEAD').decode().strip()==HEAD
    assert not (ROOT/'.git/objects/info/alternates').exists()
    tracked=git('ls-files','-z');status=git('status','--porcelain=v1','-z','--untracked-files=normal')
    refs=git('show-ref','--head','--dereference')
    tracked_names=tracked.decode('utf-8').split('\0')[:-1]
    assert len(tracked_names)==len(set(tracked_names))
    tracked_symlinks={};tracked_absent=[]
    for name in tracked_names:
        p=ROOT/name;assert not Path(name).is_absolute() and '..' not in Path(name).parts
        if p.is_symlink():tracked_symlinks[name]=(identity(p.lstat()),os.readlink(p),parents(p))
        elif p.exists():hold(p)
        else:assert name.encode() in status;tracked_absent.append(name)
    metamembers=metadata_members()
    for name in metamembers:hold(ROOT/'.git'/name)
    source_before={name:source_members(name) for name in ['src/djai','tests','scripts']}
    assert source_before['src/djai']==spec['production_members'] and len(source_before['src/djai'])==116
    assert source_before['tests']==spec['permanent_test_members'] and len(source_before['tests'])==126
    assert source_before['scripts']==spec['script_members']
    for row in spec['external_source_rows']:hold(ROOT/row['path'],row)
    packnames=pack_members()
    assert len([n for n in packnames if n.endswith('.pack')])==10
    assert len([n for n in packnames if n.endswith('.idx')])==10
    for name in packnames:hold(ROOT/'.git/objects/pack'/name)
    packed={}
    for name in packnames:
        if not name.endswith('.idx'):continue
        listing=git('verify-pack','-v',str(ROOT/'.git/objects/pack'/name)).decode('ascii')
        for line in listing.splitlines():
            parts=line.split()
            if parts and re.fullmatch('[0-9a-f]{40}',parts[0]):
                assert len(parts)>=5 and parts[1] in ('blob','tree','commit','tag')
                packed.setdefault(parts[0],[]).append(dict(index=name,type=parts[1],size=int(parts[2]),compressed_size=int(parts[3]),offset=int(parts[4])))
    git('fsck','--full','--strict')
    before=loose_snapshot();assert len(before)==475
    assert dryrun(git('prune-packed','-n'))==expected
    duplicate_proofs=[]
    for name in expected:
        oid=name.replace('.git/objects/','').replace('/','');assert oid in packed
        body,row=read(ROOT/name,16*1024**2);assert row==before[name]
        decoder=zlib.decompressobj();decoded=decoder.decompress(body,64*1024**2+1)
        assert len(decoded)<=64*1024**2 and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
        assert hashlib.sha1(decoded).hexdigest()==oid
        header,content=decoded.split(b'\0',1);kind,size=header.decode('ascii').split(' ')
        assert len(content)==int(size) and all(x['type']==kind and x['size']==len(content) for x in packed[oid])
        duplicate_proofs.append(dict(path=name,object_id=oid,loose=row,verified_packed_copies=packed[oid]))
    before_available=os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize
    retained=dict(head=HEAD,refs_sha256=sha(refs),index=HELD.get(str(ROOT/'.git/index')),tracked_list_sha256=sha(tracked),tracked_count=len(tracked_names),tracked_absent=tracked_absent,tracked_symlinks=tracked_symlinks,status_sha256=sha(status),source_members=source_before,metadata_members=metamembers,pack_members=packnames,held_files=HELD,loose_before=before,duplicates=duplicate_proofs,available_before=before_available)
    write_new('BEFORE.json',retained)
    # The immediately preceding dry run and complete original rehold constrain
    # the one native mutation. No shell, repack, gc, ref or log operation occurs.
    rehold();assert pack_members()==packnames and metadata_members()==metamembers and loose_snapshot()==before
    assert dryrun(git('prune-packed','-n'))==expected
    write_new('ATTEMPT.json',dict(operation='git prune-packed',duplicate_count=341,only_verified_packed_duplicates=True))
    MUTATION_STARTED=True
    git('prune-packed')
    after=loose_snapshot();assert after=={n:r for n,r in before.items() if n not in expected}
    rehold();assert pack_members()==packnames and metadata_members()==metamembers
    assert git('rev-parse','HEAD').decode().strip()==HEAD
    assert git('show-ref','--head','--dereference')==refs and git('ls-files','-z')==tracked
    assert git('status','--porcelain=v1','-z','--untracked-files=normal')==status
    for name,value in tracked_symlinks.items():
        p=ROOT/name;assert (identity(p.lstat()),os.readlink(p),parents(p))==value
    assert all(not os.path.lexists(ROOT/name) for name in tracked_absent)
    assert {name:source_members(name) for name in source_before}==source_before
    for name in packnames:
        if name.endswith('.idx'):git('verify-pack','-s',str(ROOT/'.git/objects/pack'/name))
    git('fsck','--full','--strict');assert dryrun(git('prune-packed','-n'))==[]
    rehold();assert loose_snapshot()==after and pack_members()==packnames and metadata_members()==metamembers
    available=os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize
    receipt=dict(status='native_prune_packed_completed_verified_duplicates_only',removed_loose_count=341,remaining_loose_count=len(after),removed_compressed_bytes=sum(before[n]['bytes'] for n in expected),removed_allocated_bytes=sum(before[n]['allocated_bytes'] for n in expected),available_before=before_available,available_after=available,available_delta=available-before_available,head_unchanged=HEAD,refs_index_tracked_worktree_source_pack_authority_unchanged=True,full_fsck_before_after_passed=True,commands=COMMANDS,elapsed_seconds=time.monotonic()-START,unique_objects_removed=False,canonical_source_changed=False)
    result=write_new('COMPLETE.json',receipt)
    rehold();assert loose_snapshot()==after and pack_members()==packnames and metadata_members()==metamembers
    assert {name:source_members(name) for name in source_before}==source_before
    print(json.dumps(result),flush=True)
    rehold();assert loose_snapshot()==after and pack_members()==packnames and metadata_members()==metamembers
    assert {name:source_members(name) for name in source_before}==source_before

if __name__=='__main__':
    try:main()
    except BaseException as error:
        retracted=False;retraction_error=None
        try:retracted=retract_complete()
        except BaseException as cleanup_error:retraction_error=dict(type=type(cleanup_error).__name__,message=str(cleanup_error)[:1000])
        failure=dict(status='failed_no_success_receipt' if retracted else 'failed_success_receipt_retraction_unconfirmed',success_receipt_absent=retracted,retraction_error=retraction_error,mutation_started=MUTATION_STARTED,error=dict(type=type(error).__name__,message=str(error)[:2000]),commands=COMMANDS,elapsed_seconds=time.monotonic()-START)
        try:write_new('FAILURE.json',failure)
        except BaseException:pass
        raise
