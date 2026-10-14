"""Root-only bounded metadata collection after one canonical queue test command closes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import zipfile

ROOT = Path('/workspaces/djai-engine')
SCOPE = 'canonical_pyin_twenty_eight'
MANIFEST = {'path': '.runtime/queue-current-pyin-canonical28-preparation/CONTROL-MANIFEST.json', 'bytes': 9346, 'sha256': 'fba06421e58dc10945b68a68fd1737933c41fb8861fb2c70e49ea5de706da27f'}
EPOCH = {'path': '.runtime/queue-current-pyin-canonical28-preparation/SOURCE-FREEZE.json', 'bytes': 64904, 'sha256': '94a6817b4ae608dcf87c068af72d6dc4389d657ea2c57a338462f76aa27b15a1'}
RECEIPT_PATH = '.runtime/queue-current-pyin-installation-preparation/attempt-6e93fa2cc5a44143bdb6ff86ac968da7/INSTALLED.json'
OUTPUT = '.runtime/queue-current-pyin-canonical28-preparation/actual-metadata.zip'


def ancestry(path):
    parents=[]
    for p in path.parents:
        a=p.lstat();assert stat.S_ISDIR(a.st_mode) and not p.is_symlink() and p.resolve(strict=True)==p
        parents.append((str(p),a.st_dev,a.st_ino,a.st_mode))
    return parents


def stamp(path):
    s=path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not path.is_symlink()
    assert path.resolve(strict=True)==path and 0<=s.st_size<=16*1024**2
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,ancestry(path))


def read(path):
    before=stamp(path)
    with path.open('rb') as f:
        s=os.fstat(f.fileno())
        assert (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==before[:7]
        raw=f.read(before[4]+1)
        s=os.fstat(f.fileno())
        assert (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==before[:7]
    assert len(raw)==before[4] and stamp(path)==before
    return raw,before


def identity(raw):
    return len(raw),hashlib.sha256(raw).hexdigest()


p=argparse.ArgumentParser()
p.add_argument('guard_id');p.add_argument('guard_bytes',type=int);p.add_argument('guard_sha256')
p.add_argument('--installation-bytes',type=int,required=True)
p.add_argument('--installation-sha256',required=True)
args=p.parse_args()
assert 0<args.installation_bytes<=16*1024**2 and re.fullmatch('[0-9a-f]{64}',args.installation_sha256)
RECEIPT={'path':RECEIPT_PATH,'bytes':args.installation_bytes,'sha256':args.installation_sha256}
assert sys.platform=='linux' and Path.cwd()==ROOT
assert re.fullmatch('[0-9a-f]{32}',args.guard_id)
assert 0<args.guard_bytes<=16*1024**2 and re.fullmatch('[0-9a-f]{64}',args.guard_sha256)
held={}
def pinned(row):
    path=ROOT/row['path'];assert path.is_relative_to(ROOT)
    value=read(path);assert identity(value[0])==(row['bytes'],row['sha256'])
    held[path]=value;return value[0]
epoch_raw=pinned(EPOCH);epoch=json.loads(epoch_raw)
manifest_raw=pinned(MANIFEST);manifest=json.loads(manifest_raw)
installation_raw=pinned(RECEIPT);installation=json.loads(installation_raw)
assert manifest['schema']=='queue-current-pyin-canonical28-command-v1' and epoch['schema']=='queue-current-pyin-canonical28-selection-freeze-v1'
assert epoch['source_association_reference']==manifest['source_association_reference']
assert manifest['expected_count']==28
assert installation['schema']=='queue-current-pyin-three-target-installation-receipt-v1'
assert installation['installed']==epoch['target_overrides']
assert installation['installation_manifest']==manifest['installation_manifest_reference']
current_raw=pinned(epoch['current_epoch']);current=json.loads(current_raw)
assert current['counts']=={'source':116,'permanent_tests':126,'scripts':53,'pyproject':1}
rows=epoch['owned']+epoch['external'];assert len(rows)==len({r['path']for r in rows})==epoch['row_count']==364
source_errors=[]
for row in rows:
    path=ROOT/row['path'];assert path.is_relative_to(ROOT)
    value=read(path);held[path]=value
    if identity(value[0])!=(row['bytes'],row['sha256']):source_errors.append(row['path'])
def members():
    return {key:sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))
            for folder,key in [('src/djai','production_members'),('tests','permanent_test_members'),('scripts','script_members')]}
original_members=members()
for key,names in original_members.items():
    if names!=current[key]:source_errors.append('membership:'+key)
g=ROOT/('.runtime/verification/guarded-'+args.guard_id)
paths={'result.json':g/'result.json','stdout.txt':g/'stdout.txt','stderr.txt':g/'stderr.txt',
       'tests.xml':Path(manifest['junit']),'CLOUD-INSTALLED.json':ROOT/RECEIPT['path']}
payloads={}
for name,path in paths.items():
    value=read(path)
    if path in held:assert held[path]==value
    held[path]=value;payloads[name]=value[0]
assert identity(payloads['result.json'])==(args.guard_bytes,args.guard_sha256)
guard=json.loads(payloads['result.json'])
assert guard['command']==manifest['parent_argv'][6:] and guard['limits']==manifest['limits']
assert guard['output_directory']==str(g) and guard['status'] in ('complete','failed')
assert type(guard['returncode']) is int or (guard['status']=='failed' and guard['returncode'] is None)
expected_launch={str(ROOT/r['path']):r['sha256'] for r in rows if r['path'] in current['production_members']}
observed_launch=guard.get('source_hashes_at_launch')
if observed_launch is not None:assert observed_launch==expected_launch
stream_associations={}
for name,key in [('stdout.txt','stdout_sha256'),('stderr.txt','stderr_sha256')]:
    actual=identity(payloads[name])[1];recorded=guard.get(key)
    if recorded is not None:assert recorded==actual
    stream_associations[name]={'producer_field_present':key in guard,'producer_matches_collected':recorded==actual if recorded is not None else None}
if guard['status']=='complete':
    assert guard['returncode']==0 and guard['source_inventory_unchanged'] is True
    assert all(v['producer_field_present'] for v in stream_associations.values())
post={'scope':'separate root collection source postflight and original canonical command metadata; not independent qualification',
      'checked':364,'errors':source_errors,'epoch_reference':EPOCH,'manifest_reference':MANIFEST,
      'guard':args.guard_id,'installation_receipt_reference':RECEIPT,
      'original_guard_fields_preserved':True,'source_launch_present':observed_launch is not None,
      'producer_source_inventory_unchanged_present':'source_inventory_unchanged' in guard,
      'producer_stream_associations':stream_associations,'actual_test_counts':None, 'source_association_reference':manifest['source_association_reference'], 'current_epoch_reference':epoch['current_epoch'],
      'count_scope':'Original XML retained unmodified; independent qualification determines all actual outcomes and exact cases.',
      'files':{n:{'remote_path':str(paths[n]),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in payloads.items()}}
payloads['ROOT-CLOUD-POSTFLIGHT.json']=(json.dumps(post,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
assert sum(map(len,payloads.values()))<=64*1024**2
archive=ROOT/OUTPUT
assert not os.path.lexists(archive)
archive_parents=ancestry(archive)
owner=None
try:
    with archive.open('xb') as out:
        s=os.fstat(out.fileno());owner=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink)
        assert stamp(archive)[:4]==owner and ancestry(archive)==archive_parents
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for name,raw in payloads.items():z.writestr(name,raw)
        out.flush();os.fsync(out.fileno())
        archive_raw,archive_stamp=read(archive)
        s=os.fstat(out.fileno());assert archive_stamp[:7]==(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        with zipfile.ZipFile(archive) as z:
            assert z.namelist()==list(payloads) and z.testzip() is None
            for name,raw in payloads.items():
                info=z.getinfo(name);assert not info.flag_bits&1 and info.file_size==len(raw) and z.read(name)==raw
        for path,value in held.items():assert read(path)==value
        assert members()==original_members
        assert read(archive)==(archive_raw,archive_stamp)
    assert read(archive)==(archive_raw,archive_stamp)
    print(json.dumps({'archive':str(archive),'bytes':len(archive_raw),'sha256':hashlib.sha256(archive_raw).hexdigest(),
                      'source_errors':source_errors,'actual_counts':None,'qualified':False}),flush=True)
    for path,value in held.items():assert read(path)==value
    assert members()==original_members and ancestry(archive)==archive_parents
    assert read(archive)==(archive_raw,archive_stamp)
except BaseException:
    if owner is not None:
        try:
            if stamp(archive)[:4]==owner and ancestry(archive)==archive_parents:archive.unlink()
        except (OSError,AssertionError):pass
    raise
