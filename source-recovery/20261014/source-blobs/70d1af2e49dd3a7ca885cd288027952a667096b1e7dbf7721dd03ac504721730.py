"""Genuine public refusal over two short originals; no lifecycle/provider patches."""
from pathlib import Path
import hashlib
import json
import os
import time

import numpy as np
import soundfile as sf


def test_public_controller_refuses_unqualified_natural_entries_without_render():
    from djai.audio import ROOT
    from djai.mix_controller import MixController
    from djai import mix_controller, mix_job, prepared_set
    assert ROOT == Path(__file__).resolve().parents[1]
    assert Path(mix_controller.__file__) == ROOT/'src/djai/mix_controller.py'
    assert Path(mix_job.__file__) == ROOT/'src/djai/mix_job.py'
    assert Path(prepared_set.__file__) == ROOT/'src/djai/prepared_set/__init__.py'
    production = sorted(p.relative_to(ROOT/'src/djai').as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    assert len(production) == 142 and 'private_prepared_control.py' not in production
    assert hashlib.sha256(json.dumps(production, sort_keys=True, separators=(',', ':')).encode()).hexdigest() == '6bede5e4b563bf344e0a6ee8ca01df408930c6c35dd029a7e5b2190b2e2c4c9a'
    folder = ROOT/'.runtime/public-refusal-regression'
    folder.mkdir(exist_ok=False)
    paths = []
    for index, frequency in enumerate((220, 330)):
        phase = np.arange(4*44100, dtype=np.float64)/44100
        tone = (.075*np.sin(2*np.pi*frequency*phase)).astype(np.float32)
        path = folder/('original-'+str(index)+'.wav')
        sf.write(path, np.column_stack((tone, tone)), 44100, subtype='FLOAT')
        paths.append(path)
    sources = [{'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]
    controller = MixController(paths, duration_seconds=6, instructions='', output_root=folder/'jobs')
    controller.start()
    try:
        # The unchanged supervisor has its own original600 grant. The enclosing
        # full-suite guard bounds the complete process tree to600 total seconds.
        controller.join()
        state = controller.snapshot()
        public = controller.public_result()
        observation = {'schema':'canonical-prepared-public-refusal-observation-v1',
            'parent_pid':os.getpid(), 'original_worker_pid':controller._process.pid if controller._process else None,
            'original_worker_birth':controller._root_birth, 'controller_state':state,
            'public_result':public, 'source_references':sources,
            'source_members':production, 'natural_acceptance':False, 'production_activation':False}
        (folder/'OBSERVATION.json').write_text(json.dumps(observation,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        assert state['status'] == 'unsupported'
        assert state['stage'] == 'unsupported' and state['returncode'] == 2
        assert state['cleanup_complete'] is True and state['cleanup_state'] == 'verified'
        assert not any(state.get(k) for k in ('error','cleanup_error','persistence_error'))
        assert controller._process is not None and controller._process.pid != os.getpid()
        assert controller._root_birth > 0 and controller._process.poll() == 2
        assert 'output_path' not in state and 'render' not in public
        stdout = Path(state['stdout_path']).read_bytes()
        core = json.loads(stdout)
        assert public == core == json.loads(Path(core['manifest_path']).read_bytes())
        assert core['status'] == 'unsupported' and core['completed_analyses'] == 2
        assert len(core['map_paths']) == len(core['automatic_analysis']) == 2
        assert core['planning']['status'] == 'unsupported' and 'plan' not in core['planning']
        policy = core['prepared_entry_policy']
        assert policy['status'] == 'unsupported' and policy['refuse_playable_output'] is True
        assert policy['accepted_instrumental_entry_policy'] is False
        observed = policy['policy_observation']
        from djai.prepared_set import intro_contract as C, natural_contract
        assert observed['schema'] == 'qualified-natural-entry-contract-v1'
        assert observed['purpose'] == 'natural_prepared_entry_contract'
        assert observed['status'] == 'unsupported' and observed['refuse_playable_output'] is True
        assert observed['prepared_entry_count'] == observed['new_worker_calls'] == observed['render_count'] == 0
        assert observed['render_authorized'] is False and observed['all_uploaded_tracks_required'] is True
        assert observed['accepted_instrumental_entry_policy'] is False
        assert observed['natural_acceptance'] is observed['production_activation'] is False
        assert observed['missing_authorities'] == list(natural_contract.REQUIRED_ROLES)
        assert observed['policy_reference'] is None
        assert observed['original_source_references'] == sources
        reports = [json.loads(Path(path).read_bytes()) for path in core['map_paths']]
        assert observed['report_semantic_sha256_by_track'] == [C._digest(report) for report in reports]
        assert [report['source']['sha256'] for report in reports] == [source['sha256'] for source in sources]
        assert [item['closure']['source_sha256'] for item in core['automatic_analysis']] == [source['sha256'] for source in sources]
        source_observations = observed['natural_observations']
        assert source_observations['purpose'] == 'natural_observation_and_independent_qualification'
        assert [entry['source_reference'] for entry in source_observations['source_entries']] == sources
        assert source_observations['render_count'] == source_observations['new_worker_calls'] == 0
        assert source_observations['render_authorized'] is False
        assert all(entry['positive_policy_admission'] == 'not_available' for entry in source_observations['source_entries'])
        catalogue = observed['application_catalogue_reference']
        assert Path(catalogue['path']) == ROOT/'src/djai/prepared_set/natural_methods.json'
        catalogue_bytes = Path(catalogue['path']).read_bytes()
        assert len(catalogue_bytes) == catalogue['bytes'] == natural_contract.APPLICATION_CATALOGUE_BYTES
        assert hashlib.sha256(catalogue_bytes).hexdigest() == catalogue['sha256'] == natural_contract.APPLICATION_CATALOGUE_SHA256
        assert json.loads(catalogue_bytes)['methods'] == []
        assert len(observed['application_role_decisions']) == len(sources)
        assert all(decision['status'] == 'unsupported' for row in observed['application_role_decisions'] for decision in row)
        assert len(observed['conditional_coordinate_plans']) == len(sources)
        assert all(plan['render_authorized'] is False for plan in observed['conditional_coordinate_plans'])
        assert not list(controller.folder.rglob('mix.wav'))
        assert not (Path(core['output_directory'])/'render').exists()
        launch = json.loads(Path(state['worker_launch_path']).read_bytes())
        assert 'private_prepared_control' not in launch
        assert launch['execution']['deadline_monotonic'] == launch['execution']['started_monotonic']+600
        assert launch['execution']['memory_mib'] == 3072 and launch['execution']['available_floor_mib'] == 256
        assert launch['execution']['supervisor_pid'] == os.getpid()
        inventory = launch['execution']['implementation']['source_inventory']
        assert [row['name'] for row in inventory] == production
        assert len(inventory) == 142 and state['implementation']['source_inventory'] == inventory
        assert state['worker_launch_sha256'] == hashlib.sha256(Path(state['worker_launch_path']).read_bytes()).hexdigest()
        for source in sources:
            path=Path(source['path'])
            assert path.stat().st_size == source['bytes'] and hashlib.sha256(path.read_bytes()).hexdigest()==source['sha256']
        reached = {'schema':'canonical-prepared-public-refusal-reached-v1', 'status':'all_refusal_oracles_reached',
            'original_controller_status':state['status'],'original_worker_returncode':2,'genuine_analyses':2,
            'recursive_source_members':142,'playable_outputs':0,'ordinary_planner_reached':False,
            'natural_acceptance':False,'production_activation':False}
        (folder/'REACHED.json').write_text(json.dumps(reached,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    finally:
        if controller._thread is not None and controller._thread.is_alive():
            controller.cancel()
            controller.join(15)
