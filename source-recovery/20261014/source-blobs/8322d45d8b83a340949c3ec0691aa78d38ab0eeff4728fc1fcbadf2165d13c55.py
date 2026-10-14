"""One private connected-controller GREEN, genuine worker; metadata-only stream."""
import argparse, base64, hashlib, io, json, os, stat, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path('/workspaces/djai-engine')
HERE=Path('/tmp/djai-connected-prepared-green-bec4d7d8c9f24839bf6cb51b622b0991')
SELF=Path('/tmp/dispatch_connected_prepared_green_once_bec4d7d8c9f24839bf6cb51b622b0991.py')
FREEZE_BYTES=90576
FREEZE_SHA='4adf69b2d0eedc2f554834240b4a2cf97081a63ab37bcde96c7ecfe2d1dfc572'
MANIFEST_BYTES=4078
MANIFEST_SHA='e23b9d21a6081eb332569201bd8ed3c8d1e9af0a8029168d34ec27c744ff99d4'
ARCHIVE_BYTES=418290
ARCHIVE_SHA='ad8dc23af229ae771a7272a59d7ab30245f625889fa9fa967dc47a5a52926f36'
GUARD_BYTES=5784
GUARD_SHA='3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd'

def parents(path):
    result = []
    for node in [path, *path.parents]:
        item = node.lstat()
        assert stat.S_ISDIR(item.st_mode) and node.resolve(strict=True) == node
        result.append((str(node), item.st_dev, item.st_ino, item.st_mode))
    return result

def read(path, size, digest, *, decode=True):
    ancestry = parents(path.parent)
    first = path.lstat()
    assert stat.S_ISREG(first.st_mode) and first.st_nlink == 1
    assert path.resolve(strict=True) == path
    fields = lambda item: (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                           item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == fields(first)
        body = stream.read(size + 1)
        assert fields(os.fstat(stream.fileno())) == fields(first)
    assert fields(path.lstat()) == fields(first) and parents(path.parent) == ancestry
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    return json.loads(body) if decode else body

def physical(path):
    item = path.lstat()
    return (item.st_dev,item.st_ino,item.st_mode,item.st_nlink,
            item.st_size,item.st_mtime_ns,item.st_ctime_ns,parents(path.parent))

def fields(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def hold(path, size, digest):
    original = physical(path)
    raw = read(path, size, digest, decode=False)
    assert physical(path) == original
    return (original, raw, size, digest)

def capture(path, limit):
    """Hold a newly produced metadata leaf before its first body read."""
    original = physical(path)
    assert stat.S_ISREG(original[2]) and original[3] == 1 and original[4] <= limit
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == original[:-1]
        raw = stream.read(limit + 1)
        assert fields(os.fstat(stream.fileno())) == original[:-1]
    assert physical(path) == original and len(raw) == original[4]
    return (original, raw, len(raw), hashlib.sha256(raw).hexdigest())

def prove(held):
    for path, (original, raw, size, digest) in held.items():
        assert physical(path) == original
        assert read(path, size, digest, decode=False) == raw
        assert physical(path) == original

def publish(path, raw, *, completion=False):
    """Preserve copy failures; retract only an owned failed completion publication."""
    ancestry = parents(path.parent)
    first = None
    try:
        with path.open('xb') as stream:
            first = fields(os.fstat(stream.fileno()))
            assert stat.S_ISREG(first[2]) and first[3] == 1
            assert fields(path.lstat()) == first and parents(path.parent) == ancestry
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            last = fields(os.fstat(stream.fileno()))
            assert last[:4] == first[:4] and last[4] == len(raw)
            assert fields(path.lstat()) == last and parents(path.parent) == ancestry
        assert fields(path.lstat()) == last
        retained = hold(path, len(raw), hashlib.sha256(raw).hexdigest())
        assert retained[0][:-1] == last and retained[0][-1] == ancestry
        return retained
    except BaseException as primary:
        if completion and first is not None:
            try:
                if parents(path.parent) == ancestry and fields(path.lstat())[:4] == first[:4]:
                    path.unlink()
            except BaseException as secondary:
                primary.add_note('Completion original-owner cleanup also failed: '+repr(secondary))
        raise

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def members(base, prefix):
    return sorted(p.relative_to(base).as_posix() for p in (base/prefix).rglob('*.py'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-jobs-asserted',action='store_true',required=True)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--operator-bytes',type=int,required=True)
    parser.add_argument('--operator-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==SELF
    assert Path(sys.executable).resolve()==(ROOT/'.venv/bin/python').resolve(strict=True)
    assert args.archive==Path('/tmp/connected-prepared-green-source-bec4d7d8c9f24839bf6cb51b622b0991.zip')
    held={SELF:hold(SELF,args.operator_bytes,args.operator_sha256),args.archive:hold(args.archive,ARCHIVE_BYTES,ARCHIVE_SHA)}
    def safe(base,name):
        p=PurePosixPath(name)
        assert not p.is_absolute() and p.as_posix()==name and '..' not in p.parts and '\\' not in name
        return base/name
    payload={}
    with zipfile.ZipFile(io.BytesIO(held[args.archive][1])) as z:
        info=z.getinfo('SOURCE-FREEZE.json')
        assert not info.flag_bits&1 and info.file_size==FREEZE_BYTES
        raw=z.read(info);assert hashlib.sha256(raw).hexdigest()==FREEZE_SHA
        freeze=json.loads(raw)
        assert freeze['schema']=='connected-prepared-controller-green-source-freeze-v1'
        assert freeze['candidate_root']==str(HERE)
        assert len(freeze['candidate_files'])==135 and len(freeze['canonical_external_files'])==314
        assert len(freeze['canonical_production_members'])==116 and len(freeze['canonical_permanent_test_members'])==126
        assert len(freeze['candidate_production_members'])==129
        rows=list(freeze['candidate_files'])
        rows.append({'path':'SOURCE-FREEZE.json','bytes':FREEZE_BYTES,'sha256':FREEZE_SHA})
        assert len(rows)==136 and len({row['path'] for row in rows})==136
        assert len(z.infolist())==136 and len(set(z.namelist()))==136
        assert set(z.namelist())=={row['path'] for row in rows} and z.namelist()[-1]=='SOURCE-FREEZE.json'
        assert sum(row['bytes'] for row in rows)<=64*1024**2
        for row in rows:
            safe(HERE,row['path'])
            assert Path(row['path']).suffix in ('.py','.txt','.md','.json') or row['path']=='pytest.ini'
            info=z.getinfo(row['path']);assert not info.flag_bits&1 and info.file_size==row['bytes'] and 0<=row['bytes']<=16*1024**2
            body=z.read(info);assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
            payload[row['path']]=body
    assert (len(payload['COMMAND-MANIFEST.json']),hashlib.sha256(payload['COMMAND-MANIFEST.json']).hexdigest())==(MANIFEST_BYTES,MANIFEST_SHA)
    plan=json.loads(payload['COMMAND-MANIFEST.json'])
    assert plan['schema']=='connected-prepared-controller-green-command-v1' and plan['expected_count']==5
    assert plan['candidate_root']==str(HERE) and plan['canonical_activation'] is False and plan['natural_or_product_acceptance'] is False
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert plan['maximum_renders_this_color']==1 and plan['maximum_renders_RED_and_GREEN_combined']==2
    assert plan['duration_seconds']==75 and plan['source_count']==3
    assert plan['expected_cases']==[{'classname': 'tests.test_connected_prepared_controller', 'name': 'test_connected_controller_returns_original_prepared_test_result'}, {'classname': 'tests.test_private_test_status_contract', 'name': 'test_private_test_status_rejects_unqualified_real_receipt[missing-launch-authority]'}, {'classname': 'tests.test_private_test_status_contract', 'name': 'test_private_test_status_rejects_unqualified_real_receipt[natural-label]'}, {'classname': 'tests.test_private_test_status_contract', 'name': 'test_private_test_status_rejects_unqualified_real_receipt[production-promotion]'}, {'classname': 'tests.test_private_test_status_contract', 'name': 'test_private_test_status_rejects_unqualified_real_receipt[unqualified-launch]'}]
    for row in freeze['canonical_external_files']:
        path=safe(ROOT,row['path']);assert 0<=row['bytes']<=16*1024**2
        held[path]=hold(path,row['bytes'],row['sha256'])
    guard=ROOT/'.runtime/run_guarded_check_tmp.py'
    assert held[guard][2:]==(GUARD_BYTES,GUARD_SHA)
    def originals():
        assert members(ROOT,'src/djai')==freeze['canonical_production_members'] and len(freeze['canonical_production_members'])==116
        assert members(ROOT,'tests')==freeze['canonical_permanent_test_members'] and len(freeze['canonical_permanent_test_members'])==126
        assert members(ROOT,'scripts')==freeze['canonical_script_members'] and len(freeze['canonical_script_members'])==53
        prove(held)
    originals()
    assert HERE.parent==Path('/tmp') and not os.path.lexists(HERE)
    before=parents(HERE.parent);HERE.mkdir(exist_ok=False);owner=parents(HERE)
    generated={}
    for name,raw in payload.items():
        target=safe(HERE,name);target.parent.mkdir(parents=True,exist_ok=True)
        generated[target]=publish(target,raw)
    expected_tests=sorted(row['path'] for row in freeze['candidate_files'] if row['path'].startswith('tests/') and row['path'].endswith('.py'))
    runroot=HERE/'execution';runroot.mkdir(exist_ok=False);runowner=parents(runroot)
    def final():
        assert parents(HERE)==owner and parents(HERE.parent)==before and parents(runroot)==runowner
        assert members(HERE,'src/djai')==freeze['candidate_production_members']
        assert members(HERE,'tests')==expected_tests
        originals();prove(generated)
    command=plan['guard_argv']
    child=plan['child_argv']
    assert command[:6]==[str(ROOT/'.venv/bin/python'),'-B',str(guard),'--minimum-launch-mib','1536','--'] and command[6:]==child
    assert child[:4]==[str(ROOT/'.venv/bin/python'),'-B','-m','pytest']
    assert child[4:]==['-q','-vv','-c',str(HERE/'pytest.ini'),'--rootdir='+str(HERE),str(HERE/'tests/test_connected_prepared_controller.py'),str(HERE/'tests/test_private_test_status_contract.py'),
        '--import-mode=importlib','-p','no:cacheprovider',
        '--basetemp='+str(HERE/'pytest-temp'),'--junitxml='+str(HERE/'tests.xml')]
    for arg in child:
        if arg.startswith(('--basetemp=','--junitxml=')):assert not os.path.lexists(arg.split('=',1)[1])
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
    environment.update(plan['environment'])
    assert environment['OMP_NUM_THREADS']==environment['MKL_NUM_THREADS']==environment['OPENBLAS_NUM_THREADS']=='2'
    generated[runroot/'DISPATCH.json']=publish(runroot/'DISPATCH.json',encode({'schema':'connected-prepared-controller-green-dispatch-v1',
        'status':'prepared_before_guard','command':command,'limits':plan['limits'],'root_no_jobs_asserted':args.no_jobs_asserted,
        'source_freeze_reference':{'path':str(HERE/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
        'source_manifest_reference':{'path':str(HERE/'COMMAND-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
        'source_zip_reference':{'path':str(args.archive),'bytes':ARCHIVE_BYTES,'sha256':ARCHIVE_SHA},'qualification_claimed':False}))
    final()
    with (runroot/'guard-parent-stdout.txt').open('xb') as output,(runroot/'guard-parent-stderr.txt').open('xb') as error:
        oo=fields(os.fstat(output.fileno()));eo=fields(os.fstat(error.fileno()))
        assert oo==fields((runroot/'guard-parent-stdout.txt').lstat()) and eo==fields((runroot/'guard-parent-stderr.txt').lstat())
        final()
        completed=subprocess.run(command,cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,stdout=output,stderr=error)
        output.flush();error.flush();os.fsync(output.fileno());os.fsync(error.fileno())
        of=fields(os.fstat(output.fileno()));ef=fields(os.fstat(error.fileno()));assert of[:4]==oo[:4] and ef[:4]==eo[:4]
        for path,stamp in ((runroot/'guard-parent-stdout.txt',of),(runroot/'guard-parent-stderr.txt',ef)):
            proof=capture(path,4*1024**2);assert proof[0][:-1]==stamp;generated[path]=proof
        assert fields(os.fstat(output.fileno()))==of and fields(os.fstat(error.fileno()))==ef
    final()
    terminalpath=runroot/'TERMINAL.json'
    generated[terminalpath]=publish(terminalpath,encode({'schema':'connected-prepared-controller-green-terminal-v1','status':'closed_guard_returned',
        'returncode':completed.returncode,'source_postflight':{'canonical_external_rows':314,'candidate_rows':135,'canonical_production_members':116,'canonical_permanent_members':126,'canonical_script_members':53,'candidate_production_members':129,'errors':[]},
        'qualification_claimed':False,'case_counts_not_inferred':True}),completion=True)
    try:
        final();print(json.dumps({'guard_returncode':completed.returncode,'candidate_root':str(HERE),'terminal_bytes':generated[terminalpath][2],'terminal_sha256':generated[terminalpath][3]}),flush=True);final()
    except BaseException as primary:
        try:
            if physical(terminalpath)==generated[terminalpath][0]:terminalpath.unlink()
        except BaseException as secondary:primary.add_note('Terminal original-owner cleanup also failed: '+repr(secondary))
        raise
    # Retain original metadata before this SSH connection closes. No media or
    # package bodies enter the stream. Missing failed-producer leaves are noted.
    parent_lines=generated[runroot/'guard-parent-stdout.txt'][1].decode('utf-8',errors='strict').splitlines()
    assert len(parent_lines)==1
    result_path=Path(parent_lines[0])
    assert result_path.is_absolute() and result_path.name=='result.json'
    assert result_path.parent.parent==Path('/tmp/djai-guarded-verification')
    assert result_path.parent.name.startswith('guarded-') and len(result_path.parent.name)==40
    metadata={}
    observations=[]
    omissions=[]
    def retain_metadata(path,name):
        assert name not in metadata and len(metadata)<32
        proof=capture(path,4*1024**2)
        if path in generated:
            assert proof==generated[path], 'Previously captured original metadata owner changed.'
        else:
            generated[path]=proof
        metadata[name]=proof[1]
        observations.append({'archive_member':name,'original_reference':{'path':str(path),'bytes':proof[2],'sha256':proof[3]},
            'original_physical':proof[0]})
    retain_metadata(result_path,'guard/result.json')
    result=json.loads(metadata['guard/result.json'])
    assert result['output_directory']==str(result_path.parent) and result['command']==child and result['limits']==plan['limits']
    assert result.get('returncode',completed.returncode)==completed.returncode
    for leaf in ('stdout.txt','stderr.txt'):
        path=result_path.parent/leaf
        if os.path.lexists(path):retain_metadata(path,'guard/'+leaf)
        else:omissions.append({'path':str(path),'reason':'original_guard_did_not_publish_leaf'})
    if result.get('status')=='complete':
        assert completed.returncode==0 and result['source_inventory_unchanged'] is True
        for leaf in ('stdout.txt','stderr.txt'):
            assert hashlib.sha256(metadata['guard/'+leaf]).hexdigest()==result[leaf.split('.')[0]+'_sha256']
    junit=Path(next(arg.split('=',1)[1] for arg in child if arg.startswith('--junitxml=')))
    if os.path.lexists(junit):retain_metadata(junit,'tests.xml')
    else:omissions.append({'path':str(junit),'reason':'original_test_process_did_not_publish_junit'})
    # Fixed bounded metadata outputs only; no recursive media/model graph.
    for leaf in ('CONTROL.json','CONNECTED-OBSERVATION.json'):
        path=HERE/leaf
        if os.path.lexists(path):retain_metadata(path,'control/'+leaf)
        else:omissions.append({'path':str(path),'reason':'test_did_not_publish_leaf'})
    observation=metadata.get('control/CONNECTED-OBSERVATION.json')
    if observation is not None:
        observed=json.loads(observation)
        assert observed['schema']=='connected-prepared-controller-observation-v1'
        assert observed['natural_acceptance'] is False and observed['canonical_activation'] is False
        state=observed['controller_state'];job=Path(state['output_directory'])
        assert job.parent==HERE/'jobs' and job.name.startswith('ui-job-') and len(job.name)==39
        declared={'controller-result.json':state['manifest_path'],'cli-result.json':state['stdout_path'],
            'cli-error.log':state['stderr_path']}
        if state.get('worker_launch_path'):declared['worker-launch.json']=state['worker_launch_path']
        for leaf,path in declared.items():
            assert Path(path)==job/leaf
            if os.path.lexists(path):retain_metadata(Path(path),'controller/'+leaf)
            else:omissions.append({'path':path,'reason':'controller_did_not_publish_leaf'})
        if 'controller/worker-launch.json' in metadata:
            launch=json.loads(metadata['controller/worker-launch.json'])
            assert launch['execution']['supervisor_pid']==observed['parent_pid']
            assert len(launch['execution']['implementation']['source_inventory'])==129
            control_original=launch['private_prepared_control']['originals'][0]
            actual=generated[HERE/'CONTROL.json']
            assert (control_original['path'],control_original['bytes'],control_original['sha256'])==(str(HERE/'CONTROL.json'),actual[2],actual[3])
            assert encode(control_original['physical'])==encode(actual[0])
        raw_core=metadata.get('controller/cli-result.json')
        if raw_core:
            try:core=json.loads(raw_core)
            except (ValueError,UnicodeError):core=None
            if isinstance(core,dict) and isinstance(core.get('manifest_path'),str):
                manifest=Path(core['manifest_path'])
                assert manifest.parent.parent==job/'worker' and manifest.parent.name.startswith('mix-job-') and len(manifest.parent.name)==40
                assert manifest.name=='result.json'
                retain_metadata(manifest,'core/result.json')
                assert json.loads(metadata['core/result.json'])==core
                if isinstance(core.get('request_path'),str):
                    assert Path(core['request_path'])==manifest.parent/'request.json'
                    retain_metadata(Path(core['request_path']),'core/request.json')
                prepared=core.get('prepared_entry_policy',{})
                for key,name in (('manifest_reference','prepared-result.json'),('planning_reference','prepared-clock.json')):
                    row=prepared.get(key)
                    if isinstance(row,dict):
                        path=Path(row['path']);assert path.parent==manifest.parent/'prepared-entry' and path.suffix=='.json'
                        retain_metadata(path,'core/'+name)
                        assert (len(metadata['core/'+name]),hashlib.sha256(metadata['core/'+name]).hexdigest())==(row['bytes'],row['sha256'])
                row=prepared.get('rendered',{}).get('manifest_reference')
                if isinstance(row,dict):
                    path=Path(row['path']);assert path==manifest.parent/'prepared-entry/render.json'
                    retain_metadata(path,'core/prepared-render.json')
                    assert (len(metadata['core/prepared-render.json']),hashlib.sha256(metadata['core/prepared-render.json']).hexdigest())==(row['bytes'],row['sha256'])
    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):
        retain_metadata(runroot/leaf,'operator/'+leaf)
    collection={'schema':'connected-prepared-controller-green-original-metadata-stream-v1','guard_status_as_recorded':result['status'],
        'guard_returncode_as_recorded':result.get('returncode'),'operator_returncode':completed.returncode,
        'original_records':observations,'original_omissions':omissions,
        'source_postflight':{'canonical_external_rows':314,'candidate_rows':135,'canonical_production_members':116,'canonical_permanent_members':126,'canonical_script_members':53,'candidate_production_members':129,'errors':[]},
        'source_freeze_reference':{'path':str(HERE/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
        'source_manifest_reference':{'path':str(HERE/'COMMAND-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
        'counts_not_inferred':True,'media_or_model_bodies_collected':False,'qualification_claimed':False}
    metadata['COLLECTION.json']=encode(collection)
    assert sum(map(len,metadata.values()))<=16*1024**2
    final()
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,body in metadata.items():archive.writestr(name,body)
    packed=buffer.getvalue();assert len(packed)<=16*1024**2
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        assert archive.namelist()==list(metadata) and archive.testzip() is None
        assert all(archive.read(name)==body for name,body in metadata.items())
    digest=hashlib.sha256(packed).hexdigest()
    final()
    print('CONNECTED_PREPARED_GREEN_METADATA_BEGIN '+str(len(packed))+' '+digest,flush=True)
    encoded=base64.b64encode(packed).decode('ascii')
    for offset in range(0,len(encoded),65536):print(encoded[offset:offset+65536],flush=True)
    # The receiver accepts no incomplete stream. Reprove all original metadata,
    # source and directory owners after streaming before the closing footer.
    final()
    print('CONNECTED_PREPARED_GREEN_METADATA_END '+str(len(packed))+' '+digest,flush=True)
    return completed.returncode

if __name__=='__main__':raise SystemExit(main())
