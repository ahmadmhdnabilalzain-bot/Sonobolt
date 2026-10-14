"""Inventory only two closed failed workers; retain metadata locally, no media copy."""
import base64,gzip,hashlib,json,shlex,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent.parent
remote_script=r'''
import base64,hashlib,json,os,stat
from pathlib import Path
root=Path('/workspaces/djai-engine')
folders=[root/'.runtime/temp/pytest-of-vscode/pytest-284/test_genuine_all_set_lifecycle1/worker/adjacent-set-262d72028a6b4b3496bcb7f707fb526b',
 root/'.runtime/temp/pytest-of-vscode/pytest-285/test_genuine_all_set_lifecycle0/worker/adjacent-set-bba3f421fca9477481b2f07bec9cbc9c']
guards=['fb05b4c6746e402a8719aaafa94bc031','81f349ee510e4b9baf0bdb5a30f00ef0']
for identity in guards:
    value=json.loads((root/'.runtime/verification'/('guarded-'+identity)/'result.json').read_bytes())
    if value['status']!='failed' or '600-second deadline' not in value['error']:raise ValueError('original failed guards required')
for p in Path('/proc').glob('[0-9]*'):
    try:args=(p/'cmdline').read_bytes().split(b'\0')
    except (OSError,PermissionError):continue
    if b'pytest' in args or any(a.endswith(b'/worker.py') or a.endswith(b'/run_guarded_check.py') for a in args):
        raise ValueError('a numerical/worker command is active; no cleanup inventory')
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def identity(p):
    s=p.lstat();return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
protected=set()
pins=list((root/'development').rglob('SOURCE*.json'))+list((root/'.runtime/cloud-reports').glob('*runtime*admission*.json'))
pins+=[root/'.runtime/EARNED-ADMISSION-INTEGRATED-PINS.json']
def paths(v):
    if isinstance(v,dict):
        if isinstance(v.get('path'),str):yield v['path']
        for x in v.values():yield from paths(x)
    elif isinstance(v,list):
        for x in v:yield from paths(x)
for p in pins:
    if p.is_file():
        for name in paths(json.loads(p.read_bytes())):
            candidate=Path(name) if name.startswith('/') else root/name
            protected.add(str(candidate.resolve()))
media=[];metadata=[];total=0
for folder in folders:
    if folder.resolve()!=folder or not folder.is_relative_to(root/'.runtime/temp/pytest-of-vscode'):raise ValueError('root containment')
    for p in sorted(folder.rglob('*')):
        if not p.is_file():continue
        if p.is_symlink() or p.resolve()!=p or any(q.is_symlink() for q in p.parents):raise ValueError('indirect leaf')
        ident=identity(p)
        if not stat.S_ISREG(ident[2]) or ident[3]!=1:raise ValueError('nonexclusive scratch leaf')
        row={'path':str(p),'bytes':ident[4],'physical':ident,'sha256':digest(p)}
        if identity(p)!=ident:raise ValueError('leaf changed during inventory')
        if p.suffix=='.wav':
            if str(p) in protected:raise ValueError('scratch media is directly frozen/admitted')
            media.append(row)
        elif p.suffix in ('.json','.txt'):
            if ident[4]>8*1024**2:raise ValueError('metadata member bound')
            b=p.read_bytes();total+=len(b)
            if total>64*1024**2 or hashlib.sha256(b).hexdigest()!=row['sha256']:raise ValueError('metadata bound or mutation')
            metadata.append({**row,'body_base64':base64.b64encode(b).decode()})
        else:raise ValueError('unclassified scratch file '+str(p))
for row in media:
    if identity(Path(row['path']))!=row['physical']:raise ValueError('media changed after inventory')
print(json.dumps({'schema':'failed-set-scratch-allowlist-v1','status':'inventory_only_no_deletion',
 'roots':[str(p) for p in folders],'failed_guards':guards,'media_to_delete':media,'retained_metadata':metadata,
 'direct_source_runtime_pins_checked':len(pins),'no_source_model_environment_customer_audio_selected':True,
 'limits':'These failed synthetic worker WAVs are unqualified temporary derivatives. After deletion their old physical leaves cannot be replayed; original metadata and identities are retained.'},sort_keys=True))
'''
command='/workspaces/djai-engine/.venv/bin/python -I -B -c '+shlex.quote(remote_script)
r=subprocess.run(['gh','codespace','ssh','-c','djai-development-6v9g59vpxqjj25jg9','--',command],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[:2000])
v=json.loads(r.stdout)
folder=root/'.runtime/failed-set-scratch-cleanup';folder.mkdir(exist_ok=False)
with (folder/'ORIGINAL-METADATA.json.gz').open('xb') as f:f.write(gzip.compress(r.stdout,compresslevel=6,mtime=0))
manifest={k:x for k,x in v.items() if k!='retained_metadata'}
manifest['retained_metadata']=[{k:x for k,x in row.items() if k!='body_base64'} for row in v['retained_metadata']]
archive=folder/'ORIGINAL-METADATA.json.gz';b=archive.read_bytes()
manifest['metadata_archive']={'path':str(archive),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
with (folder/'ALLOWLIST.json').open('xb') as f:f.write(json.dumps(manifest,sort_keys=True,indent=2).encode())
print(json.dumps({'media_files':len(v['media_to_delete']),'logical_bytes':sum(x['bytes'] for x in v['media_to_delete']),
 'retained_metadata_files':len(v['retained_metadata']),'protected_pin_documents':v['direct_source_runtime_pins_checked'],
 'archive':manifest['metadata_archive'],'status':'inventory_only_no_deletion'}))
