"""Read-only B03 readiness and original corpus byte proof; never imports project."""
import hashlib
import json
from pathlib import Path
import stat
import time

ROOT = Path('/workspaces/djai-engine')
FOLDER = ROOT/'development/generated-intro-tempo-candidate/musical_qualification'
FREEZE_PIN = (22652,'45b5a107cbbfc68dcd39dae56cb7279cd155da0617d4c57c4389872500390f53')
STARTED = time.monotonic()
MAX_SECONDS = 60


def physical(path):
    value=path.lstat()
    if (not path.is_absolute() or path.resolve()!=path or path.is_symlink()
            or not stat.S_ISREG(value.st_mode) or value.st_nlink!=1):
        raise ValueError('Original regular single-link physical file required.')
    parents=[]
    for p in path.parents:
        v=p.lstat()
        if p.resolve()!=p or p.is_symlink() or not stat.S_ISDIR(v.st_mode):
            raise ValueError('Original physical directory required.')
        parents.append((str(p),v.st_dev,v.st_ino,v.st_mode))
    return (value.st_dev,value.st_ino,value.st_mode,value.st_nlink,value.st_size,
            value.st_mtime_ns,value.st_ctime_ns),tuple(parents)


def prove(path,expected):
    original=physical(path);h=hashlib.sha256();count=0
    with path.open('rb') as handle:
        for block in iter(lambda:handle.read(1024*1024),b''):
            if time.monotonic()-STARTED>MAX_SECONDS:
                raise TimeoutError('Bounded metadata-only proof expired.')
            h.update(block);count+=len(block)
    if count!=expected['bytes'] or h.hexdigest()!=expected['sha256'] or physical(path)!=original:
        raise ValueError('Original bytes/physical identity differ from pinned row.')
    return {'path':str(path),**expected,'physical':original}


def main():
    errors=[];rows=[];corpus=[]
    freeze_path=FOLDER/'B03-REVIEWED-LAUNCH-FREEZE.json'
    prove(freeze_path,{'bytes':FREEZE_PIN[0],'sha256':FREEZE_PIN[1]})
    freeze=json.loads(freeze_path.read_bytes())
    for field,base in [('files',FOLDER),('external_files',ROOT)]:
        for name,expected in freeze[field].items():
            path=base/name
            try:rows.append(prove(path,expected))
            except (OSError,ValueError,TimeoutError) as error:
                errors.append({'path':str(path),'error':str(error),'field':field})
    # Only metadata protocol is parsed. Source audio bytes are streamed for SHA;
    # neither audio nor JAMS contents are decoded/interpreted.
    protocol=json.loads((FOLDER/'B03-PROTOCOL.json').read_bytes())
    expected_corpus=[(protocol['manifest_relative_path'],protocol['manifest_bytes'],protocol['manifest_sha256'])]
    for case in protocol['cases']:
        for prefix in ('audio','annotation'):
            expected_corpus.append((case[prefix+'_relative_path'],case[prefix+'_bytes'],case[prefix+'_sha256']))
    for name,count,sha in expected_corpus:
        try:corpus.append(prove(ROOT/name,{'bytes':count,'sha256':sha}))
        except (OSError,ValueError,TimeoutError) as error:
            errors.append({'path':str(ROOT/name),'error':str(error),'field':'original_corpus'})
    actual=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    expected=sorted(n for n in freeze['external_files'] if n.startswith('src/djai/') and n.endswith('.py'))
    if actual!=expected or len(actual)!=114:
        errors.append({'field':'source_membership','error':'Actual production membership differs.'})
    # Recheck every captured physical/full-byte authority after metadata reads.
    for original in rows+corpus:
        try:
            new=prove(Path(original['path']),{k:original[k] for k in ('bytes','sha256')})
            if new['physical']!=original['physical']:
                raise ValueError('Captured original physical authority changed.')
        except (OSError,ValueError,TimeoutError) as error:
            errors.append({'path':original['path'],'error':str(error),'field':'postproof'})
    result={'schema':'b03-readonly-cloud-readiness-v1','status':'ready143_and_original_corpus_verified' if not errors else 'not_admitted',
        'scope':'Read-only physical/full-SHA metadata and corpus proof; no decoding/import/inference/model launch.',
        'freeze_reference':{'path':str(freeze_path),'bytes':FREEZE_PIN[0],'sha256':FREEZE_PIN[1]},
        'expected_identity_count':143,'verified_identity_count':len(rows),
        'original_corpus_expected_count':5,'verified_original_corpus_count':len(corpus),
        'source_members':len(actual),'rows':rows,'original_corpus':corpus,
        'errors':errors,'elapsed_seconds':time.monotonic()-STARTED}
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return 0 if not errors else 1


if __name__=='__main__':
    raise SystemExit(main())
