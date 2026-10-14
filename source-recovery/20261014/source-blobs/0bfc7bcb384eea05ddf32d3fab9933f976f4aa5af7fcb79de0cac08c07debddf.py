"""Root-only one-use private prepared-entry9 metadata collector; no media or target imports."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import signal
import stat
import sys
import time
import zipfile

ROOT=Path('/workspaces/djai-engine')
FAMILY=ROOT/'development/two-track-prepared-entry-adapter-candidate'
FREEZE=(FAMILY/'SOURCE-PROPORTIONAL-PRESENCE-SUCCESSOR-FREEZE.json',126772,
        'b1c862f504b2050ea4acedcf6dded59141c8de4698565656208aea41d3108065')
ADMISSION=(FAMILY/'CONTROL-MANIFEST.json',5822,
           '9ac6e0e874aca7f0486687bb13b4b24a92bc43a7d6453026530c251804900db7')
BASE=ROOT/'.runtime/verification-workspaces/prepared-entry-74aa90ef949d4424a8dacc4f86c4c6b5'
JUNIT=ROOT/'.runtime/cloud-reports/prepared-entry-74aa90ef949d4424a8dacc4f86c4c6b5.xml'
OUTPUT=ROOT/'.runtime/cloud-reports/prepared-entry-74aa90ef949d4424a8dacc4f86c4c6b5-metadata.zip'
LIMITS={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
LEAF=16*1024**2
TOTAL=64*1024**2
HEX=re.compile(r'[0-9a-f]{64}\Z')
BLOCKED={'models','checkpoints','frozen-source','private-source','source-archive','annotations'}
PYTEST_ALIASES={
    'test_P4_unknown_wet_tail_refuscurrent':'test_P4_unknown_wet_tail_refus0',
    'prepared-entry-positive-4current':'prepared-entry-positive-40',
    'prepared-entry-sourcescurrent':'prepared-entry-sources0',
    'prepared-entry-positive-8current':'prepared-entry-positive-80'}

def encode(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def digest(raw): return hashlib.sha256(raw).hexdigest()


def parse(raw):
    return json.loads(raw,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))


def parents(path):
    rows=[]
    for parent in path.parents:
        s=parent.lstat()
        if parent.resolve()!=parent or not stat.S_ISDIR(s.st_mode) or stat.S_ISLNK(s.st_mode):
            raise ValueError('Indirect metadata ancestry')
        rows.append((str(parent),s.st_dev,s.st_ino,s.st_mode))
    return tuple(rows)


def stamp(path):
    s=path.lstat()
    if (not path.is_absolute() or path.resolve()!=path or not stat.S_ISREG(s.st_mode)
            or s.st_nlink!=1):
        raise ValueError('Metadata requires a direct single-link regular file')
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,parents(path))


def read(path,limit=LEAF):
    original=stamp(path)
    if original[4]>limit: raise ValueError('Metadata leaf exceeds read bound')
    with path.open('rb') as stream:
        def descriptor():
            s=os.fstat(stream.fileno())
            return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)
        if descriptor()!=original[:6]: raise ValueError('Original read descriptor differs')
        raw=stream.read(limit+1)
        if descriptor()!=original[:6]: raise ValueError('Read descriptor changed')
    if len(raw)!=original[4] or stamp(path)!=original:
        raise ValueError('Original metadata changed during read')
    return raw,{'path':str(path),'bytes':len(raw),'sha256':digest(raw),'physical':original}


def expired(*_): raise TimeoutError('Metadata-only collection exceeded300seconds')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--guard-directory',required=True,type=Path)
    parser.add_argument('--guard-bytes',required=True,type=int)
    parser.add_argument('--guard-sha256',required=True)
    parser.add_argument('--self-sha256',required=True)
    args=parser.parse_args();folder=args.guard_directory
    if (sys.platform!='linux' or Path.cwd()!=ROOT
            or Path(__file__)!=ROOT/'.runtime/collect_prepared_entry578_nine_metadata_alias_successor.py'
            or folder.parent!=ROOT/'.runtime/verification'
            or not re.fullmatch('guarded-[0-9a-f]{32}',folder.name)
            or not 0<args.guard_bytes<=LEAF
            or not HEX.fullmatch(args.guard_sha256) or not HEX.fullmatch(args.self_sha256)):
        raise ValueError('Explicit original terminal guard and source pins required')
    signal.signal(signal.SIGALRM,expired);signal.alarm(300);started=time.monotonic()
    held={};payload={};rows={};total=0;graph=[];edges=[];excluded=set();invalid_json=[];absent=[]
    def hold(path,expected=None):
        nonlocal total
        path=Path(path)
        if str(path) not in held:
            raw,row=read(path);total+=len(raw)
            if total>TOTAL:raise ValueError('Aggregate input metadata exceeds64MiB')
            held[str(path)]=(raw,row)
        raw,row=held[str(path)]
        if expected:
            for key in ('bytes','sha256'):
                if key in expected and expected[key]!=row[key]:raise ValueError('Declared original bytes differ: '+str(path))
            physical=expected.get('physical')
            if isinstance(physical,(list,tuple)) and len(physical)==8:
                if encode(physical)!=encode(row['physical']):raise ValueError('Original A physical authority differs')
            elif isinstance(physical,(list,tuple)) and len(physical)==7:
                actual=row['physical'];converted=[actual[0],actual[1],actual[4],actual[5],actual[6],actual[3],
                    [(p,dev,ino) for p,dev,ino,mode in actual[7]]]
                if encode(physical)!=encode(converted):raise ValueError('Original C physical authority differs')
        return raw,row
    def add(path,expected=None):
        path=Path(path);raw,row=hold(path,expected);name=path.relative_to(ROOT).as_posix()
        if name not in payload:
            if len(payload)>=399:raise ValueError('More than399 metadata payload leaves')
            payload[name]=raw;rows[name]=row
            if path.suffix=='.json':
                try:value=parse(raw)
                except (ValueError,UnicodeError) as error:
                    invalid_json.append({'path':str(path),'error':type(error).__name__,
                                         'scope':'literal_failed_partial_preserved_not_interpreted'})
                else:graph.append((path,value))
        return raw,row
    hold(Path(__file__),{'sha256':args.self_sha256})
    freeze=parse(hold(FREEZE[0],{'bytes':FREEZE[1],'sha256':FREEZE[2]})[0])
    manifest=parse(hold(ADMISSION[0],{'bytes':ADMISSION[1],'sha256':ADMISSION[2]})[0])
    all_sources=freeze['owned_files']+freeze['external_files'];source_rows={r['path']:r for r in all_sources}
    if len(source_rows)!=578 or len(freeze['owned_files'])!=32 or len(freeze['external_files'])!=546:
        raise ValueError('Exact source578 closure differs')
    for row in all_sources:
        path=Path(row['path'])
        if (set(row)!={'path','bytes','sha256'} or path.is_absolute() or '..' in path.parts
                or path.as_posix()!=row['path']):raise ValueError('Unsafe frozen source metadata path')
        hold(ROOT/path,row)
    def members():
        return (sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')),
                sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')))
    original_members=members()
    if original_members!=(freeze['production_source_members'],freeze['permanent_test_members']) or tuple(map(len,original_members))!=(116,126):
        raise ValueError('Current116/permanent126 membership differs')
    if manifest['expected_count']!=9 or manifest['limits']!=LIMITS or manifest['maximum_controller_invocations']!=3:
        raise ValueError('Exact prospective private9 manifest differs')
    guard=parse(add(folder/'result.json',{'bytes':args.guard_bytes,'sha256':args.guard_sha256})[0])
    if (guard.get('status') not in ('complete','failed') or guard.get('command')!=manifest['command']
            or guard.get('limits')!=LIMITS or guard.get('output_directory')!=str(folder)):
        raise ValueError('Original terminal guard command/limits/status differs')
    launched={str(ROOT/p):source_rows[p]['sha256'] for p in original_members[0]}
    if guard.get('source_hashes_at_launch')!=launched:raise ValueError('Original launch source116 differs')
    for key in ('elapsed_seconds','peak_process_tree_rss_mib'):
        value=guard.get(key)
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:
            raise ValueError('Original terminal resource value is invalid')
    if guard['status']=='complete' and (guard.get('returncode')!=0 or guard.get('source_inventory_unchanged') is not True):
        raise ValueError('Complete guard lacks original completion fields')
    for name in ('stdout','stderr'):
        raw,row=add(folder/(name+'.txt'));field=name+'_sha256'
        if field in guard:
            if row['sha256']!=guard[field]:raise ValueError('Recorded producer stream SHA differs')
        elif guard['status']=='complete':raise ValueError('Complete guard omitted original stream SHA')
    if os.path.lexists(JUNIT):add(JUNIT)
    else:absent.append(str(JUNIT))
    if not BASE.is_dir() or BASE.resolve()!=BASE:raise ValueError('Original pytest workspace absent or indirect')
    def tree_snapshot():
        directories=[];files=[];aliases=[];entries=0;pending=[BASE]
        while pending:
            path=pending.pop()
            if len(directories)>=128 or len(path.relative_to(BASE).parts)>10:raise ValueError('Directory/depth bound exceeded')
            directories.append((str(path),parents(path/'unused')))
            for leaf in sorted(path.iterdir()):
                entries+=1
                if entries>2000:raise ValueError('Tree entry bound exceeded')
                s=leaf.lstat()
                if stat.S_ISLNK(s.st_mode):
                    if path!=BASE or leaf.name not in PYTEST_ALIASES:
                        raise ValueError('Undeclared original pytest alias')
                    def link_stamp():
                        item=leaf.lstat()
                        if not stat.S_ISLNK(item.st_mode):raise ValueError('Original pytest alias replaced')
                        return (item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,
                                item.st_mtime_ns,item.st_ctime_ns)
                    original_link=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
                    if link_stamp()!=original_link:raise ValueError('Original pytest alias changed before capture')
                    ancestry=parents(leaf);literal=os.readlink(leaf)
                    target=BASE/PYTEST_ALIASES[leaf.name]
                    if literal!=str(target):raise ValueError('Original pytest alias target differs')
                    item=target.lstat()
                    target_stamp=(item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,
                                  item.st_mtime_ns,item.st_ctime_ns)
                    target_parents=parents(target)
                    if not stat.S_ISDIR(item.st_mode) or target.resolve()!=target:
                        raise ValueError('Pytest alias target requires direct literal sibling directory')
                    if link_stamp()!=original_link or os.readlink(leaf)!=literal or parents(leaf)!=ancestry:
                        raise ValueError('Original pytest alias changed during capture')
                    aliases.append({'path':str(leaf),'physical':original_link,'parents':ancestry,
                                    'readlink':literal,'target_directory_physical':target_stamp,
                                    'target_directory_parents':target_parents,
                                    'scope':'excluded_alias_no_payload_no_traversal'})
                    continue
                if leaf.resolve()!=leaf:raise ValueError('Indirect original pytest tree')
                if stat.S_ISDIR(s.st_mode):
                    if leaf.name not in BLOCKED:pending.append(leaf)
                elif stat.S_ISREG(s.st_mode):
                    if leaf.suffix in ('.json','.txt') and leaf.name!='reference-admission.json':files.append(str(leaf))
                else:raise ValueError('Unexpected original pytest tree entry')
        if {Path(row['path']).name for row in aliases}!=set(PYTEST_ALIASES):
            raise ValueError('All four original pytest aliases required')
        return sorted(directories),sorted(files),sorted(aliases,key=lambda row:row['path'])
    original_tree=tree_snapshot()
    for name in original_tree[1]:add(Path(name))
    index=0;containers=0
    def follow(path,expected,origin):
        if not isinstance(path,str) or not path.startswith('/'):return
        p=Path(path)
        if '..' in p.parts:raise ValueError('Nonliteral graph path')
        if (not p.is_relative_to(BASE) or any(part in BLOCKED for part in p.parts)
                or any(part in PYTEST_ALIASES for part in p.relative_to(BASE).parts)
                or p.suffix not in ('.json','.txt') or p.name=='reference-admission.json'):
            excluded.add(path)
            if len(excluded)>4000:raise ValueError('Excluded reference bound exceeded')
            return
        if not os.path.lexists(p):
            if len(absent)>=4000:raise ValueError('Missing reference bound exceeded')
            if path not in absent:absent.append(path)
            return
        add(p,expected);edges.append({'from':str(origin),'to':str(p),'declared_identity':expected})
        if len(edges)>4000:raise ValueError('Reference edge bound exceeded')
    while index<len(graph):
        origin,body=graph[index];index+=1;stack=[body]
        while stack:
            value=stack.pop();containers+=1
            if containers>500000:raise ValueError('JSON container bound exceeded')
            if isinstance(value,list):stack.extend(x for x in value if isinstance(x,(list,dict)))
            elif isinstance(value,dict):
                if 'path' in value and ('sha256' in value or 'bytes' in value):
                    follow(value['path'],{k:value[k] for k in ('bytes','sha256','physical') if k in value},origin)
                for key in ('manifest_path','map_path','automatic_manifest_path','worker_manifest_path'):
                    if key in value:follow(value[key],{},origin)
                if isinstance(value.get('analysis_paths'),list):
                    for path in value['analysis_paths']:follow(path,{},origin)
                stack.extend(x for x in value.values() if isinstance(x,(list,dict)))
    value={'schema':'prepared-entry578-nine-metadata-intake-v1',
        'scope':'Collection-time metadata provenance only; no private9 result qualification.',
        'source_freeze_reference':{'path':str(FREEZE[0]),'bytes':FREEZE[1],'sha256':FREEZE[2]},
        'control_manifest_reference':{'path':str(ADMISSION[0]),'bytes':ADMISSION[1],'sha256':ADMISSION[2]},
        'producer_status':guard['status'],'producer_returncode':guard.get('returncode'),
        'producer_returncode_field_present':'returncode' in guard,'producer_fields_unmodified':True,
        'producer_stream_digest_fields_present':{n:n+'_sha256' in guard for n in ('stdout','stderr')},
        'producer_postinventory_field_present':'source_inventory_unchanged' in guard,
        'guard_reference':rows[(folder/'result.json').relative_to(ROOT).as_posix()],
        'excluded_pytest_aliases':original_tree[2],
        'graph_edges':edges,'excluded_references':sorted(excluded),'absent_metadata':sorted(absent),
        'invalid_partial_JSON':invalid_json,'source_scope':'All578 literal source/metadata rows plus primary, current116/test126 held before/after collection; distinct from producer execution proof.',
        'files':rows,'collected_leaf_count':len(payload),'collection_inputs':[row for raw,row in held.values()],
        'media_or_model_bodies_read':False,'tests_replayed':False,'activation':False,'merge_clearance':False}
    payload['MANIFEST.json']=encode(value)
    if sum(map(len,payload.values()))>TOTAL:raise ValueError('Metadata ZIP aggregate exceeds64MiB')
    target=OUTPUT;owner=None
    def prove():
        if members()!=original_members or tree_snapshot()!=original_tree:raise ValueError('Original source/tree membership changed')
        for name in absent:
            if os.path.lexists(name):raise ValueError('Original absent metadata appeared after collection')
        for name,(raw,row) in held.items():
            now,actual=read(Path(name))
            if now!=raw or encode(actual)!=encode(row):raise ValueError('Original held metadata changed')
    try:
        ancestry=parents(target)
        with target.open('xb') as stream:
            s=os.fstat(stream.fileno());owner=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,ancestry)
            with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED) as archive:
                for name,raw in payload.items():archive.writestr(name,raw)
            stream.flush();os.fsync(stream.fileno())
        raw,row=read(target,65*1024**2)
        if tuple(row['physical'][:4])!=owner[:4] or row['physical'][-1]!=ancestry:raise ValueError('Created ZIP owner changed')
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if archive.namelist()!=list(payload):raise ValueError('ZIP member order/names differ')
            for info in archive.infolist():
                if info.flag_bits&1 or info.file_size!=len(payload[info.filename]) or archive.read(info)!=payload[info.filename]:
                    raise ValueError('ZIP CRC/size/payload differs')
        prove();final,finalrow=read(target,65*1024**2)
        if final!=raw or encode(finalrow)!=encode(row):raise ValueError('Original ZIP terminal proof differs')
        print(encode({'status':'metadata_intake_complete_not_private9_qualification','archive':row,
              'producer_status':guard['status'],'metadata_leaves':len(rows),'elapsed_seconds':time.monotonic()-started}).decode(),flush=True)
        prove();final,finalrow=read(target,65*1024**2)
        if final!=raw or encode(finalrow)!=encode(row):raise ValueError('Original ZIP changed after footer')
    except BaseException as error:
        if owner is not None:
            try:
                actual=stamp(target)
                if actual[:4]==owner[:4] and actual[-1]==owner[-1]:target.unlink()
            except (OSError,ValueError) as cleanup:error.add_note('Original-only ZIP cleanup: '+str(cleanup)[:500])
        raise
    return 0


if __name__=='__main__':raise SystemExit(main())
