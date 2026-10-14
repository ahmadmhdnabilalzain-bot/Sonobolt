"""One-use root cloud metadata intake; no target imports, media or scoring.

Collect only an explicitly pinned terminal supervisor directory. Owned-worker
JSON is bounded and publisher-reference bodies are excluded. External metadata
is followed only from hashed graph references into original job/map directories
under the canonical .runtime, with the same fixed source association. The
owned worker is confined to this one explicit guard below the fixed TMP parent. This is collection-time
evidence, never reconstructed producer execution proof.
"""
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
FAMILY = Path('/tmp/djai-jamalt-discovery-family-768024a08a574d5297ea3adfdc80a6ae')
GUARD_PARENT = Path('/tmp/djai-jamalt-discovery-verification')
SELF = Path('/tmp/collect_jamalt_discovery_fresh594_metadata.py')
FREEZE = (FAMILY/'SOURCE-FREEZE.json',130196,'eb8b2d0bdfa2e7508a7e56d181dfa6da70b586f88e899968204b1d86f2f70b88')
ADMISSION = (FAMILY/'COMMAND-MANIFEST.json',4020,'85d1eb66a9ccba70758d99d047caccfe2212515e8c17c567314f2f0506f81e43')
RUNTIME_INPUT = (FAMILY/'RUNTIME-QUALIFICATIONS.json',1499,'6d0776bb62c8ec66ca42505a3c061510b1bd48609a29c0d772f6be2658dd3658')
LIMITS = {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
LEAF = 16*1024**2
TOTAL = 64*1024**2
HEX = re.compile(r'[0-9a-f]{64}\Z')
JOB = re.compile(r'(?:job|automatic-map)-[0-9a-f]{32}\Z')
BLOCKED = {'models','checkpoints','frozen-source','private-source','source-archive','annotations'}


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
    args=parser.parse_args()
    folder=args.guard_directory
    if (sys.platform!='linux' or Path.cwd()!=ROOT
            or Path(__file__)!=SELF
            or folder.parent!=GUARD_PARENT
            or not re.fullmatch(r'guarded-[0-9a-f]{32}',folder.name)
            or not 0<args.guard_bytes<=LEAF
            or not HEX.fullmatch(args.guard_sha256) or not HEX.fullmatch(args.self_sha256)):
        raise ValueError('Explicit fixed cloud directory/source admission required')
    signal.signal(signal.SIGALRM,expired)
    signal.alarm(300)
    started=time.monotonic()
    original_folder=parents(folder/'unused')
    held={};payload={};rows={};total=0;excluded={};absent=[];graph=[];parse_failures={}
    def hold(path,expected=None):
        nonlocal total
        path=Path(path)
        if str(path) not in held:
            raw,row=read(path)
            total+=len(raw)
            if total>TOTAL: raise ValueError('Aggregate input metadata exceeds64MiB')
            held[str(path)]=(raw,row)
        raw,row=held[str(path)]
        if expected:
            for key in ('bytes','sha256'):
                if key in expected and expected[key]!=row[key]:
                    raise ValueError('Original declared metadata identity differs: '+str(path))
        return raw,row
    def add(path,expected=None):
        path=Path(path)
        raw,row=hold(path,expected)
        name=path.as_posix().lstrip('/')
        if name not in payload:
            if len(payload)>=399: raise ValueError('More than399 payload leaves plus manifest')
            payload[name]=raw;rows[name]=row
            if path.suffix=='.json':
                try: graph.append((path,parse(raw)))
                except (ValueError,UnicodeError) as error:
                    parse_failures[str(path)]=type(error).__name__+': '+str(error)[:500]
        return raw,row
    def note(path,reason):
        excluded[(str(path),reason)]={'path':str(path),'reason':reason}
        if len(excluded)>2000: raise ValueError('Too many excluded graph references')
    own,_=hold(Path(__file__),{'sha256':args.self_sha256})
    raw,_=hold(FREEZE[0],{'bytes':FREEZE[1],'sha256':FREEZE[2]})
    freeze=parse(raw)
    source_rows={row['path']:row for row in freeze['owned_files']+freeze['external_files']}
    raw,_=hold(ADMISSION[0],{'bytes':ADMISSION[1],'sha256':ADMISSION[2]})
    admission=parse(raw)
    if (len(source_rows)!=594 or len(freeze['owned_files'])!=18
            or len(freeze['external_files'])!=576
            or freeze.get('schema')!='jamalt-discovery-fixed-tmp-source-freeze-v1'
            or freeze.get('status')!='held_source_only_actual_prerequisites_pinned_natural_unexecuted'
            or admission.get('schema')!='jamalt-discovery-fixed-tmp-one-use-command-v1'
            or admission.get('status')!='source_proposal_not_invoked'
            or admission.get('attempt_id')!='ed519618f8f648c79dba39b06dfc69d3'
            or admission.get('maximum_attempts')!=1 or admission.get('retry') is not False
            or admission.get('activation') is not False or admission.get('merge_clearance') is not False):
        raise ValueError('Discovery fixed-family source/command admission differs')
    for row in source_rows.values(): hold(ROOT/row['path'],row)
    current_ref=source_rows[str(FAMILY/'CURRENT-ADMISSION.json')]
    raw,_=hold(ROOT/current_ref['path'],current_ref)
    current=parse(raw)
    if (current.get('schema')!='jamalt-discovery-current116126-source-admission-v1'
            or current.get('status')!='source_proposed_runtime_actual_qualifications_required'
            or current.get('current_source_epoch')!={'production_python_members':116,
                'permanent_python_members':126,'historical_source114_continuity_claimed':False}
            or current.get('activation') is not False or current.get('merge_clearance') is not False):
        raise ValueError('Current116126 source authority differs')
    raw,runtime_row=add(RUNTIME_INPUT[0],{'bytes':RUNTIME_INPUT[1],'sha256':RUNTIME_INPUT[2]})
    runtime=parse(raw)
    contracts=current['actual_qualification_contract']
    if (runtime.get('schema')!='jamalt-discovery-pair-root-qualification-input-v1'
            or runtime.get('status')!='root_selected_actual_prerequisites'
            or runtime.get('activation') is not False
            or runtime.get('source_admission_subject')!=str(FAMILY/'CURRENT-ADMISSION.json')
            or runtime.get('full_suite_execution_scope')!='byte_exact_mirror'
            or runtime.get('historical_queue_role_has_no_current_source_credit') is not True
            or set(runtime.get('qualifications',{}))!=set(contracts) or len(contracts)!=4):
        raise ValueError('Actual runtime qualification input differs')
    for role,reference in runtime['qualifications'].items():
        contract=contracts[role]
        if (set(reference)!={'path','bytes','sha256'}
                or reference!=contract['qualification_reference']):
            raise ValueError('Qualification differs from the literal fixed contract')
        raw,_=hold(ROOT/reference['path'],reference)
        qualification=parse(raw)
        if (qualification.get('schema')!=contract['schema']
                or qualification.get('status')!=contract['status']
                or qualification.get('original_cloud_records')!=contract['original_cloud_records']):
            raise ValueError('Original actual software qualification scope differs')
        for requirement in contract['required_equalities']:
            value=qualification
            for key in requirement['keys']: value=value[key]
            if value!=requirement['value']: raise ValueError('Actual qualification predicate differs')
    protocol_ref=source_rows[str(FAMILY/'FIXED-PROTOCOL.json')]
    raw,_=hold(ROOT/protocol_ref['path'],protocol_ref)
    protocol=parse(raw)
    source_records=protocol['source_rows']
    if (len(source_records)!=2 or protocol['duration_seconds']!=60 or protocol['maximum_renders']!=2
            or admission['limits']!=LIMITS or admission['duration_seconds']!=60
            or admission['maximum_renders']!=2 or admission['render_reserve_seconds']!=90
            or admission['original_assets']!=source_records or admission['wait_seconds']!=0
            or admission['supervisor_sets_cpu_threads']!={'MKL_NUM_THREADS':'2','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'}
            or admission['output_root']!=str(GUARD_PARENT) or admission['additional_outer_guard'] is not False
            or admission['argv']!=[str(ROOT/'.venv/bin/python'),str(FAMILY/'supervisor_candidate.py'),'--jam-alt-launcher']):
        raise ValueError('Original fixed pair/protocol/limits differ')
    def current_source():
        members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
        tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
        if (members!=freeze['production_members'] or len(members)!=116
                or tests!=freeze['permanent_test_members'] or len(tests)!=126):
            raise ValueError('Current source/test membership differs')
        for name in [*members,*tests]: hold(ROOT/name,source_rows[name])
        return {str(ROOT/name):source_rows[name]['sha256'] for name in members}
    expected_source=current_source()
    raw,_=add(folder/'result.json',{'bytes':args.guard_bytes,'sha256':args.guard_sha256})
    guard=parse(raw)
    if (guard.get('status') not in ('complete','failed') or guard.get('output_directory')!=str(folder)
            or guard.get('limits')!=LIMITS):
        raise ValueError('Not the original fixed terminal supervisor result')
    for key in ('stdout','stderr'):
        path=folder/(key+'.txt')
        if os.path.lexists(path):
            raw,row=add(path)
            if key+'_sha256' in guard and guard[key+'_sha256']!=row['sha256']:
                raise ValueError('Recorded producer stream digest differs')
        else:
            absent.append(str(path))
            if key+'_sha256' in guard: raise ValueError('Recorded producer stream is missing')
    if 'source_hashes_at_launch' in guard and guard['source_hashes_at_launch']!=expected_source:
        raise ValueError('Original source inventory differs')
    complete=guard['status']=='complete'
    if complete and (guard.get('returncode')!=0 or guard.get('source_inventory_unchanged') is not True
            or guard.get('source_hashes_at_launch')!=expected_source
            or any(key+'_sha256' not in guard for key in ('stdout','stderr'))):
        raise ValueError('Successful producer proof is incomplete')
    worker=folder/'worker'
    grant_path=folder/'launcher-grant.json'
    grant=None;grant_problem=None
    if os.path.lexists(grant_path):
        # Keep partial bytes even if a failed publication has malformed JSON.
        raw,row=hold(grant_path)
        name=grant_path.as_posix().lstrip('/');payload[name]=raw;rows[name]=row
        try:
            grant=parse(raw)
            execution=grant['execution'];extra=grant['jam_supervisor']
            if not isinstance(execution,dict): raise ValueError('Grant execution must be an object')
            if not isinstance(extra,dict): raise ValueError('Grant supervisor metadata must be an object')
            reference={key:row[key] for key in ('path','bytes','sha256')}
            source_paths=[str(ROOT/r['path_relative_to_project']) for r in source_records]
            expected_identities=[{'path':p,'size':r['bytes'],'sha256':r['sha256']} for p,r in zip(source_paths,source_records)]
            base=[str(ROOT/'.venv/bin/python'),str(FAMILY/'child_candidate.py')]
            if (grant.get('launch_schema_version')!='1.0'
                    or grant.get('paths')!=source_paths or grant.get('duration_seconds')!=60.
                    or grant.get('instructions') is not None or grant.get('output_root')!=str(worker)
                    or extra.get('policy_version')!='jam-alt-original-supervisor-grant-v1'
                    or extra.get('project_root')!=str(ROOT) or extra.get('command')!=base
                    or extra.get('source_hashes')!=expected_source
                    or execution.get('policy_version')!='supervised-automatic-mix-v1'
                    or execution.get('source_identities')!=expected_identities
                    or execution.get('memory_mib')!=3072 or execution.get('available_floor_mib')!=256
                    or execution.get('worker_root')!=str(worker)
                    or guard.get('supervisor_grant')!=reference
                    or guard.get('command')!=[*base,'--grant',str(grant_path),'--sha256',row['sha256']]):
                raise ValueError('Original grant/result/source/command association differs')
            start,deadline=execution['started_monotonic'],execution['deadline_monotonic']
            if (type(start) not in (int,float) or type(deadline) not in (int,float)
                    or not math.isfinite(start) or not math.isfinite(deadline) or deadline!=start+600.):
                raise ValueError('Original grant deadline differs')
        except (ValueError,KeyError,TypeError) as error:
            grant_problem=type(error).__name__+': '+str(error)
            grant=None
            if complete: raise
    else:
        absent.append(str(grant_path))
        if complete: raise ValueError('Successful original grant is missing')
        grant_problem='Original grant is absent; no worker tree will be opened.'
    summary=None;summary_problem=None
    def tree_snapshot():
        if grant is None or not os.path.lexists(worker): return None,[]
        directories=[];files=[];queue=[(worker,0)];entries=0
        while queue:
            directory,depth=queue.pop(0)
            if depth>10 or len(directories)>=128: raise ValueError('Owned tree depth/directory bound exceeded')
            directories.append((str(directory),parents(directory/'unused')))
            names=[]
            with os.scandir(directory) as scan:
                for entry in scan:
                    entries+=1
                    if entries>2000: raise ValueError('Owned tree entry bound exceeded')
                    path=Path(entry.path);s=path.lstat()
                    if stat.S_ISLNK(s.st_mode): raise ValueError('Alias in owned tree')
                    names.append((path.name,s.st_dev,s.st_ino,s.st_mode))
                    if stat.S_ISDIR(s.st_mode):
                        if path.name not in BLOCKED: queue.append((path,depth+1))
                    elif not stat.S_ISREG(s.st_mode) or s.st_nlink!=1:
                        raise ValueError('Unexpected owned leaf type')
                    elif path.name=='reference-admission.json':
                        # Contains publisher line-label bodies; identity/stat only.
                        pass
                    elif path.suffix=='.json' or path.name in ('stdout.txt','stderr.txt','error.txt'):
                        files.append(path)
            directories.append((str(directory)+'/members',tuple(sorted(names))))
        return directories,sorted(files)
    original_tree,initial_files=tree_snapshot()
    for path in initial_files: add(path)
    summary_path=worker/'summary.json'
    if grant is not None and os.path.lexists(summary_path):
        raw,_=add(summary_path)
        try:
            summary=parse(raw)
            if not isinstance(summary,dict) or summary.get('summary_path')!=str(summary_path):
                raise ValueError('Saved summary path differs from original grant output')
        except (ValueError,UnicodeError) as error:
            summary_problem=type(error).__name__+': '+str(error)[:500]
            summary=None
            if complete: raise
        if complete and summary.get('status')!='complete_technical_diagnostic':
            raise ValueError('Successful producer has no complete summary')
    else:
        if os.path.lexists(summary_path): note(summary_path,'not followed without valid original grant')
        else: absent.append(str(summary_path))
        if complete: raise ValueError('Successful summary absent')
    source_hashes={r['sha256'] for r in source_records}
    graph_edges=[];visited_nodes=0;index=0
    def follow(value,expected,origin):
        if not isinstance(value,str) or not value.startswith('/'):
            return
        path=Path(value)
        if '..' in path.parts: raise ValueError('Nonliteral graph path')
        if path.name=='reference-admission.json' or any(x in BLOCKED for x in path.parts):
            note(path,'annotation/model/source archive body excluded');return
        if path.suffix!='.json' and path.name not in ('stdout.txt','stderr.txt','error.txt'):
            note(path,'not allowed JSON or explicitly named text metadata');return
        if not (path.is_relative_to(worker) or path.parent==folder or path.is_relative_to(ROOT/'.runtime')):
            note(path,'outside confined runtime; no media/publisher/source body followed');return
        inside=path.is_relative_to(worker) or path in {folder/'result.json',grant_path,folder/'stdout.txt',folder/'stderr.txt'}
        if not inside and (not expected.get('sha256') or not HEX.fullmatch(expected['sha256'])
                or not any(JOB.fullmatch(x) for x in path.parts)):
            note(path,'external runtime reference lacks fixed job/map directory and original digest');return
        if not os.path.lexists(path):
            if str(path) not in absent: absent.append(str(path))
            return
        raw,row=add(path,expected)
        if not inside:
            body=parse(raw)
            if not isinstance(body,dict): raise ValueError('External metadata must be an object')
            source=body.get('source_sha256',body.get('source',{}).get('sha256') if isinstance(body.get('source'),dict) else None)
            if source not in source_hashes:
                raise ValueError('External metadata lacks original fixed-source association')
        graph_edges.append({'from':str(origin),'to':str(path),'declared_identity':expected})
        if len(graph_edges)>4000: raise ValueError('Reference edge bound exceeded')
    while index<len(graph):
        origin,body=graph[index];index+=1
        stack=[body]
        while stack:
            value=stack.pop();visited_nodes+=1
            if visited_nodes>500000: raise ValueError('JSON graph node bound exceeded')
            if isinstance(value,list): stack.extend(v for v in value if isinstance(v,(dict,list)))
            elif isinstance(value,dict):
                expected={k:value[k] for k in ('bytes','sha256') if k in value}
                if 'path' in value and expected: follow(value['path'],expected,origin)
                for key,hashkey in [('result_path','artifact_sha256'),('status_path','status_sha256'),
                        ('map_path','map_sha256'),('manifest_path',None),('automatic_manifest_path',None)]:
                    if key in value: follow(value[key],{'sha256':value[hashkey]} if hashkey in value else {},origin)
                if 'analysis_paths' in value:
                    for path in value['analysis_paths']: follow(path,{},origin)
                stack.extend(v for v in value.values() if isinstance(v,(dict,list)))
    graph_complete=not absent and grant_problem is None and not parse_failures and summary_problem is None
    manifest={'schema':'jamalt-discovery-fixed-tmp-pair-metadata-intake-v1','scope':'Collection-time metadata only; no natural quality, source-label or original execution proof reconstructed.',
        'producer_status':guard['status'],'producer_returncode':guard.get('returncode'),
        'producer_fields_unmodified':True,'producer_stream_digest_fields_present':{n:n+'_sha256' in guard for n in ('stdout','stderr')},
        'producer_postinventory_field_present':'source_inventory_unchanged' in guard,
        'summary_present':summary is not None,'summary_status':summary.get('status') if summary else None,
        'grant_association_problem':grant_problem,'summary_association_problem':summary_problem,
        'json_parse_failures_preserved_raw':parse_failures,'absent_metadata':absent,'excluded_references':list(excluded.values()),
        'reference_graph_has_no_missing_followed_leaves':graph_complete,'graph_edges':graph_edges,
        'publisher_reference_admission_body_excluded':True,'publisher_annotation_bodies_read':False,
        'media_or_model_asset_bodies_read':False,
        'worker_partial_scan':'Bounded owned JSON/explicit text only; unreferenced partials are forensic, not completed evidence.',
        'files':rows,'collected_leaf_count':len(payload),'collection_inputs':[r for _,r in held.values()],
        'fresh_source_scope':'Collection-time full594 source rows, current116/permanent126 membership, runtime input and four literal qualification JSONs retained before collection and terminally reproved. The queue10 role remains historical; fullsuite is byte-exact mirror scope. No complete runtime/model rehash or historical producer-field backfill.',
        'collection_source_freeze_reference':{'path':str(FREEZE[0]),'bytes':FREEZE[1],'sha256':FREEZE[2]},
        'collection_source_rows_checked':594,'runtime_qualification_input':runtime_row,
        'runtime_qualification_references':runtime['qualifications'],
        'collection_source_proof_attribution':'Collector preflight and terminal original-input reproof only, separate from producer postinventory and any root postflight.'}
    payload['MANIFEST.json']=encode(manifest)
    if sum(map(len,payload.values()))>TOTAL: raise ValueError('Archive payload exceeds64MiB')
    target=Path('/tmp')/('djai-jamalt-discovery-'+folder.name[8:]+'-metadata.zip')
    owner=None
    def prove():
        if parents(folder/'unused')!=original_folder or tree_snapshot()!=(original_tree,initial_files):
            raise ValueError('Original owned tree membership/ancestry changed')
        current_source()
        for name,(raw,row) in held.items():
            now,actual=read(Path(name))
            if now!=raw or encode(actual)!=encode(row): raise ValueError('Original collection input changed')
        for name in absent:
            if os.path.lexists(name): raise ValueError('Previously absent metadata appeared')
    try:
        ancestry=parents(target)
        with target.open('xb') as stream:
            s=os.fstat(stream.fileno());owner=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,ancestry)
            with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED) as archive:
                for name,raw in payload.items(): archive.writestr(name,raw)
            stream.flush();os.fsync(stream.fileno())
        raw,row=read(target,65*1024**2)
        if tuple(row['physical'][:4])!=owner[:4] or row['physical'][-1]!=ancestry:
            raise ValueError('Created ZIP owner changed')
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if archive.namelist()!=list(payload): raise ValueError('Archive member order/names differ')
            for info in archive.infolist():
                if info.flag_bits&1 or info.file_size!=len(payload[info.filename]) or archive.read(info)!=payload[info.filename]:
                    raise ValueError('Archive CRC/size/original payload differs')
        prove()
        final,finalrow=read(target,65*1024**2)
        if final!=raw or encode(finalrow)!=encode(row): raise ValueError('Original ZIP changed at terminal proof')
        print(encode({'status':'metadata_intake_complete_not_outcome_qualification','archive':row,
            'producer_status':guard['status'],'summary_status':summary.get('status') if summary else None,
            'metadata_leaves':len(rows),'elapsed_seconds':time.monotonic()-started}).decode(),flush=True)
    except BaseException:
        if owner is not None:
            try:
                actual=stamp(target)
                if actual[:4]==owner[:4] and actual[-1]==owner[-1]: target.unlink()
            except (OSError,ValueError): pass
        raise
    return 0


if __name__=='__main__': raise SystemExit(main())
