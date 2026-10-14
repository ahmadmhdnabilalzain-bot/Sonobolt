"""Root-only two original constructed mixtures; separation damage/leakage diagnostics, no vocal-absence decision."""
import argparse, base64, hashlib, io, json, os, stat, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path('/workspaces/djai-engine')
HERE=Path('/tmp/djai-constructed-separation-source-73e1bea75cf2457787f7890612cff9e9')
OUTPUT=Path('/tmp/djai-constructed-separation-73e1bea75cf2457787f7890612cff9e9')
CASES=('C3_equal_RMS_singing','C6_minus20dB_Arabic_speech')
SELF=Path('/tmp/dispatch_constructed_separation_once_73e1bea75cf2457787f7890612cff9e9.py')
FREEZE_BYTES=72338
FREEZE_SHA='b456f622f70fbeb30c6f1045f296a15a47d44683513493f51ddab48c9bd6b659'
MANIFEST_BYTES=2400
MANIFEST_SHA='6b3269b312eba464ab94368c543f1066a9c251a67877255c8286adf93de599ca'
ARCHIVE_BYTES=39234
ARCHIVE_SHA='93a1865d44e9ff5316d4dbd82e3cefe98cec00073586be1e5e4a5429e057469d'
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
    assert args.archive.is_absolute() and args.archive.parent==Path('/tmp')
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
        assert freeze['schema']=='constructed-separation-quality-source-v1'
        assert len(freeze['owned_files'])+len(freeze['external_files'])==312 and len(freeze['owned_files'])==5 and len(freeze['external_files'])==307
        assert freeze['candidate_root']==str(HERE) and freeze['output_root']==str(OUTPUT)
        rows=freeze['owned_files']+[{'path':'SOURCE-FREEZE.json','bytes':FREEZE_BYTES,'sha256':FREEZE_SHA}]
        assert len(rows)==6 and len({row['path'] for row in rows})==6
        assert z.namelist()==sorted(row['path'] for row in rows) and len(z.infolist())==6 and z.testzip() is None
        assert sum(row['bytes'] for row in rows)<=16*1024**2
        for row in rows:
            p=safe(HERE,row['path']);assert p.parent==HERE
            assert p.suffix in ('.py','.json','.md') or row['path']=='pytest.ini'
            info=z.getinfo(row['path']);assert not info.flag_bits&1 and info.file_size==row['bytes'] and 0<=row['bytes']<=16*1024**2
            body=z.read(info);assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
            payload[row['path']]=body
    assert (len(payload['COMMAND-MANIFEST.json']),hashlib.sha256(payload['COMMAND-MANIFEST.json']).hexdigest())==(MANIFEST_BYTES,MANIFEST_SHA)
    plan=json.loads(payload['COMMAND-MANIFEST.json'])
    assert plan['schema']=='constructed-separation-quality-command-v1' and tuple(plan['case_order'])==CASES
    assert plan['candidate_metadata_root']==str(HERE) and plan['attempt']=='73e1bea75cf2457787f7890612cff9e9' and plan['diagnostic_output_root']==str(OUTPUT)
    assert plan['production_activation'] is False and plan['natural_acceptance'] is False and plan['vocal_absence_certified'] is False
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert (plan['maximum_model_calls'],plan['maximum_separation_calls'],plan['maximum_voice_calls'],plan['renders'])==(4,2,2,0)
    assert plan['render_reserve_seconds']==90 and plan['minimum_worker_grants_seconds']=={'separation':25,'voice':5}
    assert plan['metadata_bounds']=={'leaf_bytes':16*1024**2,'members':40,'total_bytes':32*1024**2}
    for row in freeze['external_files']:
        path=safe(ROOT,row['path']);assert 0<=row['bytes']<=16*1024**2
        held[path]=hold(path,row['bytes'],row['sha256'])
    original_root=Path('/tmp/djai-residual-six-fc04eeee74b64617882a50dd8788725a')
    expected_inputs=[original_root/'RECIPES-SEALED.json',original_root/'RESULT.json',
        original_root/(CASES[0]+'.wav'),original_root/(CASES[1]+'.wav')]
    assert [Path(row['path']) for row in freeze['runtime_input_refs']]==expected_inputs
    for row in freeze['runtime_input_refs']:
        path=Path(row['path']);assert 0<row['bytes']<=16*1024**2
        held[path]=hold(path,row['bytes'],row['sha256'])
    guard=ROOT/'.runtime/run_guarded_check_tmp.py';assert held[guard][2:]==(GUARD_BYTES,GUARD_SHA)
    def originals():
        assert members(ROOT,'src/djai')==freeze['production_members'] and len(freeze['production_members'])==116
        assert members(ROOT,'tests')==freeze['permanent_test_members'] and len(freeze['permanent_test_members'])==126
        assert members(ROOT,'scripts')==freeze['script_members'] and len(freeze['script_members'])==53
        prove(held)
    originals()
    assert HERE.parent==OUTPUT.parent==Path('/tmp') and not os.path.lexists(HERE) and not os.path.lexists(OUTPUT)
    before=parents(HERE.parent);HERE.mkdir(exist_ok=False);owner=parents(HERE)
    generated={}
    for name,raw in payload.items():generated[safe(HERE,name)]=publish(safe(HERE,name),raw)
    expected_python=sorted(row['path'] for row in freeze['owned_files'] if row['path'].endswith('.py'))
    runroot=HERE/'execution';runroot.mkdir(exist_ok=False);runowner=parents(runroot)
    def final():
        assert parents(HERE)==owner and parents(HERE.parent)==before and parents(runroot)==runowner
        assert sorted(p.relative_to(HERE).as_posix() for p in HERE.rglob('*.py'))==expected_python
        originals();prove(generated)
    command=plan['guard_argv'];child=plan['child_argv']
    assert child==[str(ROOT/'.venv/bin/python'),'-B',str(HERE/'run_diagnostic.py')]
    assert command==[str(ROOT/'.venv/bin/python'),'-B',str(guard),'--minimum-launch-mib','1536','--',*child]
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
    environment.update(plan['environment'])
    assert environment['OMP_NUM_THREADS']==environment['MKL_NUM_THREADS']==environment['OPENBLAS_NUM_THREADS']=='2'
    assert environment['PYTHONPATH']==str(HERE)+':'+str(ROOT/'src') and environment['TMPDIR']=='/tmp/djai-guarded-temp'
    generated[runroot/'DISPATCH.json']=publish(runroot/'DISPATCH.json',encode({'schema':'constructed-separation-quality-dispatch-v1',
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
    post={'rows':312,'production_members':116,'permanent_members':126,'script_members':53,'errors':[]}
    generated[terminalpath]=publish(terminalpath,encode({'schema':'constructed-separation-quality-terminal-v1','status':'closed_guard_returned',
      'returncode':completed.returncode,'source_postflight':post,'qualification_claimed':False,'case_counts_not_inferred':True}),completion=True)
    try:
        final();print(json.dumps({'guard_returncode':completed.returncode,'candidate_root':str(HERE),'terminal_bytes':generated[terminalpath][2],'terminal_sha256':generated[terminalpath][3]}),flush=True);final()
    except BaseException as primary:
        try:
            if physical(terminalpath)==generated[terminalpath][0]:terminalpath.unlink()
        except BaseException as secondary:primary.add_note('Terminal original-owner cleanup also failed: '+repr(secondary))
        raise
    parent_lines=generated[runroot/'guard-parent-stdout.txt'][1].decode('utf-8',errors='strict').splitlines()
    assert len(parent_lines)==1
    result_path=Path(parent_lines[0])
    assert result_path.is_absolute() and result_path.name=='result.json'
    assert result_path.parent.parent==Path('/tmp/djai-guarded-verification')
    assert result_path.parent.name.startswith('guarded-') and len(result_path.parent.name)==40
    metadata={};observations=[];omissions=[];graph_dirs={}
    def retain_metadata(path,name):
        assert name not in metadata and len(metadata)<39
        proof=capture(path,16*1024**2)
        if path in generated:assert proof==generated[path], 'Previously captured original metadata owner changed.'
        else:generated[path]=proof
        metadata[name]=proof[1]
        observations.append({'archive_member':name,'original_reference':{'path':str(path),'bytes':proof[2],'sha256':proof[3]},'original_physical':proof[0]})
        assert sum(map(len,metadata.values()))<=32*1024**2
    retain_metadata(result_path,'guard/result.json');result=json.loads(metadata['guard/result.json'])
    assert result['output_directory']==str(result_path.parent) and result['command']==child and result['limits']==plan['limits']
    assert result.get('returncode',completed.returncode)==completed.returncode
    for leaf in ('stdout.txt','stderr.txt'):
        path=result_path.parent/leaf
        if os.path.lexists(path):retain_metadata(path,'guard/'+leaf)
        else:omissions.append({'path':str(path),'reason':'original_guard_did_not_publish_leaf'})
    if result.get('status')=='complete':
        assert completed.returncode==0 and result['source_inventory_unchanged'] is True
        for leaf in ('stdout.txt','stderr.txt'):assert hashlib.sha256(metadata['guard/'+leaf]).hexdigest()==result[leaf.split('.')[0]+'_sha256']
    fixed=[(OUTPUT/leaf,leaf) for leaf in ('INPUTS-SEALED.json','RESULT.json')]
    if os.path.lexists(OUTPUT):graph_dirs[OUTPUT]=parents(OUTPUT)
    for path,name in fixed:
        if os.path.lexists(path):retain_metadata(path,name)
        else:omissions.append({'path':str(path),'reason':'original_diagnostic_did_not_publish_leaf'})
    if 'RESULT.json' in metadata:
        value=json.loads(metadata['RESULT.json'])
        assert value['schema']=='constructed-separation-quality-result-v1'
        assert value['deadline_monotonic']==value['started_monotonic']+600 and value['analysis_deadline_monotonic']==value['started_monotonic']+510
        assert value['natural_acceptance'] is False and value['production_activation'] is False and value['vocal_absence_certified'] is False
        assert value['case_order']==list(CASES) and value['attempted_model_calls']<=4
        assert value['separation_calls']<=2 and value['residual_voice_calls']<=2 and value['render_calls']==0 and value['new_fixture_generation'] is False
        if value['status']=='complete_two_case_diagnostic_only':
            assert value['attempted_model_calls']==4 and value['completed_separations']==value['completed_residual_observations']==2 and len(value['cases'])==2
            assert [row['id'] for row in value['cases']]==list(CASES) and all(row['status']=='objective_separation_measured' and row['residual_observation_status']=='complete_diagnostic_only' for row in value['cases'])
            assert value['reference_metric_controls']['status']=='arithmetic_controls_passed' and value['final_full_source_model_input_reproof'] is True
            assert 'INPUTS-SEALED.json' in metadata
    allowed=('job.json','job-status.json','voice-activity.json','separation.json','worker-error.json','worker-progress.json','worker.log')
    for kind in [case+suffix for suffix in ('-separation','-residual') for case in CASES]:
        folder=OUTPUT/kind
        if not os.path.lexists(folder):continue
        graph_dirs[folder]=parents(folder)
        jobs=sorted(folder.glob('job-*'));assert len(jobs)<=1
        for job in jobs:
            assert job.parent==folder and len(job.name)==36 and all(c in '0123456789abcdef' for c in job.name[4:])
            graph_dirs[job]=parents(job)
            for leaf in allowed:
                path=job/leaf
                if os.path.lexists(path):retain_metadata(path,'workers/'+kind+'/'+job.name+'/'+leaf)
    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):retain_metadata(runroot/leaf,'operator/'+leaf)
    collection={'schema':'constructed-separation-quality-original-metadata-stream-v1','guard_status_as_recorded':result['status'],
      'guard_returncode_as_recorded':result.get('returncode'),'operator_returncode':completed.returncode,
      'original_records':observations,'original_omissions':omissions,'source_postflight':post,
      'source_freeze_reference':{'path':str(HERE/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
      'source_manifest_reference':{'path':str(HERE/'COMMAND-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
      'counts_not_inferred':True,'media_or_model_bodies_collected':False,'qualification_claimed':False}
    metadata['COLLECTION.json']=encode(collection)
    assert len(metadata)<=40 and sum(map(len,metadata.values()))<=32*1024**2
    def collection_final():
        final()
        for folder,ancestry in graph_dirs.items():assert parents(folder)==ancestry
    collection_final()
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,body in metadata.items():archive.writestr(name,body)
    packed=buffer.getvalue();assert len(packed)<=32*1024**2
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        assert archive.namelist()==list(metadata) and archive.testzip() is None
        assert all(archive.read(name)==body for name,body in metadata.items())
    digest=hashlib.sha256(packed).hexdigest();collection_final()
    print('CONSTRUCTED_SEPARATION_METADATA_BEGIN '+str(len(packed))+' '+digest,flush=True)
    encoded=base64.b64encode(packed).decode('ascii')
    for offset in range(0,len(encoded),65536):print(encoded[offset:offset+65536],flush=True)
    collection_final()
    print('CONSTRUCTED_SEPARATION_METADATA_END '+str(len(packed))+' '+digest,flush=True)
    return completed.returncode

if __name__=='__main__':raise SystemExit(main())
