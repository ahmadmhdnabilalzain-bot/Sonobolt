"""Root-only lossless cold archive of four explicit terminal scratch trees; no imports/DSP."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
import tarfile
import time
ROOT=Path('/workspaces/djai-engine')
NAMES=(
 'installed-full-suite-a59a41ffe3ff4a84937a19f190d986b9',
 'turbo-full-7bd79b7a2eb7489bba73a430f25b2782',
 'queue-full_permanent_suite-4c5f37b2bfc548c3a87da4a845e0d53e',
 'queue-integrity-fullsuite-cc873f0bc2634a2c887f6ad47ee348fa')
BASE=ROOT/'.runtime/verification-workspaces'
ARCHIVE=Path('/tmp/djai-four-terminal-scratch-20261010.tar')
RECEIPT=Path('/tmp/djai-four-terminal-scratch-20261010-receipt.json')
MAX_BYTES=5*1024**3
CHUNK=1024**2
def check(ok,message):
    if not ok:raise ValueError(message)
def fields(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def parents(path):
    rows=[]
    for p in path.parents:
        s=p.lstat()
        check(stat.S_ISDIR(s.st_mode) and not p.is_symlink() and p.resolve(strict=True)==p,'Indirect ancestry')
        rows.append((str(p),s.st_dev,s.st_ino,s.st_mode))
    return rows
def file_hash(path,row):
    check(fields(path.lstat())==tuple(row['physical']) and parents(path)==row['parents'],'Original file replaced')
    digest=hashlib.sha256();count=0
    with path.open('rb') as stream:
        check(fields(os.fstat(stream.fileno()))==tuple(row['physical']),'Original FD changed')
        while True:
            chunk=stream.read(CHUNK)
            if not chunk:break
            count+=len(chunk);digest.update(chunk)
        check(fields(os.fstat(stream.fileno()))==tuple(row['physical']),'Original FD changed after read')
    check(fields(path.lstat())==tuple(row['physical']) and parents(path)==row['parents'],'Original leaf changed')
    check(count==row['bytes'],'Original length changed')
    return digest.hexdigest()
def inventory():
    rows=[];total=0;device=BASE.lstat().st_dev
    for name in NAMES:
        original=BASE/name
        check(original.is_dir() and not original.is_symlink() and original.resolve(strict=True)==original,'Direct exact root required')
        pending=[original]
        while pending:
            p=pending.pop();s=p.lstat();relative=p.relative_to(BASE).as_posix()
            check(s.st_dev==device,'Unexpected mount boundary')
            row={'path':relative,'physical':fields(s),'parents':parents(p)}
            if stat.S_ISDIR(s.st_mode):
                row['kind']='directory';pending.extend(sorted(p.iterdir(),reverse=True))
            elif stat.S_ISREG(s.st_mode):
                check(s.st_nlink==1,'Hardlinked scratch file refused')
                row.update(kind='file',bytes=s.st_size);total+=s.st_size
                check(total<=MAX_BYTES,'Cold input bound exceeded')
                row['sha256']=file_hash(p,row)
            elif stat.S_ISLNK(s.st_mode):
                target=os.readlink(p)
                check(p.resolve(strict=True).is_relative_to(original),'Symlink target outside its exact scratch root')
                row.update(kind='symlink',target=target)
            else:raise ValueError('Unsupported scratch entry')
            rows.append(row)
            check(len(rows)<=50000 and len(p.relative_to(original).parts)<=24,'Cold traversal bound exceeded')
    return sorted(rows,key=lambda r:r['path']),total
def encode(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def metadata_write(path,value):
    body=encode(value);parent=parents(path)
    with path.open('xb') as stream:
        owner=fields(os.fstat(stream.fileno()));stream.write(body);stream.flush();os.fsync(stream.fileno())
        written=fields(os.fstat(stream.fileno()))
        check(written[:4]==owner[:4] and written[4]==len(body),'Owned receipt writer changed')
    check(fields(path.lstat())==written and parents(path)==parent,'Owned receipt pathname differs from original FD')
    with path.open('rb') as stream:
        check(fields(os.fstat(stream.fileno()))==written,'Owned receipt read FD differs')
        check(stream.read(len(body)+1)==body,'Owned receipt readback differs')
        check(fields(os.fstat(stream.fileno()))==written,'Owned receipt read FD changed')
    check(fields(path.lstat())==written and parents(path)==parent,'Owned receipt changed after readback')
def no_owned_users():
    """Reject every observable same-user cwd/FD in exact trees; do not expose commands."""
    checked=0
    roots=[str(BASE/name) for name in NAMES]
    def inside(value):
        return any(value==p or value.startswith(p+'/') for p in roots)
    for proc in Path('/proc').iterdir():
        if not proc.name.isdecimal():continue
        try:
            if proc.stat().st_uid!=os.getuid():continue
            cwd=os.readlink(proc/'cwd')
            check(not inside(cwd),'Same-user process cwd still uses cold input')
            for fd in (proc/'fd').iterdir():
                try:value=os.readlink(fd)
                except FileNotFoundError:continue
                check(not inside(value),'Same-user process FD still uses cold input')
            checked+=1
        except FileNotFoundError:continue
        except PermissionError as error:raise ValueError('Cannot observe same-user cold-input process') from error
    return {'same_user_observed_processes':checked,'scope':'Observable same-user cwd/FD; other-user/kernel/unobserved process access not asserted.'}
def expired(signum,frame):raise TimeoutError('Cold archival 300-second bound expired')
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--self-bytes',type=int,required=True)
    parser.add_argument('--self-sha256',required=True);args=parser.parse_args()
    check(sys.platform=='linux' and Path.cwd()==ROOT and Path(__file__)==ROOT/'.runtime/archive_four_terminal_scratch_once.py','Exact root/operator required')
    own=Path(__file__).read_bytes()
    check(len(own)==args.self_bytes and hashlib.sha256(own).hexdigest()==args.self_sha256,'Original operator differs')
    check(not os.path.lexists(ARCHIVE) and not os.path.lexists(RECEIPT),'One-use cold outputs already exist')
    signal.signal(signal.SIGALRM,expired);signal.alarm(300);started=time.monotonic()
    state={'status':'preparing','roots':list(NAMES),'archive':str(ARCHIVE),'deleted_entries':[],
           'limitations':['Archived physical stamps describe originals before retirement; restored inodes would differ.',
                          'Checked original ownership around reads and unlink; no kernel compare-and-swap claim.'],
           'active_sources_current_models_or_current_evaluation_roots_retired':False}
    try:
        state['before_inventory_process_observation']=no_owned_users()
        rows,total=inventory();check(total>=1024**3,'Unexpected small cold input set')
        original_rows=encode(rows)
        archive_parent=parents(ARCHIVE)
        with ARCHIVE.open('xb') as raw:
            archive_owner=fields(os.fstat(raw.fileno()))[:4]
            with tarfile.open(fileobj=raw,mode='w',format=tarfile.PAX_FORMAT) as archive:
                for row in rows:
                    path=BASE/row['path']
                    check(fields(path.lstat())==tuple(row['physical']) and parents(path)==row['parents'],'Original archive input changed')
                    info=archive.gettarinfo(str(path),arcname=row['path'])
                    if row['kind']=='file':
                        with path.open('rb') as stream:
                            check(fields(os.fstat(stream.fileno()))==tuple(row['physical']),'Archive input FD differs')
                            archive.addfile(info,stream)
                            check(fields(os.fstat(stream.fileno()))==tuple(row['physical']),'Archive input FD changed')
                    else:archive.addfile(info)
                    check(fields(path.lstat())==tuple(row['physical']) and parents(path)==row['parents'],'Archive input leaf changed')
            raw.flush();os.fsync(raw.fileno())
            archive_stamp=fields(os.fstat(raw.fileno()))
            check(archive_stamp[:4]==archive_owner,'Original archive writer changed')
        check(fields(ARCHIVE.lstat())==archive_stamp and parents(ARCHIVE)==archive_parent,'Original archive pathname differs from original final FD')
        archive_digest=hashlib.sha256()
        with ARCHIVE.open('rb') as stream:
            check(fields(os.fstat(stream.fileno()))==archive_stamp,'Archive FD differs')
            while True:
                chunk=stream.read(CHUNK)
                if not chunk:break
                archive_digest.update(chunk)
            check(fields(os.fstat(stream.fileno()))==archive_stamp,'Archive FD changed')
        with tarfile.open(ARCHIVE,'r') as archive:
            members=archive.getmembers()
            check(len(members)==len(rows) and [m.name for m in members]==[r['path'] for r in rows],'Archive complete membership differs')
            for member,row in zip(members,rows):
                if row['kind']=='file':
                    check(member.isfile() and member.size==row['bytes'],'Archive file kind/size differs')
                    digest=hashlib.sha256()
                    with archive.extractfile(member) as stream:
                        while True:
                            chunk=stream.read(CHUNK)
                            if not chunk:break
                            digest.update(chunk)
                    check(digest.hexdigest()==row['sha256'],'Archive full byte identity differs')
                elif row['kind']=='directory':check(member.isdir(),'Archive directory differs')
                else:check(member.issym() and member.linkname==row['target'],'Archive literal symlink differs')
        check(fields(ARCHIVE.lstat())==archive_stamp and parents(ARCHIVE)==archive_parent,'Archive changed after complete readback')
        state['before_retirement_process_observation']=no_owned_users()
        current,current_total=inventory()
        check(encode(current)==original_rows and current_total==total,'Original complete tree changed before retirement')
        state.update(status='archive_verified_before_retirement',archive_bytes=archive_stamp[4],
                     archive_sha256=archive_digest.hexdigest(),original_bytes=total,rows=rows)
        # Persist complete recovery inventory before any original entry is removed.
        metadata_write(Path('/tmp/djai-four-terminal-scratch-20261010-before-retirement.json'),state)
        for row in sorted(rows,key=lambda r:(len(Path(r['path']).parts),r['path']),reverse=True):
            path=BASE/row['path']
            check(path.relative_to(BASE).parts[0] in NAMES and parents(path)==row['parents'],'Retirement outside exact original root')
            if row['kind']=='directory':
                check(fields(path.lstat())[:3]==tuple(row['physical'])[:3],'Original directory replaced')
                path.rmdir()
            else:
                check(fields(path.lstat())==tuple(row['physical']),'Original retirement leaf replaced')
                if row['kind']=='file':check(file_hash(path,row)==row['sha256'],'Original retirement bytes changed')
                else:check(os.readlink(path)==row['target'],'Original retirement symlink changed')
                check(fields(ARCHIVE.lstat())==archive_stamp and parents(ARCHIVE)==archive_parent,'Archive changed during retirement')
                path.unlink()
            state['deleted_entries'].append(row['path'])
        check(all(not os.path.lexists(BASE/name) for name in NAMES),'Named original root remains')
        check(fields(ARCHIVE.lstat())==archive_stamp and parents(ARCHIVE)==archive_parent,'Archive terminal owner differs')
        state.update(status='complete_lossless_archive_original_scratch_retired',elapsed_seconds=time.monotonic()-started)
        metadata_write(RECEIPT,state)
        print(json.dumps({key:state[key] for key in ('status','archive','archive_bytes','archive_sha256','original_bytes','elapsed_seconds')},sort_keys=True),flush=True)
        check(fields(ARCHIVE.lstat())==archive_stamp and parents(ARCHIVE)==archive_parent,'Archive changed after footer')
    except BaseException as error:
        state.update(status='failed_original_archive_and_partial_retirement_preserved',error=type(error).__name__+': '+str(error),elapsed_seconds=time.monotonic()-started)
        try:metadata_write(Path('/tmp/djai-four-terminal-scratch-20261010-failure.json'),state)
        except BaseException as retained:error.add_note('Failure receipt: '+str(retained))
        raise
if __name__=='__main__':main()
