"""One genuine twenty-track process control; real eligibility stays unknown."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from types import ModuleType

import pytest

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
RATE=44100
TEMPOS=(70,73,76,79,82,85,88,91,94,97,100,103,106,109,112,115,118,121,125,130)


def raw(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def stamp(path):
    path=Path(path);s=path.lstat()
    assert path.resolve()==path and not path.is_symlink() and s.st_nlink==1
    parents=[]
    for p in path.parents:
        t=p.lstat();assert p.resolve()==p and not p.is_symlink()
        parents.append((str(p),t.st_dev,t.st_ino,t.st_mode))
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))


def read_pin(row):
    path=ROOT/row['path'];before=stamp(path);body=path.read_bytes()
    assert len(body)==row['bytes'] and hashlib.sha256(body).hexdigest()==row['sha256']
    assert stamp(path)==before
    return body,before


@pytest.fixture(scope='module',autouse=True)
def admission():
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
    prerequisite_path=HERE/'CURRENT-PREREQUISITE.json'
    assert prerequisite_path.relative_to(ROOT).as_posix() in rows
    gate=json.loads(retained[prerequisite_path][0])
    # These unchanged qualification assertions describe the original 114-source runs.
    # The complete current 128-source epoch is independently bound above and below.
    assert gate['status']=='qualified_library17_and_process6'
    qualified,_=read_pin(gate['actual_process_six']);six=json.loads(qualified)
    assert six['schema']=='adjacent-set-source268-bridge-six-actual-independent-qualification-v1'
    assert six['status']=='qualified_actual_six_controlled_subprocess_cases'
    checks=six['checks'];assert checks['passed']==6
    assert all(checks[k]==0 for k in ('failures','errors','skips','guard_complete_returncode','local_source328_pre_post_mismatches'))
    assert checks['source114_launch_hashes_match_current'] is True
    assert checks['actual17_prerequisite_unchanged'] is True
    assert six['source_freeze']==gate['bridge_source_freeze']
    assert six['library_composite_prerequisite']==gate['actual_library_seventeen']
    guard_body,_=read_pin(six['records']['guard']);guard=json.loads(guard_body)
    assert guard['status']=='complete' and guard['returncode']==0 and guard['limits']==gate['limits']
    library_body,_=read_pin(gate['actual_library_seventeen']);library=json.loads(library_body)
    assert library['status']=='qualified' and library['passed']==17
    assert library['source_freeze']==gate['library_source_freeze']
    assert all(library[k]==0 for k in ('failures','errors','skips','source_preflight_mismatches','source_postflight_mismatches'))
    assert [g['passed'] for g in library['case_groups']]==[16,1]
    assert all(g['limits']==gate['limits'] for g in library['case_groups'])
    for path,(body,physical) in retained.items():
        assert path.read_bytes()==body and original_stamp(path)==physical
    assert origin_path.read_bytes()==origin_body and original_stamp(origin_path)==origin_physical
    try:yield gate
    finally:
        assert sorted((ROOT/'src/djai').rglob('*.py'))==members and len(members)==128
        assert sorted((ROOT/'tests').rglob('*.py'))==tests and len(tests)==127
        for path,(body,physical) in retained.items():
            assert path.read_bytes()==body and original_stamp(path)==physical
        assert origin_path.read_bytes()==origin_body and original_stamp(origin_path)==origin_physical


@pytest.fixture(scope='module')
def helpers(admission):
    loaded={};names=[]
    try:
        for role,row in admission['helper_sources'].items():
            body,_=read_pin(row);name='_adjacent_twenty_process_fixture_'+role
            assert name not in sys.modules
            module=ModuleType(name);module.__file__=str(ROOT/row['path']);sys.modules[name]=module;names.append(name)
            exec(compile(body,module.__file__,'exec'),module.__dict__);loaded[role]=module
        yield loaded
    finally:
        for name in reversed(names):sys.modules.pop(name,None)


@pytest.fixture(scope='module')
def twenty_sources(helpers,tmp_path_factory):
    folder=tmp_path_factory.mktemp('twenty-original-compositions')
    rows=[helpers['source'].make_source(folder,'track-'+str(i),bpm,8300+200*i) for i,bpm in enumerate(TEMPOS)]
    original=raw(rows)
    try:yield rows
    finally:
        assert raw(rows)==original
        for row in rows:
            source=row['source'];assert helpers['bridge'].ref(source['path'])=={k:source[k] for k in ('path','bytes','sha256')}


def launch_twenty(items,folder,helper,controller_reference):
    # Same declared descriptor schema/provider as the qualified three-track route.
    # Set the original600-second requested output BEFORE any process is started.
    descriptor={'schema':'adjacent-set-subprocess-owned-TEST-control-v1','purpose':'independently_composed_TEST_only',
        'optional_discovery':'explicitly_unavailable_TEST_only','render_control':True,
        'pause_parent_admission':False,'pause_final_publication':False,
        'items':[{k:deepcopy(i[k]) for k in ('source','bpm','beats','separation_reference')} for i in items],
        'qualification_policy_reference':helper.ref(ROOT/'development/generated-intro-audio-tests/qualification-policy.json'),
        'clock_policy_reference':helper.ref(ROOT/'development/generated-intro-audio-tests/clock-policy.json'),
        'dj_policy_reference':helper.ref(ROOT/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json'),
        'backend_reference':{**helper.ref('/usr/bin/rubberband'),'version':'3.1.2','capability':'rubberband_offline_timemap',
            'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
            'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'}}
    declared=helper.save(folder/'TEST-control.json',descriptor)
    output=folder/'jobs';output.mkdir()
    request={'schema':'adjacent-set-subprocess-controller-request-v1','paths':[i['source']['path'] for i in items],
        'duration_seconds':600.,'instructions':None,'output_root':str(output),
        'test_reference':declared,'cancel_path':str(folder/'cancel-request')}
    request_ref=helper.save(folder/'request.json',request)
    read_pin(controller_reference)
    environment=dict(os.environ,PYTHONPATH=str(ROOT/'src'),OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
    out=(folder/'controller-stdout.json').open('wb');err=(folder/'controller-stderr.txt').open('wb')
    try:
        process=subprocess.Popen([sys.executable,'-B',str(ROOT/controller_reference['path']),
            '--request',request_ref['path'],'--sha256',request_ref['sha256']],
            cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,stdout=out,stderr=err)
    except BaseException:
        out.close();err.close();raise
    return process,out,err,output,request


def test_real_twenty_track_controller_worker_matches_original_whole_pcm(helpers,twenty_sources,admission,tmp_path):
    import psutil
    import soundfile as sf
    helper=helpers['bridge'];oracle=helpers['oracle'];items=twenty_sources
    process,out,err,output,request=launch_twenty(items,tmp_path,helper,admission['controller_source'])
    code,value=helper.close(process,out,err,tmp_path)
    # The unchanged closer waits for the actual CLI to exit and preserves580/20
    # wait/cleanup behavior. The one outer600 guard remains authoritative.
    assert code==0 and value['status']=='complete_TEST_set' and value['production_activation'] is False
    envelope=value['worker_envelope'];core=envelope['core_result'];state=value['controller_state']
    assert state['cleanup_complete'] is True and state['cleanup_state']=='verified'
    assert not psutil.pid_exists(process.pid)
    execution=envelope['execution'];worker_pid=execution['worker_pid'];worker_birth=execution['worker_birth']
    assert execution['supervisor_pid']==process.pid!=os.getpid() and worker_pid not in (process.pid,os.getpid())
    try:assert psutil.Process(worker_pid).create_time()!=worker_birth
    except psutil.NoSuchProcess:pass
    launch=json.loads(Path(state['worker_launch_path']).read_bytes())
    for key in ('started_monotonic','deadline_monotonic','supervisor_pid','supervisor_birth'):
        assert execution[key]==launch['execution'][key]
    assert execution['deadline_monotonic']==execution['started_monotonic']+600.
    assert launch['paths']==request['paths'] and launch['duration_seconds']==600.
    inventory=launch['execution']['implementation']['source_inventory']
    assert len(inventory)==128 and sorted(r['path'] for r in inventory)==sorted(str(p.resolve()) for p in (ROOT/'src/djai').rglob('*.py'))
    for row in inventory:assert helper.ref(row['path'])['sha256']==helper.ref(row['archive_path'])['sha256']==row['sha256']
    assert json.loads(Path(core['manifest_path']).read_bytes())==core
    assert core['automatic_eligibility']=='unsupported' and core['qualification']=='independently_composed_TEST_only'
    assert envelope['optional_inference_scope']=='unavailable_TEST_only'
    assert len(core['map_references'])==len(core['automatic_closures'])==20
    normalized=json.loads(Path(core['request_reference']['path']).read_bytes())
    assert [t['source_path'] for t in normalized['tracks']]==request['paths'] and normalized['target_frames']==600*RATE
    for item,track,reference,closure in zip(items,normalized['tracks'],core['map_references'],core['automatic_closures']):
        report=json.loads(Path(reference['path']).read_bytes())
        assert track['source_sha256']==item['source']['sha256']==report['source']['sha256']==closure['source_sha256']
    clock=json.loads(Path(core['planning_reference']['path']).read_bytes())
    oracle.invariant(clock,20)
    assert clock['ordered_track_ids']==clock['input_track_ids']==[t['track_id'] for t in normalized['tracks']]
    assert len(clock['transitions'])==19
    assert [e['common_bpm'] for e in clock['transitions']]==[(a+b)/2 for a,b in zip(TEMPOS,TEMPOS[1:])]
    assert len({e['common_bpm'] for e in clock['transitions']})==19
    originals=[e for e in clock['prepared_events'] if e['asset_kind']=='original']
    assert [e['original_source_start_frame'] for e in originals[1:]]==[i['beats'][8] for i in items[1:]]
    render=core['rendered'];assets=[json.loads(Path(r['path']).read_bytes()) for r in render['asset_references']]
    assert len(assets)==39 and [a['channels'] for a in assets]==[2]+[c for _ in range(19) for c in (6,2)]
    info=sf.info(render['path']);assert (info.frames,info.samplerate,info.channels,info.subtype)==(600*RATE,RATE,2,'FLOAT')
    assert helper.ref(render['path'])['sha256']==render['sha256'] and len(list(output.rglob('mix.wav')))==1
    # Reuse the literal original oracle after both owned processes have stopped:
    # complete-sample <1e-7; absolute shared-beat residual <=882frames/20ms.
    oracle.pcm_oracle(core,clock)
