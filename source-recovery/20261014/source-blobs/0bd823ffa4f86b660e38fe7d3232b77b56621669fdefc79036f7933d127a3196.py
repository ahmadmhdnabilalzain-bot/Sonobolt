"""Root-only private whole-bar5/6/7 RED controls; no canonical writes or target imports."""
import argparse, base64, hashlib, io, json, os, stat, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path('/workspaces/djai-engine')
HERE=Path('/tmp/djai-prepared-whole-bars-red-ef792f027e1b4d49aa0b3ce572f9a685')
SELF=Path('/tmp/dispatch_prepared_whole_bars_red_once_ef792f027e1b4d49aa0b3ce572f9a685.py')
FREEZE_BYTES=103399
FREEZE_SHA='a1f48b589e5ee78a4e91d0642da3776d2638e1d226a17e3aada7426954246b9d'
MANIFEST_BYTES=3665
MANIFEST_SHA='9fe75db14e5658d6b84adf68c0cc160e3cc6b356a24a5f9c648c11d2109afec1'
ARCHIVE_BYTES=199974
ARCHIVE_SHA='216eebaa221cc7a02377b323f6c5dedd40af9e495be3878995e46381802dc7b4'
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
    assert args.archive==Path('/tmp/prepared-whole-bars-red-source-ef792f027e1b4d49aa0b3ce572f9a685.zip')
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
        assert freeze['schema']=='prepared-whole-bar-range-red-source-freeze-v1'
        assert freeze['row_count']==357 and len(freeze['owned_files'])==43 and len(freeze['external_files'])==314
        assert len(freeze['production_members'])==116 and len(freeze['permanent_test_members'])==126
        assert len(freeze['prospective_production_members'])==128
        rows=[{'path':row['candidate_path'],'bytes':row['bytes'],'sha256':row['sha256']} for row in freeze['owned_files']]
        rows.append({'path':'SOURCE-FREEZE.json','bytes':FREEZE_BYTES,'sha256':FREEZE_SHA})
        rows.sort(key=lambda row:row['path'])
        assert len(rows)==44 and len({row['path'] for row in rows})==44
        expected_zip_names=['COMMAND-MANIFEST.json', 'CORE-COPY-DRAFT.json', 'INVENTORY-DELTA.json', 'METHOD.json', 'originals/authority.py.txt', 'originals/clock_plan.py.txt', 'originals/component_deck.py.txt', 'originals/controlled_sources.py.txt', 'originals/decision_authority.py.txt', 'originals/generated_intro.py.txt', 'originals/intro_contract.py.txt', 'originals/jobs.py.txt', 'originals/mix_controller.py.txt', 'originals/mix_execution.py.txt', 'originals/mix_job.py.txt', 'originals/prepared_entry.py.txt', 'originals/pyin_frontend.py.txt', 'originals/render_set.py.txt', 'originals/set_clock.py.txt', 'originals/tempo_clock.py.txt', 'originals/word_clock.py.txt', 'proposed/src/djai/jobs.py', 'proposed/src/djai/mix_controller.py', 'proposed/src/djai/mix_execution.py', 'proposed/src/djai/mix_job.py', 'proposed/src/djai/prepared_set/__init__.py', 'proposed/src/djai/prepared_set/authority.py', 'proposed/src/djai/prepared_set/clock_plan.py', 'proposed/src/djai/prepared_set/component_deck.py', 'proposed/src/djai/prepared_set/decision_authority.py', 'proposed/src/djai/prepared_set/generated_intro.py', 'proposed/src/djai/prepared_set/intro_contract.py', 'proposed/src/djai/prepared_set/prepared_entry.py', 'proposed/src/djai/prepared_set/render_set.py', 'proposed/src/djai/prepared_set/set_clock.py', 'proposed/src/djai/prepared_set/tempo_clock.py', 'proposed/src/djai/prepared_set/word_clock.py', 'pytest.ini', 'README.md', 'SOURCE-DELTA.json', 'SOURCE-FREEZE.json', 'tests/controlled_sources.py', 'tests/test_prepared_public_route.py', 'tests/test_whole_bar_range.py']
        assert set(expected_zip_names)=={row['path'] for row in rows} and len(expected_zip_names)==44
        assert z.namelist()==expected_zip_names and len(z.infolist())==44
        assert sum(row['bytes'] for row in rows)<=64*1024**2
        for row in rows:
            safe(HERE,row['path'])
            assert Path(row['path']).suffix in ('.py','.txt','.md','.json') or row['path']=='pytest.ini'
            info=z.getinfo(row['path']);assert not info.flag_bits&1 and info.file_size==row['bytes'] and 0<=row['bytes']<=16*1024**2
            body=z.read(info);assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
            payload[row['path']]=body
    assert (len(payload['COMMAND-MANIFEST.json']),hashlib.sha256(payload['COMMAND-MANIFEST.json']).hexdigest())==(MANIFEST_BYTES,MANIFEST_SHA)
    plan=json.loads(payload['COMMAND-MANIFEST.json'])
    assert plan['schema']=='prepared-whole-bar-range-red-command-v1' and plan['expected_count']==3
    assert plan['candidate_metadata_root']==str(HERE) and plan['canonical_activation'] is False and plan['natural_or_product_acceptance'] is False
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert plan['maximum_create_mix_calls']==3 and plan['positive_renders']==0 and plan['maximum_potential_renders']==3 and plan['source_count_per_call']==3 and plan['one_shared_context_seconds']==600
    assert plan['expected_cases']==[{'classname': 'tests.test_whole_bar_range', 'name': 'test_full_eight_bar_entry_supports_each_interior_whole_bar_blend[five-bars]'}, {'classname': 'tests.test_whole_bar_range', 'name': 'test_full_eight_bar_entry_supports_each_interior_whole_bar_blend[six-bars]'}, {'classname': 'tests.test_whole_bar_range', 'name': 'test_full_eight_bar_entry_supports_each_interior_whole_bar_blend[seven-bars]'}]
    assert plan['expected_red']=={'actual_result_error_message': 'Mix requires four or eight original full bars.', 'actual_result_error_type': 'ValueError', 'actual_result_status': 'failed', 'errors': 0, 'failed': 3, 'first_test_oracle': "assert out['result']['status']=='complete_TEST_set'", 'passed': 0, 'setup_import_timeout_failure_is_intended_red': False, 'skipped': 0}
    for row in freeze['external_files']:
        path=safe(ROOT,row['path']);assert 0<=row['bytes']<=16*1024**2
        held[path]=hold(path,row['bytes'],row['sha256'])
    guard=ROOT/'.runtime/run_guarded_check_tmp.py'
    assert held[guard][2:]==(GUARD_BYTES,GUARD_SHA)
    def originals():
        assert members(ROOT,'src/djai')==freeze['production_members'] and len(freeze['production_members'])==116
        assert members(ROOT,'tests')==freeze['permanent_test_members'] and len(freeze['permanent_test_members'])==126
        assert members(ROOT,'scripts')==freeze['script_members'] and len(freeze['script_members'])==53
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
    command=plan['guard_argv']
    child=plan['child_argv']
    assert command[:6]==[str(ROOT/'.venv/bin/python'),'-B',str(guard),'--minimum-launch-mib','1536','--'] and command[6:]==child
    assert child[:4]==[str(ROOT/'.venv/bin/python'),'-B','-m','pytest']
    assert child[4:]==['-q','-vv','-c',str(HERE/'pytest.ini'),'--rootdir='+str(HERE),str(HERE/'tests/test_whole_bar_range.py'),
        '--import-mode=importlib','-p','no:cacheprovider',
        '--basetemp=/tmp/djai-guarded-temp/whole-bars-'+plan['attempt'],
        '--junitxml=/tmp/djai-guarded-temp/whole-bars-'+plan['attempt']+'.xml']
    for arg in child:
        if arg.startswith(('--basetemp=','--junitxml=')):assert not os.path.lexists(arg.split('=',1)[1])
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
    environment.update(plan['environment'])
    assert environment['OMP_NUM_THREADS']==environment['MKL_NUM_THREADS']==environment['OPENBLAS_NUM_THREADS']=='2'
    generated[runroot/'DISPATCH.json']=publish(runroot/'DISPATCH.json',encode({'schema':'prepared-whole-bars-red-dispatch-v1',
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
    generated[terminalpath]=publish(terminalpath,encode({'schema':'prepared-whole-bars-red-terminal-v1','status':'closed_guard_returned',
        'returncode':completed.returncode,'source_postflight':{'rows':357,'production_members':116,'permanent_members':126,'script_members':53,'errors':[]},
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
    basetemp=Path(next(arg.split('=',1)[1] for arg in child if arg.startswith('--basetemp=')))
    # Only the declared reached bass observation files, never recursive media.
    bass=sorted(basetemp.rglob('bass-handoff-*.json')) if os.path.lexists(basetemp) else []
    assert len(bass)<=6
    for i,path in enumerate(bass):
        assert path.is_relative_to(basetemp)
        retain_metadata(path,'observations/bass-handoff-'+str(i)+'.json')
    # Only three original per-case refusal envelopes and reached finite PCM
    # observations. No media, model body or general dependency graph is read.
    observed=sorted(basetemp.rglob('WHOLE-BAR-OBSERVED.json')) if os.path.lexists(basetemp) else []
    assert len(observed)<=3
    observed_bars=set()
    for i,path in enumerate(observed):
        assert path.is_relative_to(basetemp)
        name='observations/whole-bar-observed-'+str(i)+'.json'
        retain_metadata(path,name)
        value=json.loads(metadata[name]);bars=value['mix_bars']
        assert type(bars) is int and bars in (5,6,7) and bars not in observed_bars
        observed_bars.add(bars)
        actual=value['result'];folder=Path(actual['output_directory'])
        assert folder.is_absolute() and folder.is_relative_to(basetemp)
        for leaf in ('result.json','request.json'):
            original=folder/leaf
            if os.path.lexists(original):retain_metadata(original,'case-'+str(bars)+'/'+leaf)
            else:omissions.append({'path':str(original),'reason':'original_case_did_not_publish_leaf'})
    reached=sorted(basetemp.rglob('WHOLE-BAR-PCM-CHECKS.json')) if os.path.lexists(basetemp) else []
    assert len(reached)<=3
    for i,path in enumerate(reached):
        assert path.is_relative_to(basetemp)
        retain_metadata(path,'observations/whole-bar-pcm-checks-'+str(i)+'.json')
    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):
        retain_metadata(runroot/leaf,'operator/'+leaf)
    collection={'schema':'prepared-whole-bars-red-original-metadata-stream-v1','guard_status_as_recorded':result['status'],
        'guard_returncode_as_recorded':result.get('returncode'),'operator_returncode':completed.returncode,
        'original_records':observations,'original_omissions':omissions,
        'source_postflight':{'rows':357,'production_members':116,'permanent_members':126,'script_members':53,'errors':[]},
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
    print('PREPARED_WHOLE_BARS_RED_METADATA_BEGIN '+str(len(packed))+' '+digest,flush=True)
    encoded=base64.b64encode(packed).decode('ascii')
    for offset in range(0,len(encoded),65536):print(encoded[offset:offset+65536],flush=True)
    # The receiver accepts no incomplete stream. Reprove all original metadata,
    # source and directory owners after streaming before the closing footer.
    final()
    print('PREPARED_WHOLE_BARS_RED_METADATA_END '+str(len(packed))+' '+digest,flush=True)
    return completed.returncode

if __name__=='__main__':raise SystemExit(main())
