"""Root-only original public a358 metadata collection; no media, models or project imports."""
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
BASE=ROOT/'benchmarks/autonomous-mix/evaluation-a358d39d0dab456f99035f2f280858b4'
CASE=BASE/'cli-cases/2-source'
CONTROLLER=CASE/'ui-job-3b72633905c44eecadc8f7d8d17a62d7'
OUTPUT=ROOT/'.runtime/cloud-reports/public-a358-original-metadata.zip'
VERIFIER=(ROOT/'scripts/verify_autonomous_mix.py',29209,
          '6a22100f053b57bd451bc4e2b3b8df5a31bbbb1678d8d637b7cd5e82bcdca152')
INVENTORY_SHA='45888a949c63205feada6b7d8d02abddd9855eeefaaba75771c15ead710f3476'
LAUNCH=(CONTROLLER/'worker-launch.json',56118,
        '724cae476b5026083861d7ee2256b683a8704950f96fe4eda0f8a157ad014f7c')
POLICY='actual-public-cli-supervised-automatic-analysis-v2'
LEAF=16*1024**2
TOTAL=64*1024**2
HEX=re.compile(r'[0-9a-f]{64}\Z')
BLOCKED={'models','checkpoints','frozen-code','frozen-source','private-source',
         'source-archive','sources','annotations','__pycache__'}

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
    parser.add_argument('--result-bytes',type=int,required=True)
    parser.add_argument('--result-sha256',required=True)
    parser.add_argument('--self-sha256',required=True)
    args=parser.parse_args()
    if (sys.platform!='linux' or Path.cwd()!=ROOT
            or Path(__file__)!=ROOT/'.runtime/collect_public_a358_metadata.py'
            or not 0<args.result_bytes<=LEAF or not HEX.fullmatch(args.result_sha256)
            or not HEX.fullmatch(args.self_sha256)):
        raise ValueError('Exact root, original result and self pins are required')
    signal.signal(signal.SIGALRM,expired);signal.alarm(300);started=time.monotonic()
    held={};payload={};rows={};total=0;graph=[];edges=[];excluded=set();invalid_json=[];absent=[]
    def hold(path,expected=None):
        nonlocal total
        path=Path(path)
        if str(path) not in held:
            raw,row=read(path);total+=len(raw)
            if total>TOTAL:raise ValueError('Aggregate retained inputs exceed64MiB')
            held[str(path)]=(raw,row)
        raw,row=held[str(path)]
        for key in ('bytes','sha256'):
            if expected and key in expected and expected[key]!=row[key]:
                raise ValueError('Declared original metadata identity differs: '+str(path))
        return raw,row
    def permitted(path):
        return (path.is_absolute() and path.is_relative_to(BASE) and '..' not in path.parts
                and not any(p in BLOCKED for p in path.relative_to(BASE).parts)
                and path.suffix.lower() in ('.json','.txt','.log'))
    def add(path,expected=None):
        path=Path(path)
        if not permitted(path):raise ValueError('Metadata payload outside fixed allowlist')
        raw,row=hold(path,expected);name=path.relative_to(ROOT).as_posix()
        if name not in payload:
            if len(payload)>=499:raise ValueError('More than499 original leaves plus manifest')
            payload[name]=raw;rows[name]=row
            if path.suffix.lower()=='.json':
                try:value=parse(raw)
                except (ValueError,UnicodeError) as error:
                    invalid_json.append({'path':str(path),'error':type(error).__name__,
                        'scope':'literal_failed_partial_preserved_not_interpreted'})
                else:graph.append((path,value))
        return raw,row
    def object_at(path,expected=None):
        body=parse(add(path,expected)[0])
        if not isinstance(body,dict):raise ValueError('Required metadata object differs: '+str(path))
        return body
    hold(Path(__file__),{'sha256':args.self_sha256})
    hold(VERIFIER[0],{'bytes':VERIFIER[1],'sha256':VERIFIER[2]})
    def members():
        return sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    original_members=members()
    if len(original_members)!=116:raise ValueError('Original complete116 source membership differs')
    source_hashes={str(VERIFIER[0]):VERIFIER[2]}
    for name in original_members:
        raw,row=hold(ROOT/name);source_hashes[str(ROOT/name)]=row['sha256']
    if digest(encode(source_hashes))!=INVENTORY_SHA:
        raise ValueError('Original verifier and full116 source byte epoch differs')
    result=object_at(BASE/'results.json',{'bytes':args.result_bytes,'sha256':args.result_sha256})
    if (result.get('status')!='failed' or result.get('driver_policy')!=POLICY
            or result.get('output_directory')!=str(BASE)):
        raise ValueError('Exact original failed public result differs')
    protocol=object_at(BASE/'protocol.json',{'sha256':result['protocol_sha256']})
    if (protocol.get('status')!='frozen_before_execution' or protocol.get('driver_policy')!=POLICY
            or protocol.get('code_hashes')!=source_hashes
            or protocol.get('archived_code_hashes')!=source_hashes
            or protocol.get('limits')!={'timeout_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256}):
        raise ValueError('Original protocol/source declarations differ')
    declared_sources=protocol.get('source_hashes')
    names=[str(BASE/'sources'/('synthetic-%02d.wav'%i)) for i in range(1,21)]
    if (not isinstance(declared_sources,dict) or set(declared_sources)!=set(names)
            or any(not isinstance(v,str) or not HEX.fullmatch(v) for v in declared_sources.values())):
        raise ValueError('Original20 declared source digests differ')
    expected_cases=[{'case':str(n)+'-source','sources':names[:n],'duration_seconds':d}
                    for n,d in ((2,12.123),(3,18.321),(20,120.456))]
    if protocol.get('cases')!=expected_cases:raise ValueError('Original2/3/20 protocol differs')
    workers=object_at(BASE/'worker-results.json');add(BASE/'worker.log')
    if (workers.get('driver_policy')!=POLICY or not isinstance(workers.get('cases'),list)
            or len(workers['cases'])!=1 or workers['cases'][0].get('case')!='2-source'):
        raise ValueError('Original partial two-source worker record differs')
    row=workers['cases'][0]
    controller=object_at(CONTROLLER/'controller-result.json')
    launch=object_at(LAUNCH[0],{'bytes':LAUNCH[1],'sha256':LAUNCH[2]})
    if (controller.get('worker_launch_path')!=str(LAUNCH[0])
            or controller.get('worker_launch_sha256')!=LAUNCH[2]
            or launch.get('paths')!=names[:2] or launch.get('duration_seconds')!=12.123
            or launch.get('instructions') is not None
            or launch.get('output_root')!=str(CONTROLLER/'worker')):
        raise ValueError('Original launch/controller association differs')
    execution=launch.get('execution')
    if (not isinstance(execution,dict) or execution.get('memory_mib')!=3072
            or execution.get('available_floor_mib')!=256
            or execution.get('worker_root')!=launch['output_root']):
        raise ValueError('Original execution context differs')
    start=execution.get('started_monotonic');deadline=execution.get('deadline_monotonic')
    if (any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in (start,deadline))
            or start<0 or deadline<=start):raise ValueError('Original finite deadline metadata differs')
    identities=execution.get('source_identities')
    if (not isinstance(identities,list) or len(identities)!=2
            or any(not isinstance(x,dict) or x.get('path')!=names[i]
                   or x.get('sha256')!=declared_sources[names[i]]
                   or type(x.get('size')) is not int or x['size']<=0 for i,x in enumerate(identities))):
        raise ValueError('Original launch source declarations do not match protocol')
    implementation=execution.get('implementation')
    if not isinstance(implementation,dict):raise ValueError('Original implementation metadata absent')
    inv=implementation.get('source_inventory')
    if (not isinstance(inv,list) or len(inv)!=116 or any(not isinstance(x,dict) for x in inv)
            or len({x.get('path') for x in inv})!=116
            or {x.get('path'):x.get('sha256') for x in inv}!={k:v for k,v in source_hashes.items() if k!=str(VERIFIER[0])}):
        raise ValueError('Original controller source116 does not match protocol/current bytes')
    expected_command=[sys.executable,'-m','djai','create-mix',*names[:2],
                      '--duration','12.123','--output',str(CASE)]
    if row.get('command')!=expected_command:raise ValueError('Original public command differs')
    if (row.get('stdout_path')!=str(CASE/'public-stdout.json')
            or row.get('stderr_path')!=str(CASE/'public-stderr.log')):
        raise ValueError('Original public stream paths differ')
    stdout=object_at(CASE/'public-stdout.json',{'sha256':row['stdout_sha256']})
    add(CASE/'public-stderr.log',{'sha256':row['stderr_sha256']})
    manifest_path=Path(row['manifest_path'])
    if (not permitted(manifest_path) or str(manifest_path)!=controller.get('worker_manifest_path')
            or str(manifest_path)!=stdout.get('manifest_path')):
        raise ValueError('Original saved public manifest path differs')
    manifest=object_at(manifest_path,{'sha256':row['manifest_sha256']})
    if manifest!=stdout:raise ValueError('Original public stdout differs from saved manifest')
    def tree_snapshot():
        directories=[];files=[];entries=0;pending=[BASE]
        while pending:
            path=pending.pop()
            if len(directories)>=500 or len(path.relative_to(BASE).parts)>16:
                raise ValueError('Directory/depth bound exceeded')
            directories.append((str(path),parents(path/'unused')))
            for leaf in sorted(path.iterdir()):
                entries+=1
                if entries>20000:raise ValueError('Tree entry bound exceeded')
                s=leaf.lstat()
                if leaf.resolve()!=leaf or stat.S_ISLNK(s.st_mode):raise ValueError('Indirect evaluation entry')
                if stat.S_ISDIR(s.st_mode):
                    if leaf.name not in BLOCKED:pending.append(leaf)
                elif stat.S_ISREG(s.st_mode):
                    if permitted(leaf):
                        if s.st_nlink!=1:raise ValueError('Metadata hardlink refused')
                        files.append(str(leaf))
                        if len(files)>499:raise ValueError('Metadata leaf count exceeds499')
                else:raise ValueError('Nonregular evaluation entry')
        return sorted(directories),sorted(files)
    original_tree=tree_snapshot()
    for name in original_tree[1]:add(Path(name))
    index=0;containers=0
    def follow(path,expected,origin):
        if not isinstance(path,str) or not path.startswith('/'):return
        p=Path(path)
        if '..' in p.parts:raise ValueError('Nonliteral graph path')
        if not permitted(p):
            excluded.add(path)
            if len(excluded)>10000:raise ValueError('Excluded reference bound exceeded')
            return
        if not os.path.lexists(p):
            if len(absent)>=10000:raise ValueError('Missing reference bound exceeded')
            if path not in absent:absent.append(path)
            return
        add(p,expected);edges.append({'from':str(origin),'to':str(p),'declared_identity':expected})
        if len(edges)>10000:raise ValueError('Reference edge bound exceeded')
    while index<len(graph):
        origin,body=graph[index];index+=1;stack=[body]
        while stack:
            value=stack.pop();containers+=1
            if containers>500000:raise ValueError('JSON container bound exceeded')
            if isinstance(value,list):stack.extend(x for x in value if isinstance(x,(list,dict)))
            elif isinstance(value,dict):
                if 'path' in value and ('sha256' in value or 'bytes' in value):
                    follow(value['path'],{k:value[k] for k in ('bytes','sha256') if k in value},origin)
                for key in ('manifest_path','map_path','automatic_manifest_path','worker_manifest_path',
                            'worker_launch_path','planning_path','request_path','result_path','stdout_path','stderr_path'):
                    if key in value:
                        sha=value.get(key[:-5]+'_sha256')
                        follow(value[key],{'sha256':sha} if isinstance(sha,str) else {},origin)
                for key in ('analysis_paths','map_paths'):
                    if isinstance(value.get(key),list):
                        for path in value[key]:follow(path,{},origin)
                for key,child in value.items():
                    if isinstance(key,str) and key.startswith('/') and isinstance(child,dict):
                        follow(key,{k:child[k] for k in ('bytes','sha256') if k in child},origin)
                stack.extend(x for x in value.values() if isinstance(x,(list,dict)))
    value={'schema':'public-a358-original-metadata-intake-v1',
        'scope':'Original failed verifier metadata preservation, not public-case qualification.',
        'evaluation_root':str(BASE),'producer_status':result['status'],'producer_fields_unmodified':True,
        'producer_field_presence':{key:key in result for key in ('frozen_inputs_unchanged','worker_results_sha256','cases')},
        'producer_worker_case_count':len(workers['cases']),
        'producer_worker_case_status':row.get('status'),'producer_validation_status':row.get('validation_status'),
        'producer_controller_status':controller.get('status'),
        'original_execution_times':{'started_monotonic':start,'deadline_monotonic':deadline,
             'subtraction_seconds':deadline-start,'writer_addition_equal':deadline==start+600},
        'result_reference':rows[(BASE/'results.json').relative_to(ROOT).as_posix()],
        'verifier_reference':held[str(VERIFIER[0])][1],
        'current_source_members':original_members,'current_code_hashes':source_hashes,
        'current_inventory_digest':INVENTORY_SHA,
        'source_scope':'Original protocol and launch116 declarations match current retained code bytes; collection-time before/after proof only, not missing producer success proof.',
        'media_scope':'Protocol source hashes and launch identities compared as saved declarations; no media, frozen-code or model bodies read; external graph references not followed.',
        'graph_scope':'All eligible fixed-tree metadata retained; declared metadata byte/SHA edges checked. Producer physical arrays retained literally, not reinterpreted as collection-time ownership.',
        'graph_edges':edges,'excluded_references':sorted(excluded),'absent_metadata':sorted(absent),
        'invalid_partial_JSON':invalid_json,'files':rows,'collected_leaf_count':len(payload),
        'collection_inputs':[r for raw,r in held.values()],
        'limits':{'timeout_seconds':300,'aggregate_bytes':TOTAL,'leaf_bytes':LEAF,'maximum_archive_members':500},
        'media_or_model_bodies_read':False,'target_imports':False,'tests_replayed':False,'activation':False}
    payload['MANIFEST.json']=encode(value)
    if len(payload)>500 or sum(map(len,payload.values()))>TOTAL or len(payload['MANIFEST.json'])>LEAF:
        raise ValueError('Metadata archive payload bounds exceeded')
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
        print(encode({'status':'metadata_intake_complete_not_public_validation','archive':row,
              'producer_status':result['status'],'metadata_leaves':len(rows),'elapsed_seconds':time.monotonic()-started}).decode(),flush=True)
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
