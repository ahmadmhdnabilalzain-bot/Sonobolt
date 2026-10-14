"""One inactive complete-source exact pYIN worker experiment; unchanged original allowance."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path('/workspaces/djai-engine')
FOLDER = ROOT / 'development/pyin-exact-full-worker-candidate'


def parents(path):
    rows = []
    for p in [path, *path.parents]:
        s = p.lstat()
        if not stat.S_ISDIR(s.st_mode) or p.resolve(strict=True) != p:
            raise ValueError('Diagnostic parent alias or identity is unavailable.')
        rows.append([str(p), s.st_dev, s.st_ino, s.st_mode])
    return rows


def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def retain(path, wanted=None):
    path = Path(path); chain = parents(path.parent); first = path.lstat()
    if (not stat.S_ISREG(first.st_mode) or first.st_nlink != 1
            or path.resolve(strict=True) != path or first.st_size > 32*1024**2):
        raise ValueError('Diagnostic input is not a direct bounded original regular leaf.')
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(first): raise ValueError('Input descriptor changed.')
        body = stream.read(first.st_size+1)
        if stamp(os.fstat(stream.fileno())) != stamp(first): raise ValueError('Input descriptor changed while reading.')
    if stamp(path.lstat()) != stamp(first) or parents(path.parent) != chain:
        raise ValueError('Original input or ancestor changed during read.')
    identity = {'path':str(path),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
    if wanted is not None and identity != wanted: raise ValueError('Diagnostic input bytes differ from exact original.')
    return body, {'identity':identity,'physical':stamp(first),'parents':chain}


def reprove(rows):
    for row in rows:
        _, actual = retain(row['identity']['path'],row['identity'])
        if actual != row: raise ValueError('Original diagnostic expectation changed; no rebaseline.')


def main():
    cli = argparse.ArgumentParser(); cli.add_argument('--freeze-bytes',type=int,required=True)
    cli.add_argument('--freeze-sha256',required=True); args = cli.parse_args()
    if sys.platform != 'linux' or Path.cwd() != ROOT: raise ValueError('Use original Linux root runtime.')
    if not 0 < args.freeze_bytes <= 1024*1024: raise ValueError('Invalid source packet bound.')
    freeze_path = FOLDER/'SOURCE-FREEZE.json'
    body, proof = retain(freeze_path,{'path':str(freeze_path),'bytes':args.freeze_bytes,'sha256':args.freeze_sha256})
    freeze = json.loads(body); retained=[proof]; buffers={}
    if freeze['schema']!='pyin-exact-full-worker-source-freeze-v1' or freeze['status']!='held_source_only_unexecuted':
        raise ValueError('Unexpected diagnostic source packet.')
    for row in freeze['owned_files']+freeze['external_files']:
        path=ROOT/row['path']; held, proof=retain(path,{**row,'path':str(path)});retained.append(proof);buffers[row['path']]=held
    inputs=json.loads(buffers['development/pyin-exact-full-worker-candidate/INPUTS.json'])
    qualification = inputs['controls_qualification']
    if (not isinstance(qualification,dict) or set(qualification) != {'path','bytes','sha256'}
            or not isinstance(inputs['qualification_expected_schema'],str)
            or not isinstance(inputs['qualification_expected_status'],str)):
        raise ValueError('No independently qualified twelve-case GREEN admission; worker remains inactive.')
    qbody, qproof = retain(qualification['path'],qualification);retained.append(qproof)
    q = json.loads(qbody)
    if (q.get('schema') != inputs['qualification_expected_schema']
            or q.get('status') != inputs['qualification_expected_status']
            or q.get('counts') != {'passed':12,'failed':0,'errors':0,'skipped':0}):
        raise ValueError('Twelve-case exact recurrence qualification is not GREEN.')
    for key, qkey in (('qualified_kernel_reference','kernel_reference'),
            ('qualified_source_freeze_reference','source_freeze_reference'),
            ('qualified_control_manifest_reference','control_manifest_reference')):
        row=inputs[key]
        if q.get(qkey)!=row:raise ValueError('Qualified exact kernel/control source association differs.')
        _, proof=retain(ROOT/row['path'],{**row,'path':str(ROOT/row['path'])});retained.append(proof)
    if q.get('original_cloud_records')!=inputs['qualified_original_cloud_records']:
        raise ValueError('Qualified original GREEN records changed.')
    for row in inputs['qualified_original_cloud_records'].values():
        _, proof=retain(row['path'],row);retained.append(proof)
    kernel=inputs['exact_kernel_reference'];qualified=inputs['qualified_kernel_reference']
    if (kernel['bytes']!=qualified['bytes'] or kernel['sha256']!=qualified['sha256']
            or q.get('kernel_sha256')!=kernel['sha256']):
        raise ValueError('Private exact recurrence differs from independently qualified kernel.')
    _, kproof = retain(kernel['path'],kernel);retained.append(kproof)
    if inputs['selection'] != {'selection':'pyin','checkpoint_required':False} or inputs['parameters'] != {'method':'pyin'}:
        raise ValueError('Original pYIN selection changed.')
    if (inputs['allowance_seconds'] != 44.908077999250054 or inputs['memory_mib'] != 3072
            or inputs['available_floor_mib'] != 256): raise ValueError('Original worker grant changed.')
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT','PYTHONSTARTUP','PYTHONHOME'):
        if os.environ.get(key):raise ValueError('Unapproved runtime injection environment.')
    expected_path=[str(ROOT/'src'),str(FOLDER)]
    if os.environ.get('PYTHONPATH') != os.pathsep.join(expected_path):raise ValueError('Exact diagnostic source namespace required.')
    interpreter=inputs['interpreter_resolved']; resolved=Path(sys.executable).resolve(strict=True)
    if tuple(sys.version_info[:3])!=(3,11,13):raise ValueError('Unexpected original Python3.11.13 runtime.')
    if str(resolved)!=interpreter['path']: raise ValueError('Unexpected original interpreter target.')
    _, proof=retain(resolved);retained.append(proof)
    if proof['identity']['sha256']!=interpreter['sha256']:raise ValueError('Original interpreter changed.')
    interpreter_leaf=proof
    invoked=Path(sys.executable);node=invoked;aliases=[];seen=set()
    for _ in range(16):
        if str(node) in seen:raise ValueError('Interpreter alias cycle.')
        seen.add(str(node)); item=node.lstat()
        if not stat.S_ISLNK(item.st_mode):break
        chain=parents(node.parent); target=os.readlink(node)
        if stamp(node.lstat())!=stamp(item) or parents(node.parent)!=chain:raise ValueError('Interpreter alias changed during capture.')
        aliases.append({'path':str(node),'target':target,'physical':stamp(item),'parents':chain})
        node=Path(os.path.normpath(target if os.path.isabs(target) else str(node.parent/target)))
    else:raise ValueError('Interpreter alias depth exceeds16.')
    if node!=resolved or not stat.S_ISREG(node.lstat().st_mode):raise ValueError('Interpreter alias chain target mismatch.')
    interpreter_authority={'invoked_path':str(invoked),'resolved_path':str(resolved),'version_info':list(sys.version_info[:3]),'aliases':aliases,'leaf':interpreter_leaf}
    # Fresh invocation authority for immutable source/model bytes; no historical physical continuity claim.
    _, proof=retain(inputs['source']['path'],inputs['source']);retained.append(proof)
    installed_librosa_sources=[]
    for row in inputs['installed_librosa_sources']:
        _, proof=retain(row['path'],row);retained.append(proof);installed_librosa_sources.append(proof)
    root=Path(inputs['output_root']); original_parent=parents(root.parent)
    if os.path.lexists(root):raise ValueError('One-use diagnostic output already exists.')
    root.mkdir(mode=0o700)
    owner=root.lstat(); root_owner=[owner.st_dev,owner.st_ino,owner.st_mode]
    def prove_root():
        s=root.lstat()
        if ([s.st_dev,s.st_ino,s.st_mode]!=root_owner or not stat.S_ISDIR(s.st_mode)
                or root.resolve(strict=True)!=root or parents(root.parent)!=original_parent):
            raise ValueError('Original diagnostic directory reservation changed.')
    prove_root()
    path=root/'markers.jsonl'; fd=os.open(path,os.O_WRONLY|os.O_APPEND|os.O_CREAT|os.O_EXCL,0o600)
    s=os.fstat(fd); expected=[s.st_dev,s.st_ino,s.st_mode,s.st_nlink]
    authority={'fd':fd,'path':str(path),'owner':expected,'parents':parents(root),'interpreter':interpreter_authority,'installed_librosa_sources':installed_librosa_sources,'full_geometry':inputs['full_geometry']}
    os.environ['DJAI_PYIN_FULL_MARKER_AUTHORITY']=json.dumps(authority,sort_keys=True)
    def prove_markers():
        descriptor=os.fstat(fd); leaf=path.lstat()
        if ([leaf.st_dev,leaf.st_ino,leaf.st_mode,leaf.st_nlink]!=expected
                or [descriptor.st_dev,descriptor.st_ino,descriptor.st_mode,descriptor.st_nlink]!=expected
                or leaf.st_size!=descriptor.st_size or leaf.st_size>65536
                or path.resolve(strict=True)!=path or parents(path.parent)!=authority['parents']):
            raise ValueError('Original append marker publication changed.')
    try:
        from pyin_full_runtime.markers import mark, reprove_interpreter
        mark('diagnostic_entry', original_worker_allowance=inputs['allowance_seconds'])
        from pyin_full_runtime import jobs
        # Import/header/model metadata verification belongs to outer600; jobs retains its original inner start before source/header/code preflight.
        mark('diagnostic_ready_for_original_worker_timer')
        reprove(retained);prove_root();reprove_interpreter()
        result=jobs.run_worker(Path(inputs['source']['path']),root,
            module='pyin_full_runtime.pitch_worker',result_name='pitch.json',parameters=inputs['parameters'],
            timeout_seconds=inputs['allowance_seconds'],memory_mib=3072)
        # Separate outer transport proof of the already finished supervised publication.
        result_body,result_proof=retain(result['result_path']);retained.append(result_proof)
        status_path=Path(result['result_path']).parent/'job-status.json'
        status_body,status_proof=retain(status_path);retained.append(status_proof)
        status=json.loads(status_body)
        if (json.loads(result_body)!=result or result.get('status')!='complete'
                or result.get('source_sha256')!=inputs['source']['sha256']
                or not result.get('supervision',{}).get('cleanup_complete')
                or status.get('status')!='complete' or not status.get('cleanup_complete')
                or status.get('cleanup_state')!='verified_observed_identities'
                or status.get('result_sha256')!=result_proof['identity']['sha256']):
            raise ValueError('Complete original result/cleanup publication is not bound.')
        resources=result['resources']
        for key,bound in (('elapsed_seconds',inputs['allowance_seconds']),('peak_process_tree_rss_mib',3072)):
            value=resources[key]
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=bound:
                raise ValueError('Original completed worker resource limit is not satisfied.')
        execution=result['private_exact_recurrence']
        if (result['canonical_frames']!=inputs['full_geometry']['expected_canonical_frames']
                or len(result['windows'])!=28 or len(result['frames'])!=21656
                or execution['fastpath_calls']+execution['fallback_calls']!=execution['frontend_calls']
                or execution['frontend_calls']+execution['silent_core_count']!=28):
            raise ValueError('Complete original input and private dispatch accounting is not retained.')
        reprove(retained);prove_root();prove_markers();reprove_interpreter()
        print(json.dumps({'scope':'private fullinput engineering performance only, no naturalaccuracy/public/activation credit',
              'status':'worker_complete','result_path':result['result_path'],'markers_path':str(path),
              'original_worker_allowance_seconds':inputs['allowance_seconds'],'prediction_remedy':False}),flush=True)
    finally:
        try:prove_root();prove_markers();reprove_interpreter()
        finally:os.close(fd)


if __name__=='__main__':raise SystemExit(main())
