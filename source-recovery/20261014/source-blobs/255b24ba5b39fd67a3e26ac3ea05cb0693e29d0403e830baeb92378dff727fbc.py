"""Root-only, one-use spectral-pair metadata intake; no media or clock claim."""
import argparse, hashlib, io, json, os, signal, stat, sys, time, zipfile
from pathlib import Path

ROOT=Path('/workspaces/djai-engine')
BASE=ROOT/'development/spectral-original-pair-observation-candidate'
OUT=ROOT/'.runtime/spectral-original-pair-observations/observe-794472a0bd8e4234b992427c78f1140f'
FREEZES=[(BASE/'SOURCE-FREEZE.json',11462,'3bd67540910e36d77c09fdbbc3ca571a85824ac3f416b3de0247b5758d7a6639'),
 (ROOT/'development/original-source-fine-phase-measurement-candidate/SOURCE-PAIR-ORDER-SUCCESSOR-FREEZE.json',51036,'106a7846cb605f100208b3460bc5427c19826d4108cbc5f9f93ea913b0c086d6'),
 (ROOT/'development/spectral-excess-location-candidate/SOURCE-FREEZE.json',2109,'224f69c2dd0b6d8f364c03933bbfe9d20a9b1446c42411d007a77205c4746437'),
 (ROOT/'development/coherent-pulse-feasibility-candidate/SOURCE-FREEZE.json',1678,'434c7af1eb2859e289d9c9e72c2f53656775b527054b6a460f3c0bed3e70dc32'),
 (ROOT/'development/original-source-fine-phase-observation-design-candidate/SOURCE-MEMBERSHIP-SUCCESSOR-FREEZE.json',6373,'f3108f03a0bac9acb3dcd200dfc216069b64ef8211aa72e98b165b904e69c09e')]
RUNTIME=(ROOT/'.runtime/cloud-reports/artbeat-timing-diagnostic-extent-runtime-admission.json',7880943,'842ab4edac16ede5a5f901a25c4e8a5d0861e2153f9785deb9ab3df3ab2ef62d')
Q=(ROOT/'.runtime/spectral-pair-consumer6-controls-actual/QUALIFIED.json',7166,'fe231fdc08a1705e67e033103d2b65793853db17511db757df3497d4d44dac6d')
COMMAND=[str(ROOT/'.venv/bin/python'),'-B',str(BASE/'run_observation.py'),'--observe','--freeze-bytes','11462','--freeze-sha256',FREEZES[0][2],'--output',str(OUT),'--controls-qualification',str(Q[0]),'--controls-qualification-bytes',str(Q[1]),'--controls-qualification-sha256',Q[2]]
LIMITS={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}

def enc(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def parents(p):
    rows=[]
    for d in p.parents:
        s=d.lstat()
        if d.resolve()!=d or not stat.S_ISDIR(s.st_mode):raise ValueError('Indirect ancestor')
        rows.append((str(d),s.st_dev,s.st_ino,s.st_mode))
    return tuple(rows)
def stamp(p):
    s=p.lstat()
    if not p.is_absolute() or p.resolve()!=p or not stat.S_ISREG(s.st_mode) or s.st_nlink!=1:raise ValueError('Indirect leaf')
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,parents(p))
def read(p,limit=16*1024**2):
    original=stamp(p)
    if original[4]>limit:raise ValueError('Leaf exceeds its fixed read bound')
    with p.open('rb') as f:
        s=os.fstat(f.fileno())
        if (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)!=original[:6]:raise ValueError('Descriptor changed')
        b=f.read(limit+1)
    if len(b)!=original[4] or stamp(p)!=original:raise ValueError('Original leaf changed')
    return b,dict(path=str(p),bytes=len(b),sha256=sha(b),physical=original)
def expired(*_):raise TimeoutError('Metadata collection exceeded300seconds')

def main():
    p=argparse.ArgumentParser();p.add_argument('--guard-id',required=True);p.add_argument('--guard-bytes',type=int,required=True)
    p.add_argument('--guard-sha256',required=True);p.add_argument('--self-sha256',required=True);a=p.parse_args()
    if (sys.platform!='linux' or Path.cwd()!=ROOT or Path(__file__)!=ROOT/'.runtime/collect_spectral_original_pair_metadata.py'
            or len(a.guard_id)!=32 or any(c not in '0123456789abcdef' for c in a.guard_id)):raise ValueError('Invalid cloud/root/guard')
    signal.signal(signal.SIGALRM,expired);signal.alarm(300);started=time.monotonic()
    held={};payload={};rows={};total=0
    def hold(path,expected=None):
        nonlocal total
        path=Path(path);path=path if path.is_absolute() else ROOT/path
        if str(path) in held:b,r=held[str(path)]
        else:
            b,r=read(path);total+=len(b)
            if total>64*1024**2:raise ValueError('Aggregate metadata exceeds64MiB')
            held[str(path)]=(b,r)
        if expected and any(r[k]!=expected[k] for k in ('bytes','sha256')):raise ValueError('Pinned bytes differ')
        return b,r
    def parse(b):return json.loads(b,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
    own,_=hold(Path(__file__))
    if sha(own)!=a.self_sha256:raise ValueError('Collector source differs')
    for path,size,digest in FREEZES:
        raw,_=hold(path,dict(bytes=size,sha256=digest));f=parse(raw)
        for r in f.get('files',f.get('owned_files',[]))+f['external_files']:hold(r['path'],r)
    hold(RUNTIME[0],dict(bytes=RUNTIME[1],sha256=RUNTIME[2]))
    hold(Q[0],dict(bytes=Q[1],sha256=Q[2]))
    origin=parse(hold(ROOT/'development/original-source-fine-phase-measurement-candidate/SOURCE-ORIGIN.json')[0])
    def canonical_membership():
        for key,folder,count in [('production_source_members','src/djai',114),('permanent_test_members','tests',125)]:
            actual=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))
            if actual!=origin[key] or len(actual)!=count:raise ValueError('Canonical source/test membership differs')
            for name in actual:hold(name,origin['files'][name])
    canonical_membership()
    gdir=ROOT/'.runtime/verification'/('guarded-'+a.guard_id)
    for name in ('result.json','stdout.txt','stderr.txt'):
        raw,row=hold(gdir/name,dict(bytes=a.guard_bytes,sha256=a.guard_sha256) if name=='result.json' else None)
        payload['guard/'+name]=raw;rows['guard/'+name]=row
    guard=parse(payload['guard/result.json'])
    if guard.get('status') not in ('complete','failed') or guard.get('command')!=COMMAND or guard.get('limits')!=LIMITS or guard.get('output_directory')!=str(gdir):raise ValueError('Wrong original terminal guard')
    for stream in ('stdout','stderr'):
        digest=guard.get(stream+'_sha256')
        if digest is not None and digest!=sha(payload['guard/'+stream+'.txt']):raise ValueError('Recorded stream digest differs')
    expected_source={str(ROOT/name):origin['files'][name]['sha256'] for name in origin['production_source_members']}
    if 'source_hashes_at_launch' in guard and guard['source_hashes_at_launch']!=expected_source:raise ValueError('Recorded original114 launch differs')
    complete=guard['status']=='complete'
    if complete and guard.get('source_hashes_at_launch')!=expected_source:raise ValueError('Successful original114 launch proof absent')
    if complete and (guard.get('returncode')!=0 or guard.get('source_inventory_unchanged') is not True or any(guard.get(n+'_sha256') is None for n in ('stdout','stderr'))):raise ValueError('Incomplete successful guard authority')
    required={'result.json','summary.json','observations.json','0-spectral-observation.json','1-spectral-observation.json','0-consumption.json','1-consumption.json'}
    allowed=required|{f'{i}-run-{j}.json' for i,n in enumerate((72,73)) for j in range(n)}
    def membership():
        if not os.path.lexists(OUT):return [],None
        parents(OUT/'unused')  # Require a direct directory even for a failed empty tree.
        original=[];paths=[]
        for d,ds,fs in os.walk(OUT,followlinks=False):
            d=Path(d)
            if d!=OUT or ds:raise ValueError('Unexpected directory')
            original.append(parents(d/'unused'))
            for x in ds:parents(d/x/'unused')
            for n in fs:
                q=d/n;relative=q.relative_to(OUT).as_posix()
                if relative not in allowed:raise ValueError('Unexpected metadata leaf')
                stamp(q);paths.append(relative)
        return sorted(paths),original
    names,original_dirs=membership()
    for name in names:
        raw,row=hold(OUT/name);payload['case/'+name]=raw;rows['case/'+name]=row
    if len(payload)>400:raise ValueError('More than400metadata leaves')
    if complete:
        if not required<=set(names):raise ValueError('Successful spectral tree lacks required original journals')
        expected=set(required)
        for i,n in enumerate((72,73)):
            consumption=parse(payload[f'case/{i}-consumption.json'])
            observation=parse(payload[f'case/{i}-spectral-observation.json'])
            if (consumption['original_event_count']!=n or len(consumption['events'])!=n
                    or observation['reported_event_count']!=n or len(observation['events'])!=n
                    or len(consumption['runs'])>n):raise ValueError('Original event/run denominator differs')
            expected.update(f'{i}-run-{j}.json' for j in range(len(consumption['runs'])))
        if set(names)!=expected:raise ValueError('Successful tree differs from every original declared run')
        footer=parse(payload['guard/stdout.txt'].splitlines()[-1]);seen=set()
        def walk(v):
            if isinstance(v,list):
                for x in v:walk(x)
            elif isinstance(v,dict):
                if {'path','bytes','sha256'}<=v.keys() and str(v['path']).startswith(str(OUT)+'/'):
                    n='case/'+Path(v['path']).relative_to(OUT).as_posix();r=rows[n]
                    if any(v[k]!=r[k] for k in ('path','bytes','sha256')) or ('physical' in v and enc(v['physical'])!=enc(r['physical'])):raise ValueError('Original output reference differs')
                    if n not in seen:seen.add(n);walk(parse(payload[n]))
                for x in v.values():walk(x)
        if footer.get('status')!='all_observations_and_conditional_runs_complete_not_a_clock' or footer['result_reference']['path']!=str(OUT/'result.json'):raise ValueError('Wrong original footer')
        walk(footer)
        if seen!={'case/'+n for n in expected}:raise ValueError('Incomplete original reference graph')
    manifest={'schema':'spectral-original-pair-metadata-intake-v1','producer_status':guard['status'],'producer_fields_unmodified':True,'completion_claim':complete,'precision_validated':False,'clock_activation':False,'fresh_canonical_membership':{'production':114,'permanent_tests':125},'files':rows,'collected_leaf_count':len(payload),'fresh_source_freezes':[dict(path=str(x),bytes=n,sha256=h) for x,n,h in FREEZES],'retained_runtime_receipt_only':dict(path=str(RUNTIME[0]),bytes=RUNTIME[1],sha256=RUNTIME[2]),'no_runtime_model_leaf_rehash':True,'collection_inputs':[r for _,r in held.values()]}
    payload['MANIFEST.json']=enc(manifest)
    if sum(map(len,payload.values()))>64*1024**2:raise ValueError('Archive payload exceeds64MiB')
    target=ROOT/'.runtime/cloud-reports'/('spectral-original-pair-'+a.guard_id+'.zip');owner=None
    def prove():
        canonical_membership()
        if membership()!=(names,original_dirs):raise ValueError('Original tree membership changed')
        for path,(raw,row) in held.items():
            now,actual=read(Path(path))
            if now!=raw or enc(actual)!=enc(row):raise ValueError('Original collection input changed')
    try:
        ancestry=parents(target)
        with target.open('xb') as f:
            s=os.fstat(f.fileno());owner=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,ancestry)
            with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_DEFLATED) as z:
                for name,raw in payload.items():z.writestr(name,raw)
            f.flush();os.fsync(f.fileno())
        raw,ziprow=read(target,65*1024**2)
        if tuple(ziprow['physical'][:4])!=owner[:4] or ziprow['physical'][-1]!=ancestry:raise ValueError('ZIP owner changed')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if z.namelist()!=list(payload):raise ValueError('ZIP member order/names differ')
            for info in z.infolist():
                if info.flag_bits&1 or info.file_size!=len(payload[info.filename]) or z.read(info)!=payload[info.filename]:raise ValueError('ZIP CRC/size/payload differs')
        prove()
        final,finalrow=read(target,65*1024**2)
        if final!=raw or enc(finalrow)!=enc(ziprow):raise ValueError('Original ZIP changed')
        print(enc(dict(status='metadata_intake_complete',archive=ziprow,producer_status=guard['status'],metadata_leaves=len(rows),elapsed_seconds=time.monotonic()-started)).decode(),flush=True)
    except BaseException:
        if owner is not None:
            try:
                now=stamp(target)
                if now[:4]==owner[:4] and now[-1]==owner[-1]:target.unlink()
            except (OSError,ValueError):pass
        raise
    return 0

if __name__=='__main__':raise SystemExit(main())
