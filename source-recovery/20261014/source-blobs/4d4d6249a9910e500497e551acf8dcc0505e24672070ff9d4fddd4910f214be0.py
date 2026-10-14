"""Finite source/leaf authority for the private controller and worker transport."""
import hashlib
import json
import os
from pathlib import Path
import stat

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
MAX_JSON = 16*1024**2


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def physical(path):
    path=Path(path)
    s=path.lstat()
    if (not path.is_absolute() or path.resolve()!=path or path.is_symlink()
            or not stat.S_ISREG(s.st_mode) or s.st_nlink!=1):
        raise ValueError('Transport authority must be an original single-link regular leaf.')
    parents=[]
    for p in path.parents:
        a=p.lstat()
        if not stat.S_ISDIR(a.st_mode) or p.resolve()!=p or p.is_symlink():
            raise ValueError('Transport ancestor is indirect.')
        parents.append((str(p),a.st_dev,a.st_ino,a.st_mode))
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))


def reference(path):
    path=Path(path);before=physical(path);h=hashlib.sha256()
    with path.open('rb') as f:
        fd=os.fstat(f.fileno())
        if (fd.st_dev,fd.st_ino,fd.st_mode,fd.st_nlink,fd.st_size,fd.st_mtime_ns)!=before[:6]:
            raise ValueError('Transport descriptor differs from original pathname.')
        for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
    if physical(path)!=before:raise ValueError('Original transport leaf changed while hashing.')
    return {'path':str(path),'bytes':before[4],'sha256':h.hexdigest(),'physical':before}


def prove(row):
    actual=reference(Path(row['path']))
    if any(actual[k]!=row[k] for k in ('path','bytes','sha256')):
        raise ValueError('Original transport bytes changed.')
    if 'physical' in row and encoded(actual['physical'])!=encoded(row['physical']):
        raise ValueError('Original transport physical authority changed.')
    return actual


def verify(rows):
    for row in rows:prove(row)


def read(row):
    original=prove(row)
    if original['bytes']>MAX_JSON:raise ValueError('Transport JSON exceeds16MiB.')
    with Path(row['path']).open('rb') as f:data=f.read(min(original['bytes']+1,MAX_JSON+1))
    if len(data)!=original['bytes'] or hashlib.sha256(data).hexdigest()!=original['sha256']:
        raise ValueError('Transport JSON changed while reading.')
    value=json.loads(data,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
    encoded(value);prove(original)
    return value,original


def publish(path,value):
    path=Path(path);data=encoded(value)
    if len(data)>MAX_JSON:raise ValueError('Transport JSON exceeds16MiB.')
    parents=tuple((str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents)
    owner=None
    try:
        with path.open('xb') as f:
            s=os.fstat(f.fileno());owner={'path':str(path),'identity':(s.st_dev,s.st_ino,s.st_mode,s.st_nlink),'parents':parents}
            f.write(data);f.flush();os.fsync(f.fileno())
        row=reference(path)
        if row['physical'][:4]!=owner['identity'] or row['physical'][-1]!=parents or row['sha256']!=hashlib.sha256(data).hexdigest():
            raise ValueError('Owned transport publication changed.')
        return row
    except BaseException:
        if owner is not None:remove_owned(owner)
        raise


def remove_owned(owner):
    """Retract only the original leaf under its original ancestor chain."""
    try:
        now=physical(Path(owner['path']))
        identity=tuple(owner.get('identity',owner.get('physical',())[:4]))
        parents=owner.get('parents',owner.get('physical',())[-1] if owner.get('physical') else ())
        if now[:4]==identity and encoded(now[-1])==encoded(parents):
            Path(owner['path']).unlink();return True
    except (OSError,ValueError):pass
    return False


def remove_connection_owners(value):
    """Preserve the connection's original proof layout; never recapture owners."""
    wave=value.get('output');manifest=value.get('manifest')
    if wave:
        try:
            path=Path(wave['path']);s=path.lstat();parents=tuple((str(p),p.lstat().st_dev,p.lstat().st_ino) for p in path.parents)
            before=wave['physical']
            if ((s.st_dev,s.st_ino)==tuple(before[:2]) and s.st_nlink==before[5]
                    and encoded(parents)==encoded(before[6]) and path.resolve()==path and not path.is_symlink()
                    and all(p.resolve()==p and not p.is_symlink() for p in path.parents)):
                path.unlink()
        except (OSError,ValueError):pass
    if manifest:
        remove_owned({**manifest,'identity':tuple(manifest['identity'])+(manifest['nlink'],)})


def verify_origin():
    """Admit one exact current epoch; old qualifications remain historical."""
    origin,original=read(reference(HERE/'CURRENT-SOURCE-ORIGIN.json'))
    source=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    if (origin.get('schema')!='adjacent-current-source-origin-v1'
            or origin.get('status')!='admitted_current_source_only'
            or origin.get('production_activation') is not False
            or source!=origin.get('production_source_members') or len(source)!=128
            or tests!=origin.get('permanent_test_members') or len(tests)!=127):
        raise ValueError('Current full source/test membership differs.')
    def relative_row(row):
        if (type(row) is not dict or set(row)!={'path','bytes','sha256'}
                or type(row['path']) is not str or type(row['bytes']) is not int
                or row['bytes']<0 or type(row['sha256']) is not str
                or len(row['sha256'])!=64 or any(c not in '0123456789abcdef' for c in row['sha256'])):
            raise ValueError('Malformed current source identity.')
        spelling=row['path'];path=Path(spelling)
        if (not spelling or path.is_absolute() or path.drive or '..' in path.parts
                or path.as_posix()!=spelling or '.' in path.parts):
            raise ValueError('Current source origin escaped repository.')
        return {**row,'path':str(ROOT/path)}
    historical=relative_row(origin['historical_origin_reference'])
    if historical['path']!=str(HERE/'SOURCE-ORIGIN.json'):
        raise ValueError('Historical origin must remain the separate literal predecessor.')
    rows=[original,prove(historical)]
    files=origin.get('files')
    if type(files) is not list:raise ValueError('Current origin requires an explicit file list.')
    seen=set()
    for row in files:
        current=relative_row(row)
        if row['path'] in seen:raise ValueError('Current origin repeats a source leaf.')
        seen.add(row['path']);rows.append(prove(current))
    required=set(source+tests)
    required.update(p.relative_to(ROOT).as_posix() for p in
        (Path(__file__),HERE/'connection.py',HERE/'CURRENT-LIBRARY-PINS.json',HERE/'PREREQUISITE.json'))
    if not required<=seen:raise ValueError('Current origin omits source, test or bridge authority.')
    # Every current original is retained, then re-proved without a new epoch.
    verify(rows)
    if (source!=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
            or tests!=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))):
        raise ValueError('Current membership changed during admission.')
    return rows


def verify_prerequisite():
    """Admit only the exact two independently qualified selections; no dot credit."""
    gate,original=read(reference(HERE/'PREREQUISITE.json'))
    if (gate.get('schema')!='adjacent-set-bridge-prerequisite-v3'
            or gate.get('status')!='qualified_actual_seventeen'
            or type(gate.get('required_cases')) is not int or gate['required_cases']!=17
            or type(gate.get('required_original_cases')) is not int or gate['required_original_cases']!=14
            or type(gate.get('required_authority_cases')) is not int or gate['required_authority_cases']!=3
            or gate.get('qualification_mode')!='composite_distinct_selections'
            or gate.get('actual_qualification') is None):
        raise RuntimeError('Actual all-set composite sixteen-plus-one qualification is required before bridge dispatch.')
    required=gate['required_case_groups']
    expected=[case for group in required for case in group['case_ids']]
    if ([g['group_id'] for g in required]!=['sixteen_controls','twenty_track_pcm']
            or [len(g['case_ids']) for g in required]!=[16,1]
            or len(expected)!=len(set(expected)) or len(expected)!=17):
        raise ValueError('Composite prerequisite must cover seventeen distinct original and authority cases.')
    freeze=gate['required_source_freeze'];freeze_ref=prove({**freeze,'path':str(ROOT/freeze['path'])})
    qualification,proof=read(gate['actual_qualification'])
    if (qualification.get('schema')!='adjacent-set-bridge-qualified-prerequisite-v3'
            or qualification.get('status')!='qualified'
            or qualification.get('qualification_mode')!='composite_distinct_selections'
            or type(qualification.get('passed')) is not int or qualification['passed']!=17
            or any(type(qualification.get(k)) is not int or qualification[k]!=0 for k in ('failures','errors','skips'))
            or qualification.get('source_freeze')!=freeze
            or qualification.get('source_preflight_mismatches')!=0
            or qualification.get('source_postflight_mismatches')!=0):
        raise ValueError('Bridge prerequisite differs from the original all-set source gate.')
    groups=qualification['case_groups']
    if len(groups)!=2:raise ValueError('Two independent guarded selections are required.')
    rows=[original,freeze_ref,proof];guard_ids=[]
    for required_group,actual in zip(required,groups):
        if (actual['group_id']!=required_group['group_id']
                or actual['case_ids']!=required_group['case_ids']
                or type(actual.get('passed')) is not int or actual['passed']!=len(required_group['case_ids'])
                or any(type(actual.get(k)) is not int or actual[k]!=0 for k in ('failures','errors','skips'))
                or actual['limits']!=gate['required_guard_limits']):
            raise ValueError('Composite selection identities, outcomes or original caps differ.')
        guard,guard_proof=read(actual['records']['guard']);rows.append(guard_proof)
        if (guard.get('status')!='complete' or guard.get('returncode')!=0
                or guard.get('limits')!=gate['required_guard_limits']):
            raise ValueError('A required original-budget guard did not complete successfully.')
        guard_ids.append(guard['output_directory'])
        for role in ('stdout','stderr','xml'):rows.append(prove(actual['records'][role]))
    if len(set(guard_ids))!=2:raise ValueError('Independent selections cannot reuse one guarded attempt.')
    for row in qualification['retained_records']:rows.append(prove(row))
    verify(rows)
    return rows
