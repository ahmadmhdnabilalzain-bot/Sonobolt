"""Serialized local allowlist publication; original inodes retained as backups."""
from pathlib import Path, PurePosixPath
import argparse, ast, hashlib, json, os, stat, sys

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
BASE=ROOT/'.runtime/discovery-current-ci-integration-preparation'
ATTEMPT=ROOT/'.runtime/discovery-current-ci-local-installation-3c4f9a96e90f49e3b202ceec3387e6d4'
PINS={'SOURCE-PROPOSAL.json':(26816,'c236da02777263b61dd717f0395234462f47cb8201fc0e115213086e453304a0'),'SOURCE-FREEZE.json':(120821,'347522525f3afba919e3a2ee87dea8844224cb6c3db1074e6286dbfe48401fab')}

def parents(path):
    return tuple((str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents if _directory(p))

def _directory(path):
    if not os.path.lexists(path):return False
    assert path.resolve(strict=True)==path and not path.is_symlink() and stat.S_ISDIR(path.lstat().st_mode)
    return True

def stamp(value):
    return (value.st_dev,value.st_ino,value.st_mode,value.st_nlink,value.st_size,value.st_mtime_ns,value.st_ctime_ns)

def hold(path, pin=None):
    ancestry=parents(path);first=stamp(path.lstat())
    assert path.resolve(strict=True)==path and not path.is_symlink() and stat.S_ISREG(first[2]) and first[3]==1 and first[4]<=16*1024**2
    with path.open('rb') as stream:
        assert stamp(os.fstat(stream.fileno()))==first
        raw=stream.read(first[4]+1)
        assert stamp(os.fstat(stream.fileno()))==first
    assert stamp(path.lstat())==first and parents(path)==ancestry and len(raw)==first[4]
    if pin is not None:assert (len(raw),hashlib.sha256(raw).hexdigest())==pin
    return raw,first,ancestry

def relative(spelling):
    value=PurePosixPath(spelling)
    assert isinstance(spelling,str) and str(value)==spelling and not value.is_absolute() and '..' not in value.parts and ':' not in spelling and '\\' not in spelling
    path=ROOT.joinpath(*value.parts);path.relative_to(ROOT)
    assert path.resolve()==path
    return path

def publish(path, raw):
    assert not os.path.lexists(path)
    ancestry=parents(path)
    with path.open('xb') as stream:
        owner=stamp(os.fstat(stream.fileno()))[:4]
        assert stamp(path.lstat())[:4]==owner and owner[3]==1
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
        written=stamp(os.fstat(stream.fileno()))
        assert written[:4]==owner and stamp(path.lstat())==written and parents(path)==ancestry
        proof=hold(path,(len(raw),hashlib.sha256(raw).hexdigest()))
        assert proof[1]==written
    assert hold(path)==proof
    return proof

def main():
    args=argparse.ArgumentParser();args.add_argument('--serialized-no-jobs',required=True,action='store_true')
    args.add_argument('--operator-bytes',required=True,type=int);args.add_argument('--operator-sha256',required=True);options=args.parse_args()
    assert Path.cwd()==ROOT and sys.version_info[:2]==(3,11) and sys.platform=='win32'
    assert not os.path.lexists(ATTEMPT)
    held={BASE/name:hold(BASE/name,pin) for name,pin in PINS.items()}
    own=Path(__file__).absolute();assert own==ROOT/'.runtime/install-reviewed-current-ci-local-once.py'
    held[own]=hold(own,(options.operator_bytes,options.operator_sha256))
    membership={}
    for prefix,count in [('src/djai',116),('tests',126),('scripts',53)]:
        names=sorted(path.relative_to(ROOT).as_posix() for path in (ROOT/prefix).rglob('*.py'))
        assert len(names)==count;membership[prefix]=names
        for spelling in names:held[relative(spelling)]=hold(relative(spelling))
    review=ROOT/'.runtime/discovery-current-ci-source-independent/SOURCE-REVIEW.json'
    held[review]=hold(review,(4308,'ca632dd71b53987c94c0c11b339ab292a3a6d6bfeabc65ed51e0738e6c18ff56'))
    proposal=json.loads(held[BASE/'SOURCE-PROPOSAL.json'][0]);freeze=json.loads(held[BASE/'SOURCE-FREEZE.json'][0])
    frozen=freeze['owned_files']+freeze['external_files']
    assert len(frozen)==freeze['row_count']==588
    for row in frozen:
        path=relative(row['path']);proof=hold(path,(row['bytes'],row['sha256']))
        assert path not in held or held[path]==proof
        held[path]=proof
    targets=proposal['targets'];assert len(targets)==proposal['target_count']==23 and len({x['target'] for x in targets})==23
    buffers={};before={};absent={}
    for item in targets:
        target=relative(item['target']);after=item['after'];assert after['path']==item['target']
        src=relative(item['proposed_path']);proof=hold(src,(after['bytes'],after['sha256']));held[src]=proof;buffers[target]=proof[0]
        if item['before'] is None:
            assert not os.path.lexists(target);absent[target]=parents(target)
        else:
            old=item['before'];assert old['path']==item['target']
            proof=hold(target,(old['bytes'],old['sha256']));held[target]=proof;before[target]=proof
        if target.suffix=='.py':ast.parse(buffers[target].decode('utf-8'))
    def prove(replacements):
        for prefix,names in membership.items():
            assert sorted(path.relative_to(ROOT).as_posix() for path in (ROOT/prefix).rglob('*.py'))==names
        for path,proof in held.items():assert hold(path)==replacements.get(path,proof),str(path)
        for path,ancestry in absent.items():
            if path not in replacements:
                assert not os.path.lexists(path)
                assert tuple(row for row in parents(path) if row[0] in {a[0] for a in ancestry})==ancestry
    prove({})
    ATTEMPT.mkdir();attempt_parent=parents(ATTEMPT);owner=stamp(ATTEMPT.lstat())[:4]
    backups={};stages={};installed={};records=[];receipt=None;created_directories={}
    def final():
        assert stamp(ATTEMPT.lstat())[:4]==owner and parents(ATTEMPT)==attempt_parent
        prove(installed)
        for path,proof in installed.items():assert hold(path)==proof
        for path,proof in backups.items():assert hold(path)==proof
        for path,proof in stages.items():assert hold(path)==proof
        for path,proof in created_directories.items():
            assert path.resolve(strict=True)==path and not path.is_symlink() and stamp(path.lstat())[:4]==proof
    try:
        # Each complete proposed buffer exists before any original leaf is moved.
        for index,target in enumerate(buffers):
            for directory in reversed([target.parent,*target.parent.parents]):
                if directory==ROOT or ROOT in directory.parents:
                    if not os.path.lexists(directory):
                        directory.mkdir();created_directories[directory]=stamp(directory.lstat())[:4]
                    else:_directory(directory)
            stage=target.with_name('.djai-ci-3c4f9a96-'+str(index)+'.tmp')
            stages[stage]=publish(stage,buffers[target])
        final()
        for index,target in enumerate(buffers):
            stage=target.with_name('.djai-ci-3c4f9a96-'+str(index)+'.tmp');stage_proof=stages[stage]
            assert hold(stage)==stage_proof
            backup=None
            if target in before:
                assert hold(target)==before[target]
                backup=ATTEMPT/(str(index)+'.original')
                assert not os.path.lexists(backup)
                os.rename(target,backup)
                old=hold(backup,(len(before[target][0]),hashlib.sha256(before[target][0]).hexdigest()))
                assert old[1][:5]==before[target][1][:5]
                backups[backup]=old
            else:assert not os.path.lexists(target)
            assert not os.path.lexists(target) and hold(stage)==stage_proof
            os.rename(stage,target)
            proof=hold(target,(len(buffers[target]),hashlib.sha256(buffers[target]).hexdigest()))
            assert proof[1][:5]==stage_proof[1][:5]
            installed[target]=proof;del stages[stage]
            records.append({'path':target.relative_to(ROOT).as_posix(),'bytes':len(proof[0]),'sha256':hashlib.sha256(proof[0]).hexdigest(),'published_physical':proof[1],'backup':str(backup) if backup else None,'original_physical':before[target][1] if target in before else None})
        final()
        for target,proof in installed.items():assert hold(target)==proof
        value={'schema':'reviewed-current-ci-local-allowlist-installed-v1','status':'source_installed_tests_and_CI_pending','records':records,'target_count':23,'original_inodes_retained_as_backups':True,'source116_or_permanent126_or_scripts53_changed':False,'serialized_no_jobs_asserted_not_detected':True,'atomic_batch':False,'cloud_changes':False,'tests_executed':False,'CI_success':False,'merge_clearance':False}
        receipt=ATTEMPT/'INSTALLED.json';receipt_proof=publish(receipt,(json.dumps(value,sort_keys=True,indent=2)+'\n').encode())
        final();assert hold(receipt)==receipt_proof
        print(json.dumps({'receipt':str(receipt),'bytes':len(receipt_proof[0]),'sha256':hashlib.sha256(receipt_proof[0]).hexdigest()}),flush=True)
        final();assert hold(receipt)==receipt_proof
    except BaseException:
        # Never restore over a foreign/current file or discard partial source.
        if receipt is not None and receipt.exists():
            try:
                if 'receipt_proof' in locals() and hold(receipt)==receipt_proof:receipt.unlink()
            except OSError:pass
        raise

if __name__=='__main__':main()
