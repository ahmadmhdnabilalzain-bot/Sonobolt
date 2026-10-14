"""Actual controller CLI -> separate worker controls; no pytest supervisor grant."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import ModuleType

import pytest

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
ORIGINAL=ROOT/'development/generated-intro-nonzero-entry-candidate/test_nonzero_entry.py'
ORIGINAL_PIN=(21071,'42c85658b6e06a6dfcf0077e636623e7f18a0d575c8ba6a613621836d7e62814')


def raw(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def ref(path):
    path=Path(path).resolve();data=path.read_bytes()
    return {'path':str(path),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def save(path,value):
    with path.open('xb') as f:f.write(raw(value))
    return ref(path)


@pytest.fixture(scope='module',autouse=True)
def epoch():
    import stat
    def original_stamp(path):
        s=path.lstat()
        assert path.resolve()==path and not path.is_symlink()
        assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
        parents=[]
        for parent in path.parents:
            p=parent.lstat()
            assert parent.resolve()==parent and not parent.is_symlink() and stat.S_ISDIR(p.st_mode)
            parents.append((str(parent),p.st_dev,p.st_ino,p.st_mode))
        return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))
    origin_path=HERE/'CURRENT-SOURCE-ORIGIN.json'
    origin_physical=original_stamp(origin_path);origin_body=origin_path.read_bytes()
    assert original_stamp(origin_path)==origin_physical
    origin=json.loads(origin_body)
    assert origin['schema']=='adjacent-current-source-origin-v1'
    assert origin['status']=='admitted_current_source_only' and origin['production_activation'] is False
    files=origin['files'];assert type(files) is list
    rows={};retained={}
    for row in files:
        assert type(row) is dict and set(row)=={'path','bytes','sha256'}
        spelling=row['path'];assert type(spelling) is str and spelling
        relative=Path(spelling)
        assert not relative.is_absolute() and not relative.drive and '..' not in relative.parts
        assert relative.as_posix()==spelling and spelling not in rows
        path=ROOT/relative;physical=original_stamp(path);body=path.read_bytes()
        assert type(row['bytes']) is int and len(body)==row['bytes']
        assert hashlib.sha256(body).hexdigest()==row['sha256'] and original_stamp(path)==physical
        rows[spelling]=row;retained[path]=(body,physical)
    members=sorted((ROOT/'src/djai').rglob('*.py'))
    tests=sorted((ROOT/'tests').rglob('*.py'))
    source_names=[p.relative_to(ROOT).as_posix() for p in members]
    test_names=[p.relative_to(ROOT).as_posix() for p in tests]
    assert len(members)==128 and source_names==origin['production_source_members']
    assert len(tests)==127 and test_names==origin['permanent_test_members']
    assert set(source_names+test_names+[Path(__file__).relative_to(ROOT).as_posix()])<=set(rows)
    historical=origin['historical_origin_reference']
    assert historical==rows[(HERE/'SOURCE-ORIGIN.json').relative_to(ROOT).as_posix()]
    before={p:p.read_bytes() for p in members}
    own={p:p.read_bytes() for p in HERE.rglob('*') if p.is_file()}
    for path,(body,physical) in retained.items():
        assert path.read_bytes()==body and original_stamp(path)==physical
    assert origin_path.read_bytes()==origin_body and original_stamp(origin_path)==origin_physical
    try:yield
    finally:
        assert sorted((ROOT/'src/djai').rglob('*.py'))==members and len(members)==128
        assert sorted((ROOT/'tests').rglob('*.py'))==tests and len(tests)==127
        for path,(body,physical) in retained.items():
            assert path.read_bytes()==body and original_stamp(path)==physical
        assert origin_path.read_bytes()==origin_body and original_stamp(origin_path)==origin_physical
        assert all(p.read_bytes()==b for p,b in before.items())
        assert all(p.read_bytes()==b for p,b in own.items())


@pytest.fixture(scope='module')
def sources(tmp_path_factory,epoch):
    code=ORIGINAL.read_bytes();assert (len(code),hashlib.sha256(code).hexdigest())==ORIGINAL_PIN
    name='_adjacent_set_subprocess_owned_source_fixture';assert name not in sys.modules
    module=ModuleType(name);module.__file__=str(ORIGINAL);sys.modules[name]=module
    try:
        exec(compile(code,str(ORIGINAL),'exec'),module.__dict__)
        folder=tmp_path_factory.mktemp('adjacent-set-subprocess-owned')
        rows=[module.make_source(folder,'first',90,8300),module.make_source(folder,'middle',92,34513),module.make_source(folder,'last',94,12300)]
        original=raw(rows)
        yield rows
        assert raw(rows)==original and ORIGINAL.read_bytes()==code
    finally:
        sys.modules.pop(name,None)


def setup(items,folder,*,render=True,pause=False,final_pause=False):
    descriptor={'schema':'adjacent-set-subprocess-owned-TEST-control-v1','purpose':'independently_composed_TEST_only',
        'optional_discovery':'explicitly_unavailable_TEST_only','render_control':render,
        'pause_parent_admission':pause,'pause_final_publication':final_pause,'items':[{k:deepcopy(i[k]) for k in ('source','bpm','beats','separation_reference')} for i in items],
        'qualification_policy_reference':ref(ROOT/'development/generated-intro-audio-tests/qualification-policy.json'),
        'clock_policy_reference':ref(ROOT/'development/generated-intro-audio-tests/clock-policy.json'),
        'dj_policy_reference':ref(ROOT/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json'),
        'backend_reference':{**ref('/usr/bin/rubberband'),'version':'3.1.2','capability':'rubberband_offline_timemap',
            'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
            'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'}}
    d=save(folder/'TEST-control.json',descriptor)
    output=folder/'jobs';output.mkdir()
    request={'schema':'adjacent-set-subprocess-controller-request-v1','paths':[i['source']['path'] for i in items],
        'duration_seconds':75.,'instructions':None,'output_root':str(output),
        'test_reference':d,'cancel_path':str(folder/'cancel-request')}
    r=save(folder/'request.json',request)
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src'),OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
    out=(folder/'controller-stdout.json').open('wb');err=(folder/'controller-stderr.txt').open('wb')
    process=subprocess.Popen([sys.executable,'-B',str(HERE/'controller.py'),'--request',r['path'],'--sha256',r['sha256']],
        cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err)
    return process,out,err,output,request


def close(process,out,err,folder):
    try:
        code=process.wait(timeout=580)
    finally:
        if process.poll() is None:
            (folder/'cancel-request').touch()
            try:process.wait(timeout=20)
            except subprocess.TimeoutExpired:process.kill();process.wait()
        out.close();err.close()
    value=json.loads((folder/'controller-stdout.json').read_bytes())
    return code,value


def await_state(output,process,predicate):
    deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        paths=list(output.glob('ui-job-*/controller-result.json'))
        if paths:
            try:
                value=json.loads(paths[0].read_bytes())
                if predicate(value):return paths[0],value
            except (OSError,json.JSONDecodeError):pass
        assert process.poll() is None,'Controller exited before reached boundary'
        time.sleep(.05)
    raise AssertionError('Real controller did not reach the bounded TEST boundary')


def test_real_separate_controller_worker_persists_unknown_without_playable_output(sources,tmp_path):
    process,out,err,output,_=setup(sources,tmp_path,render=False)
    code,value=close(process,out,err,tmp_path)
    assert code==2 and value['status']=='unsupported' and value['production_activation'] is False
    envelope=value['worker_envelope'];core=envelope['core_result'];state=value['controller_state']
    assert state['cleanup_complete'] is True and state['cleanup_state']=='verified'
    assert len(core['map_references'])==len(core['automatic_closures'])==3
    assert json.loads(Path(core['manifest_path']).read_bytes())==core
    assert envelope['execution']['supervisor_pid']==process.pid!=os.getpid()
    assert envelope['execution']['worker_pid'] not in (process.pid,os.getpid())
    assert envelope['optional_inference_scope']=='unavailable_TEST_only'
    assert not list(output.rglob('mix.wav'))


def test_real_transport_carries_one_original_grant_and_nonzero_test_pcm(sources,tmp_path):
    import soundfile as sf
    process,out,err,output,request=setup(sources,tmp_path)
    code,value=close(process,out,err,tmp_path)
    assert code==0 and value['status']=='complete_TEST_set'
    envelope=value['worker_envelope'];core=envelope['core_result'];state=value['controller_state']
    launch=json.loads(Path(state['worker_launch_path']).read_bytes());execution=envelope['execution']
    for key in ('started_monotonic','deadline_monotonic','supervisor_pid','supervisor_birth'):
        assert execution[key]==launch['execution'][key]
    assert execution['deadline_monotonic']==execution['started_monotonic']+600.
    assert execution['supervisor_pid']==process.pid!=os.getpid()
    assert execution['worker_pid'] not in (process.pid,os.getpid()) and execution['worker_birth']>0
    assert launch['paths']==request['paths'] and launch['duration_seconds']==75.
    inventory=launch['execution']['implementation']['source_inventory'];assert len(inventory)==128
    assert sorted(r['path'] for r in inventory)==sorted(str(p.resolve()) for p in (ROOT/'src/djai').rglob('*.py'))
    for row in inventory:assert ref(row['path'])['sha256']==ref(row['archive_path'])['sha256']==row['sha256']
    assert state['cleanup_complete'] is True and core['automatic_eligibility']=='unsupported'
    assert json.loads(Path(core['manifest_path']).read_bytes())==core
    clock=json.loads(Path(core['planning_reference']['path']).read_bytes());render=core['rendered']
    assert clock['target_frames']==75*44100 and [e['common_bpm'] for e in clock['transitions']]==[91,93]
    assert clock['ordered_track_ids']==clock['input_track_ids'] and len(clock['ordered_track_ids'])==3
    originals=[e for e in clock['prepared_events'] if e['asset_kind']=='original']
    assert len(originals)==3 and originals[1]['original_source_start_frame']==sources[1]['beats'][8]
    assert [r['phase'] for r in originals[1]['phase_regions']]==['return','native_body','approach','locked_exit']
    assert all(r['output_start_frame']<r['output_end_frame'] for r in originals[1]['phase_regions'])
    assets=[json.loads(Path(r['path']).read_bytes()) for r in render['asset_references']]
    assert [r['channels'] for r in assets]==[2,6,2,6,2]
    header=sf.info(render['path']);assert (header.frames,header.samplerate,header.channels,header.subtype)==(75*44100,44100,2,'FLOAT')
    assert ref(render['path'])['sha256']==render['sha256'] and len(list(output.rglob('mix.wav')))==1


def test_cancel_terminates_actual_worker_before_acceptance(sources,tmp_path):
    import psutil
    process,out,err,output,_=setup(sources,tmp_path,render=False)
    _,state=await_state(output,process,lambda s:s['cleanup_state']=='active')
    worker_launch=json.loads(Path(state['worker_launch_path']).read_bytes())
    assert worker_launch['execution']['supervisor_pid']==process.pid!=os.getpid()
    children=psutil.Process(process.pid).children(recursive=False)
    actual=[p for p in children if str(HERE/'worker.py') in p.cmdline() and '--launch' in p.cmdline()
            and str(Path(state['worker_launch_path'])) in p.cmdline()]
    assert len(actual)==1
    worker_pid=actual[0].pid;worker_birth=actual[0].create_time()
    assert worker_pid not in (process.pid,os.getpid())
    (tmp_path/'cancel-request').touch()
    code,value=close(process,out,err,tmp_path)
    assert code==1 and value['status']=='cancelled' and value['accepted_render'] is None
    assert value['controller_state']['cleanup_complete'] is True
    assert not list(output.rglob('mix.wav'))
    assert not psutil.pid_exists(process.pid)
    try:assert psutil.Process(worker_pid).create_time()!=worker_birth
    except psutil.NoSuchProcess:pass


@pytest.mark.parametrize('kind',['canonical_map','replaced_output','controller_request'])
def test_parent_admission_rejects_late_changes_and_retracts_only_owned_output(sources,tmp_path,kind):
    process,out,err,output,request=setup(sources,tmp_path,pause=kind!='controller_request',final_pause=kind=='controller_request')
    stage='awaiting_explicit_TEST_final_publication_release' if kind=='controller_request' else 'awaiting_explicit_TEST_admission_release'
    path,state=await_state(output,process,lambda s:s['stage']==stage)
    worker=Path(state['output_directory'])/'worker'
    envelope=json.loads((worker/'transport-result.json').read_bytes());core=envelope['core_result'];wave=Path(core['rendered']['path'])
    assert wave.exists() and json.loads(Path(core['manifest_path']).read_bytes())==core
    assert envelope['execution']['supervisor_pid']==process.pid and envelope['execution']['worker_pid']!=process.pid
    replacement=None
    if kind=='canonical_map':Path(core['map_references'][0]['path']).write_bytes(b'{}')
    elif kind=='controller_request':
        assert (path.parent/'public-result.json').is_file()
        original=json.loads((tmp_path/'request.json').read_bytes());original['duration_seconds']=76.;(tmp_path/'request.json').write_bytes(raw(original))
    else:
        retained=wave.with_name('independently-retained-original.wav');wave.rename(retained)
        with wave.open('xb') as f:f.write(retained.read_bytes())
        assert wave.stat().st_ino!=envelope['original_publication_owners']['output']['physical'][1]
        replacement=ref(wave)
    release='TEST-final-publication-release.txt' if kind=='controller_request' else 'TEST-admission-release.txt'
    (path.parent/release).write_bytes(b'release')
    if kind=='controller_request':
        # Actual complete public journal exists before original request corruption.
        # The last original authority proof retracts that same owned journal.
        process.wait(timeout=180);out.close();err.close()
        assert process.returncode!=0 and not wave.exists() and not Path(core['manifest_path']).exists()
        assert not (path.parent/'public-result.json').exists()
        failed=json.loads((path.parent/'controller-result.json').read_bytes())
        assert failed['status']=='failed' and 'output_path' not in failed
    else:
        code,value=close(process,out,err,tmp_path)
        assert code==1 and value['status']=='failed' and value['accepted_render'] is None
        assert value['controller_state']['cleanup_complete'] is True
        assert not Path(core['manifest_path']).exists()
        if replacement:assert ref(wave)==replacement
        else:assert not wave.exists()
