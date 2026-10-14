"""A prepared TEST result must survive the genuine supervised worker boundary.

Break caught: a worker returns2 for a valid complete_TEST_set, or the parent
rejects/relabels that status instead of returning its verified TEST receipt.
The source-only RED candidate retains both defects. No process, worker,
controller, analyzer or create_mix function is monkeypatched by this test.
"""
import hashlib
import json
import os
from pathlib import Path
import time

import pytest

from . import controlled_sources as fixtures

ROOT=Path(__file__).resolve().parents[1]
CANONICAL=Path('/workspaces/djai-engine')


@pytest.fixture(autouse=True)
def source_epoch():
    freeze=ROOT/'SOURCE-FREEZE.json'
    original=freeze.read_bytes();plan=json.loads(original)
    def hold(path):
        first=path.stat();raw=path.read_bytes();last=path.stat()
        assert (first.st_dev,first.st_ino,first.st_size,first.st_mtime_ns,first.st_ctime_ns)==(last.st_dev,last.st_ino,last.st_size,last.st_mtime_ns,last.st_ctime_ns)
        return (first.st_dev,first.st_ino,first.st_mode,first.st_nlink,first.st_size,first.st_mtime_ns,first.st_ctime_ns,hashlib.sha256(raw).hexdigest())
    held={freeze:hold(freeze)}
    for row in plan['candidate_files']:
        path=ROOT/row['path'];value=hold(path)
        assert value[4]==row['bytes'] and value[-1]==row['sha256'];held[path]=value
    for row in plan['canonical_external_files']:
        path=CANONICAL/row['path'];value=hold(path)
        assert value[4]==row['bytes'] and value[-1]==row['sha256'];held[path]=value
    def membership(base,folder):return sorted(p.relative_to(base).as_posix() for p in (base/folder).rglob('*.py'))
    assert membership(ROOT,'src/djai')==plan['candidate_production_members']
    assert membership(CANONICAL,'src/djai')==plan['canonical_production_members']
    assert membership(CANONICAL,'tests')==plan['canonical_permanent_test_members']
    try:yield
    finally:
        assert freeze.read_bytes()==original
        assert membership(ROOT,'src/djai')==plan['candidate_production_members']
        assert membership(CANONICAL,'src/djai')==plan['canonical_production_members']
        assert membership(CANONICAL,'tests')==plan['canonical_permanent_test_members']
        for path,value in held.items():assert hold(path)==value,str(path)


def test_connected_controller_returns_original_prepared_test_result():
    import psutil
    import soundfile as sf
    from djai.mix_controller import MixController
    from djai.audio import ROOT as loaded_root
    assert loaded_root==ROOT
    folder=ROOT/'control-inputs';folder.mkdir()
    rows=fixtures.make_sources(folder)
    descriptor={'schema':'private-connected-prepared-control-v1',
        'purpose':'independently_composed_TEST_only','rows':rows,'mix_bars':8,
        'ordering_policy':'input_order','tail':'known_no_effects_TEST_only',
        'duration_seconds':75,'natural_acceptance':False,'canonical_activation':False,
        'policy_references':{
            'qualification':fixtures.ref(CANONICAL/'development/generated-intro-audio-tests/qualification-policy.json'),
            'clock':fixtures.ref(CANONICAL/'development/generated-intro-audio-tests/clock-policy.json'),
            'dj':fixtures.ref(CANONICAL/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json')},
        'backend_reference':fixtures.ref('/usr/bin/rubberband',version='3.1.2',capability='rubberband_offline_timemap',
            version_output_sha256='905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
            help_output_sha256='af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c')}
    control_reference=fixtures.save(ROOT/'CONTROL.json',descriptor)
    controller=MixController([row['source']['path'] for row in rows],duration_seconds=75,output_root=ROOT/'jobs')
    started=time.monotonic();controller.start()
    try:
        while controller._thread.is_alive():
            assert time.monotonic()-started<600,'The genuine controller exceeded the one job allowance.'
            controller.join(.1)
        state=controller.snapshot();public=controller.public_result()
        observed={'schema':'connected-prepared-controller-observation-v1','controller_state':state,'public_result':public,
            'original_control_reference':control_reference,'parent_pid':os.getpid(),
            'original_worker_pid':controller._process.pid if controller._process else None,
            'original_worker_birth':controller._root_birth,'natural_acceptance':False,'canonical_activation':False}
        fixtures.save(ROOT/'CONNECTED-OBSERVATION.json',observed)
        # This is the intended RED: a genuine prepared render currently returns2
        # and its original parent rejects complete_TEST_set at the status boundary.
        assert state['status']=='complete_TEST_set',json.dumps(state.get('error'))
        assert public['status']=='complete_TEST_set'
        assert public['qualification']=='independently_composed_TEST_only' and public['production_activation'] is False
        assert state['returncode']==0 and state['cleanup_complete'] is True and state['cleanup_state']=='verified'
        assert not any(state.get(key) for key in ('error','cleanup_error','persistence_error'))
        assert controller._process.pid!=os.getpid() and controller._root_birth>0
        assert controller._process.poll()==0
        try:
            remaining=psutil.Process(controller._process.pid)
            assert remaining.create_time()!=controller._root_birth or not remaining.is_running()
        except psutil.NoSuchProcess:pass
        launch=json.loads(Path(state['worker_launch_path']).read_bytes())
        assert launch['execution']['supervisor_pid']==os.getpid()
        assert launch['execution']['supervisor_birth']==psutil.Process().create_time()
        assert launch['execution']['deadline_monotonic']==launch['execution']['started_monotonic']+600
        assert launch['execution']['started_monotonic']==controller._started
        assert launch['execution']['memory_mib']==3072 and launch['execution']['available_floor_mib']==256
        assert len(launch['execution']['implementation']['source_inventory'])==129
        inventory=launch['execution']['implementation']['source_inventory']
        assert len({r['archive_path'] for r in inventory})==129
        assert {'__init__.py','prepared_set/__init__.py','private_prepared_control.py'}<={r['name'] for r in inventory}
        assert public==json.loads(Path(state['stdout_path']).read_bytes())==json.loads(Path(public['manifest_path']).read_bytes())
        assert public['completed_analyses']==3 and len(public['automatic_analysis'])==len(public['map_paths'])==3
        core=public['prepared_entry_policy'];assert core['accepted_instrumental_entry_policy'] is False
        assert len(core['prepared_entry_references'])==3 and all(e['prepared_bar_count']==8 and e['audible_occurrence_added'] is False for e in core['prepared_entry_references'])
        assert len({e['track_id'] for e in core['prepared_entry_references']})==3
        clock=json.loads(Path(core['planning_reference']['path']).read_bytes())
        assert len(clock['prepared_events'])==5 and len(clock['transitions'])==2
        assert all(e['incoming_intro_bars']==8 and e['incoming_intro_beat_count']==32 and len(e['shared_beat_frames'])==33 for e in clock['transitions'])
        rendered=public['render'];header=sf.info(rendered['path'])
        assert (header.frames,header.samplerate,header.channels,header.subtype)==(3307500,44100,2,'FLOAT')
        assert fixtures.ref(rendered['path'])=={k:rendered[k] for k in ('path','bytes','sha256')}
        assert fixtures.ref(ROOT/'CONTROL.json')==control_reference
        assert [fixtures.ref(row['source']['path']) for row in rows]==[{k:row['source'][k] for k in ('path','bytes','sha256')} for row in rows]
    finally:
        if controller._thread.is_alive():controller.cancel();controller.join(6)
        assert not controller._thread.is_alive(),'Original controller cleanup did not close.'
