"""Stdlib genuine-cue input builder; no audio/model imports or manual timestamps."""
import hashlib
import json
import math
from pathlib import Path
import stat
import subprocess
import time

BASE=Path('/tmp/djai-three-song-demo-20261013')
TRACK_IDS=('rebound','already-there','the-vagabond')
KERNELS=('djai/prepared_set/intro_contract.py','djai/prepared_set/component_deck.py',
         'djai/prepared_set/render_set.py','djai/prepared_set/tempo_clock.py',
         'djai/prepared_set/decision_authority.py','djai/prepared_set/set_clock.py',
         'djai/scheduled_render.py','djai/render.py')


def remaining(deadline):
    result=deadline-time.monotonic()
    if not math.isfinite(result) or result<=0:raise TimeoutError('Original570second stage grant expired.')
    return result


def owner(path):
    item=path.lstat()
    if (not stat.S_ISREG(item.st_mode) or item.st_nlink!=1 or path.is_symlink()
            or not path.is_absolute() or path.resolve()!=path):
        raise ValueError('Original input must be a direct regular single-link file.')
    parents=[]
    for parent in path.parents:
        meta=parent.lstat()
        if not stat.S_ISDIR(meta.st_mode) or parent.is_symlink() or parent.resolve()!=parent:
            raise ValueError('Original input ancestor is indirect.')
        parents.append((str(parent),meta.st_dev,meta.st_ino))
    return ((item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns),tuple(parents))


def bind(path,proofs,deadline,*,expected=None,decode=False):
    path=Path(path);before=owner(path);remaining(deadline)
    limit=16*1024**2 if decode else 2*1024**3
    if not 0<before[0][4]<=limit:raise ValueError('Input size outside existing file/JSON bounds.')
    digest=hashlib.sha256();parts=[]
    with path.open('rb') as handle:
        for block in iter(lambda:handle.read(1024*1024),b''):
            remaining(deadline);digest.update(block)
            if decode:parts.append(block)
    if owner(path)!=before:raise ValueError('Original input owner changed while hashing.')
    reference={'path':str(path),'bytes':before[0][4],'sha256':digest.hexdigest()}
    if expected is not None and any(reference[k]!=expected[k] for k in ('path','bytes','sha256')):
        raise ValueError('Original encoded/canonical or kernel reference changed.')
    previous=proofs.get(str(path))
    if previous is not None and previous!=(reference,before):raise ValueError('Repeated original input proof contradicts.')
    proofs[str(path)]=(reference,before)
    value=json.loads(b''.join(parts)) if decode else None
    if decode:json.dumps(value,allow_nan=False)
    return reference,value


def verify(proofs,deadline):
    for path,(reference,original) in proofs.items():
        remaining(deadline)
        if owner(Path(path))!=original:raise ValueError('Original builder dependency replaced.')
        digest=hashlib.sha256()
        with open(path,'rb') as handle:
            for block in iter(lambda:handle.read(1024*1024),b''):
                remaining(deadline);digest.update(block)
        if digest.hexdigest()!=reference['sha256'] or owner(Path(path))!=original:
            raise ValueError('Original builder dependency changed.')
    remaining(deadline)


def build(engine_source,driver_directory,deadline,proofs):
    tracks=[]
    for track_id in TRACK_IDS:
        cue_reference,cue=bind(BASE/'cues'/(track_id+'.json'),proofs,deadline,decode=True)
        if (cue.get('schema')!='demo-second-chorus-handoff-estimate-v1'
                or cue.get('chorus_instruction_verified') is not False
                or cue.get('cue_status') not in ('estimated_model_ordinal','ambiguous_model_ordinal','estimated_crossmodal_chorus')):
            raise ValueError('Actual resolver did not provide an explicitly estimated supported cue.')
        canonical=cue['canonical_source_reference']
        bind(canonical['path'],proofs,deadline,expected=canonical)
        bind(cue['original_source_reference']['path'],proofs,deadline,expected=cue['original_source_reference'])
        tracks.append({'track_id':track_id,'cue_reference':cue_reference,
                       'canonical_source_reference':canonical})
    _,proposal=bind(driver_directory/'SOURCE-PROPOSAL.json',proofs,deadline,decode=True)
    def basename(spelling):return spelling.replace('\\','/').rsplit('/',1)[-1]
    kernel_references=[]
    for name in KERNELS:
        rows=[r for r in proposal['kernel_source_references'] if basename(r['path'])==Path(name).name]
        if len(rows)!=1:raise ValueError('Reused kernel lacks exactly one reviewed142 declaration.')
        reference,_=bind(engine_source/name,proofs,deadline)
        if any(reference[k]!=rows[0][k] for k in ('bytes','sha256')):
            raise ValueError('Reused physical kernel differs from reviewed142 source.')
        kernel_references.append(reference)
    for name in ('demo_plan.py','demo_assets.py','demo_render.py','demo_pcm.py'):
        rows=[r for r in proposal['files'] if basename(r['path'])==name]
        if len(rows)!=1:raise ValueError('Driver lacks exactly one sealed source declaration.')
        reference,_=bind(driver_directory/name,proofs,deadline)
        if any(reference[k]!=rows[0][k] for k in ('bytes','sha256')):
            raise ValueError('Driver code differs from reviewed epoch.')
    binary,_=bind(Path('/usr/bin/rubberband'),proofs,deadline)
    observations={}
    for flag,key,code_key,expected_code in (('--version','version_output_sha256','version_returncode',0),
                                          ('--help','help_output_sha256','help_returncode',2)):
        completed=subprocess.run([binary['path'],flag],capture_output=True,check=False,timeout=remaining(deadline))
        payload=completed.stdout+completed.stderr
        if completed.returncode!=expected_code or len(payload)>1024*1024:
            raise ValueError('Actual native capability observation failed.')
        if flag=='--version' and payload.strip()!=b'3.1.2':raise ValueError('ActualRubberBand is not exactly3.1.2.')
        observations[key]=hashlib.sha256(payload).hexdigest()
        observations[code_key]=completed.returncode
    verify(proofs,deadline)
    return {'schema':'experimental-three-song-demo-input-v1','tracks':tracks,'kernel_references':kernel_references,
            'backend_reference':dict(binary,version='3.1.2',capability='rubberband_offline_timemap',**observations),
            'experimental':True,'production_activation':False,'chorus_instruction_verified':False}
