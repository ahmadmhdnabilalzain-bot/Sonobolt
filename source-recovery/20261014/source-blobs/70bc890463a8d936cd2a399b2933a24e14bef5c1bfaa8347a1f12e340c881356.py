"""Root-only original variable-clock single waveform case; no canonical writes or target imports."""
import argparse, base64, hashlib, io, json, os, stat, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path('/workspaces/djai-engine')
HERE=Path('/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b')
SELF=Path('/tmp/dispatch_variable_connected_schema_once_3a90fe6a84f44ec8aa47b90e2777c02b.py')
FREEZE_BYTES=101495
FREEZE_SHA='abfaa9df0468cb7cdb589ce46f1d8dc2a6d60bea60225ac06c40c07d4c2e3cb5'
MANIFEST_BYTES=8654
MANIFEST_SHA='3dc45212b15c6633e22df48ee43e2ee7464f60925de84a76ff91c5a63c6cacc8'
ARCHIVE_BYTES=136101
ARCHIVE_SHA='7f59a07eaf70f705ee827cf891dfed8b028d172052face4f3c28db1bcfabcafc'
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
    assert args.archive==Path('/tmp/variable-connected-schema-source-3a90fe6a84f44ec8aa47b90e2777c02b.zip')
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
        assert freeze['schema']=='current-variable-clock-private-source-freeze-v1'
        assert freeze['row_count']==475 and len(freeze['owned_files'])==25 and len(freeze['external_files'])==450
        assert len(freeze['production_members'])==116 and len(freeze['permanent_test_members'])==126
        rows=[{'path':row['candidate_path'],'bytes':row['bytes'],'sha256':row['sha256']} for row in freeze['owned_files']]
        rows.append({'path':'SOURCE-FREEZE.json','bytes':FREEZE_BYTES,'sha256':FREEZE_SHA})
        rows.sort(key=lambda row:row['path'])
        assert len(rows)==26 and len({row['path'] for row in rows})==26
        expected_zip_names=['CONTROL-MANIFEST.json', 'NATIVE-BACKEND.json', 'README.md', 'REUSE-PINS.json', 'SOURCE-DELTA.json', 'SOURCE-ORIGIN.json', 'authority.py', 'backend.py', 'clock/CONTROL-MANIFEST.json', 'clock/coherent_grid.py', 'clock/local_clock.py', 'clock/test_coherent_grid.py', 'clock/word_projection.py', 'clock_authority.py', 'controller.py', 'grid_admission.py', 'native_admission.py', 'pipeline.py', 'publish_historical_models.py', 'pytest.ini', 'reuse.py', 'scheduled_backend.py', 'test_automatic_transport.py', 'test_public_route.py', 'worker.py', 'SOURCE-FREEZE.json']
        assert set(expected_zip_names)=={row['path'] for row in rows} and len(expected_zip_names)==26
        assert z.namelist()==expected_zip_names and len(z.infolist())==26
        assert sum(row['bytes'] for row in rows)<=64*1024**2
        for row in rows:
            safe(HERE,row['path'])
            assert Path(row['path']).suffix in ('.py','.txt','.md','.json') or row['path']=='pytest.ini'
            info=z.getinfo(row['path']);assert not info.flag_bits&1 and info.file_size==row['bytes'] and 0<=row['bytes']<=16*1024**2
            body=z.read(info);assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
            payload[row['path']]=body
    assert (len(payload['CONTROL-MANIFEST.json']),hashlib.sha256(payload['CONTROL-MANIFEST.json']).hexdigest())==(MANIFEST_BYTES,MANIFEST_SHA)
    plan=json.loads(payload['CONTROL-MANIFEST.json'])
    assert plan['schema']=='variable-connected-schema-eight-command-v1' and plan['expected_case_count']==8
    assert plan['candidate_metadata_root']==str(HERE) and plan['activation'] is False and plan['merge_clearance'] is False
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert plan['expected_failures']==[]
    assert plan['expected_cases']==[{'classname': 'test_public_route', 'name': 'test_retained_two_originals_shared_tempo_return_and_exact_audio'}, {'classname': 'test_automatic_transport', 'name': 'test_original_installed_closure_converts_without_replacing_native_authority'}, {'classname': 'test_automatic_transport', 'name': 'test_same_byte_leaf_replacement_is_refused_without_rebaseline'}, {'classname': 'test_automatic_transport', 'name': 'test_changed_content_digest_is_refused_even_with_current_physical_fields'}, {'classname': 'test_automatic_transport', 'name': 'test_real_parent_replacement_is_refused_without_adopting_new_ancestor'}, {'classname': 'test_automatic_transport', 'name': 'test_malformed_native_schema_and_ancestry_order_are_refused'}, {'classname': 'test_automatic_transport', 'name': 'test_canonical_closure_still_rejects_changed_installed_original'}, {'classname': 'test_automatic_transport', 'name': 'test_ordinary_private_authority_retains_existing_verification'}]
    for row in freeze['external_files']:
        path=safe(ROOT,row['path']);assert 0<=row['bytes']<=16*1024**2
        held[path]=hold(path,row['bytes'],row['sha256'])
    guard=ROOT/'.runtime/run_guarded_check_tmp.py'
    assert held[guard][2:]==(GUARD_BYTES,GUARD_SHA)
    def originals():
        assert members(ROOT,'src/djai')==freeze['production_members'] and len(freeze['production_members'])==116
        assert members(ROOT,'tests')==freeze['permanent_test_members'] and len(freeze['permanent_test_members'])==126
        prove(held)
    originals()
    assert HERE.parent==Path('/tmp') and not os.path.lexists(HERE)
    before=parents(HERE.parent);HERE.mkdir(exist_ok=False);owner=parents(HERE)
    generated={}
    for name,raw in payload.items():
        target=safe(HERE,name);target.parent.mkdir(parents=True,exist_ok=True)
        generated[target]=publish(target,raw)
    expected_python=sorted(row['candidate_path'] for row in freeze['owned_files'] if row['candidate_path'].endswith('.py'))
    runroot=HERE/'execution';runroot.mkdir(exist_ok=False);runowner=parents(runroot)
    def final():
        assert parents(HERE)==owner and parents(HERE.parent)==before and parents(runroot)==runowner
        assert sorted(p.relative_to(HERE).as_posix() for p in HERE.rglob('*.py'))==expected_python
        originals();prove(generated)
    command=plan['command']
    child=plan['child_command']
    assert command[:6]==[str(ROOT/'.venv/bin/python'),'-B',str(guard),'--minimum-launch-mib','1536','--'] and command[6:]==child
    assert child[:4]==[str(ROOT/'.venv/bin/python'),'-B','-m','pytest']
    assert child==['/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest', '-q', '-vv', '-c', '/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b/pytest.ini', '--rootdir=/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b', '/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b/test_public_route.py::test_retained_two_originals_shared_tempo_return_and_exact_audio', '/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b/test_automatic_transport.py::test_original_installed_closure_converts_without_replacing_native_authority', '/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b/test_automatic_transport.py::test_same_byte_leaf_replacement_is_refused_without_rebaseline', '/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b/test_automatic_transport.py::test_changed_content_digest_is_refused_even_with_current_physical_fields', '/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b/test_automatic_transport.py::test_real_parent_replacement_is_refused_without_adopting_new_ancestor', '/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b/test_automatic_transport.py::test_malformed_native_schema_and_ancestry_order_are_refused', '/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b/test_automatic_transport.py::test_canonical_closure_still_rejects_changed_installed_original', '/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b/test_automatic_transport.py::test_ordinary_private_authority_retains_existing_verification', '--import-mode=importlib', '-p', 'no:cacheprovider', '--basetemp=/tmp/djai-guarded-temp/variable-clock-3a90fe6a84f44ec8aa47b90e2777c02b', '--junitxml=/tmp/djai-guarded-temp/variable-clock-3a90fe6a84f44ec8aa47b90e2777c02b.xml']
    for arg in child:
        if arg.startswith(('--basetemp=','--junitxml=')):assert not os.path.lexists(arg.split('=',1)[1])
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
    environment.update(plan['environment'])
    assert environment['OMP_NUM_THREADS']==environment['MKL_NUM_THREADS']==environment['OPENBLAS_NUM_THREADS']=='2'
    generated[runroot/'DISPATCH.json']=publish(runroot/'DISPATCH.json',encode({'schema':'natural-variable-clock-dispatch-v1',
        'status':'prepared_before_guard','command':command,'limits':plan['limits'],'root_no_jobs_asserted':args.no_jobs_asserted,
        'source_freeze_reference':{'path':str(HERE/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
        'source_manifest_reference':{'path':str(HERE/'CONTROL-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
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
    generated[terminalpath]=publish(terminalpath,encode({'schema':'natural-variable-clock-terminal-v1','status':'closed_guard_returned',
        'returncode':completed.returncode,'source_postflight':{'rows':475,'production_members':116,'permanent_members':126,'exact_guard_script_references':2,'errors':[]},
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
        assert name not in metadata and len(metadata)<512
        proof=capture(path,16*1024**2)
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
    basetemp=Path(next(arg.split('=',1)[1] for arg in child if arg.startswith('--basetemp=')))
    # Reuse the earlier anchor-public collector's exact bounded case scope:
    # original JSON/text leaves only, <=500 leaves, <=16MiB each, no media/model.
    case_paths=sorted(path for path in basetemp.rglob('*')
        if path.is_file() and path.suffix in ('.json','.txt')) if os.path.lexists(basetemp) else []
    assert len(case_paths)<=500
    for path in case_paths:
        assert path.is_relative_to(basetemp)
        retain_metadata(path,'case/'+path.relative_to(basetemp).as_posix())
    # One exact controller stderr leaf, captured on this original connection.
    # This stays inside the original500 case-leaf and32MiB total bounds.
    controllers=[p for p in case_paths if p.name=='controller-result.json']
    assert len(controllers)<=1
    extra_case_logs=0
    for controller_path in controllers:
        state=json.loads(metadata['case/'+controller_path.relative_to(basetemp).as_posix()])
        job=controller_path.parent
        assert job.name.startswith('ui-job-') and len(job.name)==39 and job.parent.name=='outputs'
        assert job.parent.parent.parent==basetemp
        log=Path(state['stderr_path']);assert log==job/'cli-error.log'
        if os.path.lexists(log):
            assert len(case_paths)+extra_case_logs+1<=500
            retain_metadata(log,'case/'+log.relative_to(basetemp).as_posix());extra_case_logs+=1
        else:omissions.append({'path':str(log),'reason':'original_controller_did_not_publish_stderr'})
    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):
        retain_metadata(runroot/leaf,'operator/'+leaf)
    collection={'schema':'natural-variable-clock-original-metadata-stream-v1','guard_status_as_recorded':result['status'],
        'guard_returncode_as_recorded':result.get('returncode'),'operator_returncode':completed.returncode,
        'original_records':observations,'original_omissions':omissions,
        'source_postflight':{'rows':475,'production_members':116,'permanent_members':126,'exact_guard_script_references':2,'errors':[]},
        'source_freeze_reference':{'path':str(HERE/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
        'source_manifest_reference':{'path':str(HERE/'CONTROL-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
        'counts_not_inferred':True,'media_or_model_bodies_collected':False,'qualification_claimed':False}
    metadata['COLLECTION.json']=encode(collection)
    assert sum(map(len,metadata.values()))<=32*1024**2
    final()
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,body in metadata.items():archive.writestr(name,body)
    packed=buffer.getvalue();assert len(packed)<=32*1024**2
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        assert archive.namelist()==list(metadata) and archive.testzip() is None
        assert all(archive.read(name)==body for name,body in metadata.items())
    digest=hashlib.sha256(packed).hexdigest()
    final()
    print('NATURAL_VARIABLE_CLOCK_METADATA_BEGIN '+str(len(packed))+' '+digest,flush=True)
    encoded=base64.b64encode(packed).decode('ascii')
    for offset in range(0,len(encoded),65536):print(encoded[offset:offset+65536],flush=True)
    # The receiver accepts no incomplete stream. Reprove all original metadata,
    # source and directory owners after streaming before the closing footer.
    final()
    print('NATURAL_VARIABLE_CLOCK_METADATA_END '+str(len(packed))+' '+digest,flush=True)
    return completed.returncode

if __name__=='__main__':raise SystemExit(main())
