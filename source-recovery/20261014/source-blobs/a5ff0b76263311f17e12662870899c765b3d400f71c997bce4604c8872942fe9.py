"""Transfer literal source/metadata by an explicit freeze; never import targets."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

p = argparse.ArgumentParser()
p.add_argument('mode', choices=('pack', 'unpack'))
p.add_argument('root', type=Path)
p.add_argument('freeze')
p.add_argument('size', type=int)
p.add_argument('digest')
p.add_argument('archive', type=Path)
args = p.parse_args()
if not 0 < args.size <= 16*1024**2:
    raise ValueError('Bounded source freeze required')
root = args.root.resolve(strict=True)
def spelling(name):
    q = PurePosixPath(name)
    if q.is_absolute() or '..' in q.parts or str(q) != name or '\\' in name:
        raise ValueError('Unsafe metadata spelling')
    if q.suffix not in ('.json', '.py', '.txt', '.md', '.toml', '.xml', '.yml') and name not in ('development/adjacent-set-ci-admission-candidate/Dockerfile', 'development/adjacent-tempo-set-performance-candidate/actual-failed212/state.tmp', '.runtime/natural-analysis-queue-preparation/current-red/pytest.ini'):
        raise ValueError('Only literal source and metadata permitted')
    return root / name
def read(path):
    path.relative_to(root)
    for parent in path.parents:
        if parent.is_symlink() or not parent.is_dir():
            raise ValueError('Original directory ancestry required')
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 16*1024**2:
        raise ValueError('Bounded single-link metadata file required')
    raw = path.read_bytes()
    after = path.lstat()
    fields = lambda s: (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if fields(st) != fields(after) or len(raw) != st.st_size:
        raise ValueError('Metadata changed during read')
    return raw
def identity(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()
def rows(raw):
    if identity(raw) != (args.size, args.digest):
        raise ValueError('Exact freeze required')
    value = json.loads(raw)
    members = value.get('owned',value.get('owned_files',value.get('files',[]))) + value.get('external',value.get('external_files',[]))
    members += [{'path':args.freeze,'bytes':args.size,'sha256':args.digest}]
    if args.freeze == '.runtime/natural-analysis-queue-preparation/failure-journal-successor/SOURCE-FREEZE.json':
        if (args.size,args.digest) != (46316, 'cfc12466033eb3acf628db7267f617f1d93ba5142cbfb8243e6525f3d511d149'):
            raise ValueError('Exact immutable primary-failure272 source freeze required')
        members += [
            {'bytes': 15752, 'path': '.runtime/natural-analysis-queue-preparation/failure-journal-green-operator-preparation/CONTROL-MANIFEST.json', 'sha256': 'ec1d028c7401dad0fb419bd57bbdb2fb7994daf988285754174bc2930b7a4c95'},
            {'bytes': 9556, 'path': '.runtime/natural-analysis-queue-preparation/failure-journal-green-operator-preparation/dispatch_queue_primary_green10_once.py', 'sha256': '52df99fef409703e032644c265910af51eaaf8e5e5b4d15cef6c4f2dfb2a8abc'},
            {'bytes': 3770, 'path': '.runtime/natural-analysis-queue-independent/PRIMARY-FAILURE-SUCCESSOR-REVIEW.json', 'sha256': '2365dbbcfaca75630d09602327ce320691c88404cfd763529b09400e3a27922a'},
            {'bytes': 12867, 'path': '.runtime/natural-analysis-queue-preparation/current-red/RED-QUALIFIED.json', 'sha256': 'ba694dd81c940dda567aaed1f70c131fbac27c6c60b43b7937111747a6024bd1'},
            {'bytes': 12416, 'path': '.runtime/natural-analysis-queue-preparation/semantic-successor/FAILED-QUALIFIED.json', 'sha256': '5952455a3b96b2898930108c56d3225585ab4ea3b7ef6e0c31b0b81747e66820'},
            {'path': '.runtime/natural-analysis-queue-preparation/current-red/pytest.ini', 'bytes': 37, 'sha256': 'e3e9e02cbcf0b8d5307f64c607547b503facf6d2a773f8bc3c6063c474fef76f'},
        ]
    if len(members) != len({r['path'] for r in members}) or not 1 <= len(members) <= 2000:
        raise ValueError('Unique finite freeze rows required')
    for row in members:
        spelling(row['path'])
        if set(row) != {'path','bytes','sha256'} or type(row['bytes']) is not int or not 0 <= row['bytes'] <= 16*1024**2:
            raise ValueError('Exact bounded row required')
    if sum(r['bytes'] for r in members) > 64*1024**2:
        raise ValueError('Aggregate expanded source packet exceeds 64MiB')
    return members
if args.mode == 'pack':
    freeze_raw = read(spelling(args.freeze))
    members = rows(freeze_raw)
    with zipfile.ZipFile(args.archive,'x',compression=zipfile.ZIP_DEFLATED) as bundle:
        for row in members:
            raw = read(spelling(row['path']))
            if identity(raw) != (row['bytes'],row['sha256']):
                raise ValueError('Frozen source differs')
            if row['path'].endswith('.py'):
                ast.parse(raw,filename=row['path'])
            bundle.writestr(row['path'],raw)
    raw = args.archive.read_bytes()
    print(json.dumps({'mode':'pack','members':len(members),'archive_bytes':len(raw),
        'archive_sha256':hashlib.sha256(raw).hexdigest(),'target_imports':False}))
else:
    if args.archive.stat().st_size > 32*1024**2:
        raise ValueError('Bounded archive required')
    with zipfile.ZipFile(args.archive) as bundle:
        freeze_info = bundle.getinfo(args.freeze)
        if freeze_info.file_size != args.size:
            raise ValueError('Bounded exact freeze archive row required')
        with bundle.open(freeze_info) as stream:
            freeze_raw = stream.read(args.size+1)
        if len(freeze_raw) != args.size:
            raise ValueError('Exact bounded freeze body required')
        members = rows(freeze_raw)
        if set(bundle.namelist()) != {r['path'] for r in members} or len(bundle.infolist()) != len(members):
            raise ValueError('Exact archive membership required')
        pending=[];same=0
        for row in members:
            info=bundle.getinfo(row['path'])
            if info.file_size != row['bytes']:
                raise ValueError('Bounded archive row differs')
            raw=bundle.read(info)
            if identity(raw) != (row['bytes'],row['sha256']):
                raise ValueError('Exact archive body required')
            path=spelling(row['path'])
            if path.exists() or path.is_symlink():
                if identity(read(path)) != identity(raw):
                    raise ValueError('Existing leaf differs; no overwrite')
                same+=1
            else:
                pending.append((path,raw))
        for path,raw in pending:
            path.parent.mkdir(parents=True,exist_ok=True)
            if any(parent.is_symlink() for parent in path.parents):
                raise ValueError('Original directory ancestry required')
            with path.open('xb') as stream:
                stream.write(raw);stream.flush();os.fsync(stream.fileno())
        for row in members:
            if identity(read(spelling(row['path']))) != (row['bytes'],row['sha256']):
                raise ValueError('Transferred source differs')
        print(json.dumps({'mode':'unpack','members':len(members),'created':len(pending),
            'existing_same':same,'overwrites':0,'target_imports':False}))
