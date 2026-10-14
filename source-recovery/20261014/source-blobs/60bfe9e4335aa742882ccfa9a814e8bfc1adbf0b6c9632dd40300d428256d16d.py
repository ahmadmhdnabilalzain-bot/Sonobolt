"""Canonical full-input engineering run; one original deadline, no activation."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import time

ROOT=Path('/workspaces/djai-engine')
FOLDER=ROOT/'development/pyin-canonical-full-worker-candidate'
ALLOWANCE=44.908077999250054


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
    cli=argparse.ArgumentParser()
    cli.add_argument('--freeze-bytes',type=int,required=True)
    cli.add_argument('--freeze-sha256',required=True)
    args=cli.parse_args()
    if sys.platform!='linux' or Path.cwd()!=ROOT:raise ValueError('Use original Linux runtime/root.')
    if not 0<args.freeze_bytes<=1024**2:raise ValueError('Invalid packet bound.')
    # The ONE original allowance starts BEFORE the first source/code preflight
    # or cold canonical import. Canonical jobs receives only its remainder.
    started=time.monotonic();deadline=started+ALLOWANCE
    def check_deadline():
        if time.monotonic()>deadline:raise ValueError('Original full-worker allowance exhausted.')
    def load_reference(row,retained):
        path=Path(row['path']);path=path if path.is_absolute() else ROOT/path
        body,proof=retain(path,{**row,'path':str(path)});retained.append(proof)
        check_deadline();return body
    freeze_path=FOLDER/'SOURCE-FREEZE.json';retained=[]
    body=load_reference({'path':str(freeze_path),'bytes':args.freeze_bytes,'sha256':args.freeze_sha256},retained)
    freeze=json.loads(body)
    if (freeze.get('schema')!='pyin-canonical-full-worker-source-freeze-v1'
            or freeze.get('status')!='held_source_only_unexecuted'
            or freeze.get('activation') is not False or freeze.get('merge_clearance') is not False):
        raise ValueError('Root-final canonical source freeze is required.')
    code_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    test_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    if (len(code_members)!=116 or len(test_members)!=125
            or code_members!=freeze.get('production_source_members')
            or test_members!=freeze.get('permanent_test_members')):
        raise ValueError('Whole installed canonical116/permanent125 epoch differs.')
    rows=freeze['owned_files']+freeze['external_files'];seen=set();buffers={}
    for row in rows:
        name=row['path']
        if (Path(name).is_absolute() or '..' in Path(name).parts or '\\' in name or name in seen):
            raise ValueError('Source inventory must be unique repository-relative metadata/code.')
        seen.add(name);buffers[name]=load_reference(row,retained)
    required=set(code_members+test_members)|{str((FOLDER/'run_worker_once.py').relative_to(ROOT)),
        str((FOLDER/'INPUTS.json').relative_to(ROOT)),str((FOLDER/'METHOD.json').relative_to(ROOT))}
    if not required<=seen:raise ValueError('Source freeze omits canonical, test or driver authority.')
    inputs=json.loads(buffers['development/pyin-canonical-full-worker-candidate/INPUTS.json'])
    if (inputs['schema']!='pyin-canonical-full-worker-inputs-v1'
            or inputs['allowance_seconds']!=ALLOWANCE or inputs['memory_mib']!=3072
            or inputs['available_floor_mib']!=256 or inputs['minimum_launch_mib']!=1536
            or inputs['parameters']!={'method':'pyin'}
            or inputs['selection']!={'selection':'pyin','checkpoint_required':False}
            or inputs['activation'] is not False or inputs['merge_clearance'] is not False):
        raise ValueError('Original source, method or resource policy differs.')
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT','PYTHONSTARTUP','PYTHONHOME','PYTHONINSPECT'):
        if os.environ.get(key):raise ValueError('Runtime injection environment is not admitted.')
    if (os.environ.get('PYTHONPATH')!=str(ROOT/'src')
            or os.environ.get('PYTHONDONTWRITEBYTECODE')!='1'
            or os.environ.get('DJAI_PYIN_CANONICAL') is not None):
        raise ValueError('Exact canonical source-only runtime required; no private test namespace.')
    historical=json.loads(load_reference(inputs['historical_full176_qualification'],retained))
    private=json.loads(load_reference(inputs['private28_qualification'],retained))
    if (historical.get('schema')!='pyin-exact-full-worker176-actual-performance-qualified-v1'
            or historical.get('status')!='qualified_actual_complete_fullinput_worker_performance_only'
            or historical['outcome']['worker_status']!='complete'
            or historical['outcome']['outer_returncode']!=0
            or historical['coverage']['source_reference']!=inputs['source']
            or historical['source_freeze_reference']!=inputs['historical_full176_source_freeze']
            or historical['original_cloud_records']!=inputs['historical_full176_records']):
        raise ValueError('Historical full176 prerequisite association differs.')
    if (private.get('schema')!='pyin-production-private-twenty-eight-qualified-v1'
            or private.get('status')!='qualified_actual_private_twenty_eight_software_controls'
            or [private.get(k) for k in ('passed','failures','errors','skips')]!=[28,0,0,0]
            or private['source_freeze_reference']!=inputs['private28_source_freeze']
            or private['original_cloud_records']!=inputs['private28_records']):
        raise ValueError('Private28 source/controls prerequisite association differs.')
    for key in ('historical_full176_source_freeze','private28_source_freeze'):
        load_reference(inputs[key],retained)
    for key in ('historical_full176_records','private28_records'):
        for row in inputs[key].values():load_reference(row,retained)
    for row in inputs['canonical_implementation']:
        load_reference(row,retained)
    load_reference(inputs['source'],retained)
    for row in inputs['installed_librosa_sources']:load_reference(row,retained)
    interpreter=inputs['interpreter_resolved'];resolved=Path(sys.executable).resolve(strict=True)
    if (tuple(sys.version_info[:3])!=(3,11,13) or str(resolved)!=interpreter['path']):
        raise ValueError('Original interpreter release/target differs.')
    _,proof=retain(resolved);retained.append(proof)
    if proof['identity']['sha256']!=interpreter['sha256']:raise ValueError('Original interpreter changed.')
    node=Path(sys.executable);aliases=[];visited=set()
    for _ in range(16):
        if str(node) in visited:raise ValueError('Interpreter alias cycle.')
        visited.add(str(node));item=node.lstat()
        if not stat.S_ISLNK(item.st_mode):break
        chain=parents(node.parent);target=os.readlink(node)
        if stamp(node.lstat())!=stamp(item) or parents(node.parent)!=chain:
            raise ValueError('Interpreter alias changed while retaining original.')
        aliases.append((node,target,stamp(item),chain))
        node=Path(os.path.normpath(target if os.path.isabs(target) else str(node.parent/target)))
    else:raise ValueError('Interpreter alias depth exceeds16.')
    if node!=resolved:raise ValueError('Interpreter alias target differs.')
    def prove_runtime():
        for node,target,physical,chain in aliases:
            if (stamp(node.lstat())!=physical or os.readlink(node)!=target
                    or parents(node.parent)!=chain):raise ValueError('Original interpreter alias changed.')
        check_deadline()
    output=Path(inputs['output_root']);chain=parents(output.parent)
    if os.path.lexists(output):raise ValueError('One-use canonical output already exists.')
    output.mkdir(mode=0o700);owner=output.lstat();identity=(owner.st_dev,owner.st_ino,owner.st_mode)
    def prove_output():
        now=output.lstat()
        if ((now.st_dev,now.st_ino,now.st_mode)!=identity or not stat.S_ISDIR(now.st_mode)
                or output.resolve(strict=True)!=output or parents(output.parent)!=chain):
            raise ValueError('Original output reservation changed.')
    prove_output();prove_runtime();reprove(retained);check_deadline()
    # Genuine installed modules only. No clone, FunctionType construction,
    # installed-global patch or import-based replacement worker in this driver.
    from djai import jobs,pitch_worker,pyin_frontend,audio
    if any(Path(module.__file__).resolve(strict=True)!=ROOT/'src/djai'/(module.__name__.split('.')[-1]+'.py')
           for module in (jobs,pitch_worker,pyin_frontend,audio)):
        raise ValueError('Imported canonical worker/supervisor path differs.')
    # Fresh original runtime authority BEFORE source header/decode. These are
    # the actual canonical resolver's executables, not guessed system aliases.
    decoder_executables=[]
    for name in ('ffmpeg','ffprobe'):
        invoked=Path(audio.executable(name));resolved_tool=invoked.resolve(strict=True)
        _,proof=retain(resolved_tool);retained.append(proof)
        node=invoked;visited=set()
        for _ in range(16):
            if str(node) in visited:raise ValueError('Decoder runtime alias cycle.')
            visited.add(str(node));item=node.lstat()
            if not stat.S_ISLNK(item.st_mode):break
            alias_chain=parents(node.parent);target=os.readlink(node)
            if stamp(node.lstat())!=stamp(item) or parents(node.parent)!=alias_chain:
                raise ValueError('Decoder alias changed during original capture.')
            aliases.append((node,target,stamp(item),alias_chain))
            node=Path(os.path.normpath(target if os.path.isabs(target) else str(node.parent/target)))
        else:raise ValueError('Decoder alias depth exceeds16.')
        if node!=resolved_tool:raise ValueError('Decoder alias target differs.')
        decoder_executables.append({'name':name,'invoked_path':str(invoked),
            'resolved_identity':proof['identity']})
    original_installed=pyin_frontend.capture_implementation_sources()
    prove_runtime();prove_output();reprove(retained);check_deadline()
    remaining=deadline-time.monotonic()
    if remaining<1:raise ValueError('No original allowance remains before canonical worker launch.')
    result=jobs.run_worker(Path(inputs['source']['path']),output,module='djai.pitch_worker',
        result_name='pitch.json',parameters=inputs['parameters'],timeout_seconds=remaining,memory_mib=3072)
    check_deadline()
    result_path=Path(result['result_path']);result_body,result_proof=retain(result_path);retained.append(result_proof)
    status_path=result_path.parent/'job-status.json';status_body,status_proof=retain(status_path);retained.append(status_proof)
    status=json.loads(status_body)
    if (json.loads(result_body)!=result or result['status']!='complete'
            or result['source_sha256']!=inputs['source']['sha256']
            or result['supervision']['cleanup_complete'] is not True
            or status['status']!='complete' or status['cleanup_complete'] is not True
            or status['cleanup_state']!='verified_observed_identities'
            or status['limits']!={'timeout_seconds':remaining,'memory_mib':3072,
                'available_memory_floor_mib':256,'cleanup_seconds':5.}
            or status['result_sha256']!=retained[-2]['identity']['sha256']):
        raise ValueError('Complete genuine canonical worker/cleanup association differs.')
    request_body,request_proof=retain(result_path.parent/'job.json');retained.append(request_proof)
    request=json.loads(request_body)
    if (request!={**inputs['parameters'],'source':inputs['source']['path'],
            'source_sha256':inputs['source']['sha256'],'destination':str(result_path.parent)}
            or result['supervision']['request_sha256']!=request_proof['identity']['sha256']
            or status['request_sha256']!=request_proof['identity']['sha256']):
        raise ValueError('Original source/method request changed.')
    g=inputs['full_geometry'];execution=result['recurrence_execution']
    if (result['canonical_frames']!=g['expected_canonical_frames'] or result['duration_seconds']!=g['canonical_duration_seconds']
            or result['canonical_sha256']!=inputs['canonical_sha256_expected_from_full176']
            or execution['backend']!='exact_floor_viterbi' or execution['fallback_calls']!=0
            or execution['fastpath_calls']+execution['fallback_calls']!=execution['frontend_calls']
            or execution['frontend_calls']+execution['silent_core_count']!=g['expected_core_windows']
            or execution['implementation_sources']!=original_installed):
        raise ValueError('Full original decode/recurrence coverage differs.')
    pitch_worker.verify_complete_geometry(result,g['expected_canonical_frames'],32000,1,8)
    if (len(result['windows'])!=28 or len(result['frames'])!=21656
            or result['configuration']['profile']!='general' or result['configuration']['core_seconds']!=8
            or result['configuration']['hop_seconds']!=.01 or result['configuration']['context_seconds']!=.5
            or not isinstance(result['modulation'],dict) or not isinstance(result['pitch_distribution'],dict)):
        raise ValueError('Full original timeline/modulation/distribution is incomplete.')
    from djai.cache import fingerprint
    if fingerprint(result['configuration'])!=result['implementation_fingerprint']:
        raise ValueError('Full implementation configuration/fingerprint differs.')
    for key,bound in [('elapsed_seconds',remaining),('peak_process_tree_rss_mib',3072)]:
        value=result['resources'][key]
        if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=bound:
            raise ValueError('Canonical original resource bound exceeded.')
    def final_proof():
        prove_runtime();prove_output();reprove(retained)
        if (code_members!=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
                or test_members!=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))):
            raise ValueError('Whole current membership changed.')
        pyin_frontend.verify_implementation_sources(original_installed);check_deadline()
    final_proof()
    print(json.dumps({'schema':'pyin-canonical-full-worker-terminal-v1','status':'canonical_worker_complete',
        'result_path':str(result_path),'original_allowance_seconds':ALLOWANCE,'started_monotonic':started,
        'deadline_monotonic':deadline,'canonical_job_remaining_allowance_seconds':remaining,
        'total_elapsed_seconds':time.monotonic()-started,'core_windows':28,'emitted_rows':21656,
        'frontend_calls':execution['frontend_calls'],'silent_core_count':execution['silent_core_count'],
        'fastpath_calls':execution['fastpath_calls'],'fallback_calls':execution['fallback_calls'],
        'decoder_executables':decoder_executables,
        'activation':False,'merge_clearance':False,'natural_pitch_accuracy_verified':False}),flush=True)
    final_proof()


if __name__=='__main__':raise SystemExit(main())
