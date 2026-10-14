"""One-use root collection of fixed original current116 entry RED metadata; no target imports or media."""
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

ROOT = Path('/workspaces/djai-engine')
FAMILY = ROOT/'development/instrumental-entry-current116-route-successor'
FREEZE = (FAMILY/'SOURCE-FREEZE.json',104646,'081aa00537778e2debe19ab809091be2b872f1b4db9f80bdb2a76f2bf1d4effd')
ADMISSION = (FAMILY/'CONTROL-MANIFEST.json',3746,'a9bfde9c1b0a666757a8f74e2a0699a21b3599ec32dc2740237e01ed716ab930')
BASE = ROOT/'.runtime/verification-workspaces/instrumental-entry-red-00d30084fb90429586359305be4c9499'
JUNIT = ROOT/'.runtime/cloud-reports/instrumental-entry-red-00d30084fb90429586359305be4c9499.xml'
LIMITS = {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
LEAF = 16*1024**2
TOTAL = 64*1024**2
HEX = re.compile(r'[0-9a-f]{64}\Z')
BLOCKED = {'models','checkpoints','frozen-source','private-source','source-archive','annotations'}
CONTROLLERS = [{'path': '/workspaces/djai-engine/.runtime/verification-workspaces/instrumental-entry-red-00d30084fb90429586359305be4c9499/entry-policy-positive0/controller-stdout.json', 'bytes': 73352, 'sha256': 'dc3891d529bb3d0365b1d9e69655076419f072a4d15f296b5b8d17ce8b073cf2', 'job_directory': '/workspaces/djai-engine/.runtime/verification-workspaces/instrumental-entry-red-00d30084fb90429586359305be4c9499/entry-policy-positive0/jobs/ui-job-e9af559616b5478d8553f6cb3229f5bf'}, {'path': '/workspaces/djai-engine/.runtime/verification-workspaces/instrumental-entry-red-00d30084fb90429586359305be4c9499/test_E3_distinct_vocal_owners_0/controller-stdout.json', 'bytes': 74920, 'sha256': 'd8f6a1e75108ace3b25440c0171981c36ddb5435025c97c7c2c6b8d493a2249d', 'job_directory': '/workspaces/djai-engine/.runtime/verification-workspaces/instrumental-entry-red-00d30084fb90429586359305be4c9499/test_E3_distinct_vocal_owners_0/jobs/ui-job-82d8e69829a84c0e9dca3dbd09406d2f'}]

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
            or Path(__file__)!=ROOT/'.runtime/collect_instrumental_entry_current116_red494_metadata.py'
            or folder!=ROOT/'.runtime/verification/guarded-c91b0c5fc7a94f97b8507308f191a7c4'
            or not 0<args.guard_bytes<=LEAF
            or not HEX.fullmatch(args.guard_sha256) or not HEX.fullmatch(args.self_sha256)):
        raise ValueError('Fixed original terminal directory and explicit source pins required')
    signal.signal(signal.SIGALRM,expired);signal.alarm(300);started=time.monotonic()
    held={};payload={};rows={};total=0;graph=[];edges=[];excluded=set()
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
                if key in expected and expected[key]!=row[key]:raise ValueError('Declared original identity differs: '+str(path))
            if 'physical' in expected and len(expected['physical'])==8 and encode(expected['physical'])!=encode(row['physical']):
                raise ValueError('Original declared eight-field physical identity differs')
        return raw,row
    def add(path,expected=None):
        path=Path(path);raw,row=hold(path,expected);name=path.relative_to(ROOT).as_posix()
        if name not in payload:
            if len(payload)>=399:raise ValueError('More than399 payload leaves')
            payload[name]=raw;rows[name]=row
            if path.suffix=='.json':graph.append((path,parse(raw)))
        return raw,row
    hold(Path(__file__),{'sha256':args.self_sha256})
    freeze=parse(hold(FREEZE[0],{'bytes':FREEZE[1],'sha256':FREEZE[2]})[0])
    manifest=parse(hold(ADMISSION[0],{'bytes':ADMISSION[1],'sha256':ADMISSION[2]})[0])
    source_rows={row['path']:row for row in freeze['owned_files']+freeze['external_files']}
    if len(source_rows)!=494 or len(freeze['owned_files'])!=32 or len(freeze['external_files'])!=462:
        raise ValueError('Source494 closure differs')
    def members():
        return (sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')),
                sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')))
    original_members=members()
    if (original_members!=(freeze['production_members'],freeze['permanent_test_members'])
            or tuple(map(len,original_members))!=(116,125)):
        raise ValueError('Current116/permanent125 membership differs')
    for name in set(original_members[0]+original_members[1]+[row['path'] for row in freeze['owned_files']]):
        hold(ROOT/name,source_rows[name])
    guard=parse(add(folder/'result.json',{'bytes':args.guard_bytes,'sha256':args.guard_sha256})[0])
    if (guard.get('status')!='failed' or guard.get('returncode')!=1 or guard.get('command')!=manifest['command']
            or guard.get('limits')!=LIMITS or guard.get('output_directory')!=str(folder)):
        raise ValueError('Original failed RED command/limits/status differs')
    launched={str(ROOT/p):source_rows[p]['sha256'] for p in original_members[0]}
    if guard.get('source_hashes_at_launch')!=launched:raise ValueError('Original launch source116 differs')
    for key,cap in [('elapsed_seconds',600),('peak_process_tree_rss_mib',3072)]:
        v=guard.get(key)
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<v<=cap:
            raise ValueError('Original failed resource fields outside fixed caps')
    for n in ('stdout','stderr'):
        raw,row=add(folder/(n+'.txt'))
        if n+'_sha256' in guard and row['sha256']!=guard[n+'_sha256']:
            raise ValueError('Recorded producer stream hash differs')
    add(JUNIT)
    roots=[];controllers=[]
    for ref in CONTROLLERS:
        body=parse(add(Path(ref['path']),ref)[0]);state=body['controller_state'];env=body['worker_envelope'];core=env['core_result']
        root=Path(ref['job_directory']);roots.append(root)
        if (not root.is_relative_to(BASE) or state['output_directory']!=str(root)
                or body['status']!='complete_TEST_set' or core['status']!='complete_TEST_set'
                or state['cleanup_complete'] is not True or env['execution']['production_source_count']!=116
                or len(state['source_identities'])!=3 or len(core['map_references'])!=3):
            raise ValueError('Original completed controller association differs')
        for key in ('launch_reference',):add(Path(env['execution'][key]['path']),env['execution'][key])
        add(Path(env['core_result_reference']['path']),env['core_result_reference'])
        add(Path(state['manifest_path']))
        add(Path(ref['path']).parent/'request.json')
        add(Path(ref['path']).parent/'TEST-control.json')
        controllers.append({'controller_reference':{k:ref[k] for k in ('path','bytes','sha256')},
            'status':body['status'],'execution':env['execution'],'source_identities':state['source_identities'],
            'cleanup_complete':state['cleanup_complete'],'planning_reference':core['planning_reference']})
    def tree_snapshot():
        directories=[];files=[];entries=0;pending=list(roots)
        while pending:
            path=pending.pop()
            if len(directories)>=128 or len(path.relative_to(BASE).parts)>10:raise ValueError('Directory/depth bound exceeded')
            ancestry=parents(path/'unused');directories.append((str(path),ancestry))
            for leaf in sorted(path.iterdir()):
                entries+=1
                if entries>2000:raise ValueError('Tree entry bound exceeded')
                s=leaf.lstat()
                if leaf.resolve()!=leaf or stat.S_ISLNK(s.st_mode):raise ValueError('Indirect original job tree')
                if stat.S_ISDIR(s.st_mode):
                    if leaf.name not in BLOCKED:pending.append(leaf)
                elif stat.S_ISREG(s.st_mode):
                    if leaf.suffix in ('.json','.txt') and leaf.name!='reference-admission.json':files.append(str(leaf))
                else:raise ValueError('Unexpected original job tree entry')
        return sorted(directories),sorted(files)
    original_tree=tree_snapshot()
    for name in original_tree[1]:add(Path(name))
    index=0;containers=0
    def follow(path,expected,origin):
        if not isinstance(path,str) or not path.startswith('/'):return
        p=Path(path)
        if '..' in p.parts:raise ValueError('Nonliteral graph path')
        if (not p.is_relative_to(BASE) or any(part in BLOCKED for part in p.parts)
                or p.suffix not in ('.json','.txt') or p.name=='reference-admission.json'):
            excluded.add(path)
            if len(excluded)>4000:raise ValueError('Excluded reference bound exceeded')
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
                    for name in value['analysis_paths']:follow(name,{},origin)
                stack.extend(x for x in value.values() if isinstance(x,(list,dict)))
    value={'schema':'instrumental-entry-current116-red494-metadata-intake-v1',
        'scope':'Collection-time metadata proof only; no media/model/annotation or frozen-source traversal.',
        'producer_status':guard['status'],'producer_returncode':guard['returncode'],
        'producer_fields_unmodified':True,'producer_stream_digest_fields_present':{n:n+'_sha256' in guard for n in ('stdout','stderr')},
        'producer_postinventory_field_present':'source_inventory_unchanged' in guard,
        'controllers':controllers,'graph_edges':edges,'excluded_references':sorted(excluded),
        'source_scope':'Exact494 primary and manifest, own32/current116/permanent125 only; remaining462 history not independently restatted.',
        'files':rows,'collected_leaf_count':len(payload),'collection_inputs':[row for raw,row in held.values()],
        'media_or_model_bodies_read':False,'activation':False,'merge_clearance':False}
    payload['MANIFEST.json']=encode(value)
    if sum(map(len,payload.values()))>TOTAL:raise ValueError('Archive aggregate exceeds64MiB')
    target=ROOT/'.runtime/cloud-reports/instrumental-entry-current116-red494-c91b-metadata.zip';owner=None
    def prove():
        if members()!=original_members or tree_snapshot()!=original_tree:raise ValueError('Original source/tree membership changed')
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
            if archive.namelist()!=list(payload):raise ValueError('Archive member order/names differ')
            for info in archive.infolist():
                if info.flag_bits&1 or info.file_size!=len(payload[info.filename]) or archive.read(info)!=payload[info.filename]:
                    raise ValueError('Archive CRC/size/payload differs')
        prove();final,finalrow=read(target,65*1024**2)
        if final!=raw or encode(finalrow)!=encode(row):raise ValueError('Original ZIP terminal proof differs')
        print(encode({'status':'metadata_intake_complete_not_policy_qualification','archive':row,
            'producer_status':guard['status'],'metadata_leaves':len(rows),'elapsed_seconds':time.monotonic()-started}).decode(),flush=True)
    except BaseException:
        if owner is not None:
            try:
                actual=stamp(target)
                if actual[:4]==owner[:4] and actual[-1]==owner[-1]:target.unlink()
            except (OSError,ValueError):pass
        raise
    return 0


if __name__=='__main__':raise SystemExit(main())
