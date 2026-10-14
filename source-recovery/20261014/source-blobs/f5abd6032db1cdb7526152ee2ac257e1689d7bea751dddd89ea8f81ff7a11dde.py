"""Private real customer core with separate, unqualified rhythm observations.

The original producer fixture owns two tiny WAVs and a genuine from_launch
context. Only its neural class and optional branch discovery are controlled.
Automatic baseline analysis is real; the two documented rhythm fields alone
are replaced with known pulses to isolate connected lifecycle behavior. No
test substitutes the planner, selector, renderer or terminal word auditor.
"""
from copy import deepcopy
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
BASE_PATH = HERE.parent/'test_intro_rhythm_producer.py'
BASE_PIN = (15185, '0c225fd91568ef73b0d8d09a884445d452dae69b49c0a72e87e316bc2c1939b8')
raw = BASE_PATH.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == BASE_PIN
spec = importlib.util.spec_from_file_location('_intro_connection_original_fixture', BASE_PATH)
base = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = base
spec.loader.exec_module(base)
case = base.case


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    paths = sorted((ROOT/'src/djai').rglob('*.py'))
    original = {p:p.read_bytes() for p in paths}
    subjects = {HERE/name:(HERE/name).read_bytes() for name in
                ('intro_rhythm_producer.py', 'mix_job.py')}
    yield
    assert sorted((ROOT/'src/djai').rglob('*.py')) == paths
    assert all(p.read_bytes() == b for p,b in original.items())
    assert all(p.read_bytes() == b for p,b in subjects.items())
    assert BASE_PATH.read_bytes() == raw


@pytest.fixture
def modules(monkeypatch, source_epoch):
    import djai
    name = 'djai._intro_connection_'+uuid.uuid4().hex
    shell = ModuleType(name)
    shell.__path__ = [str(HERE)]
    shell.__version__ = djai.__version__
    monkeypatch.setitem(sys.modules, name, shell)
    for leaf in ('cache', 'contracts', 'engine', 'mix_instructions', 'mix_request',
                 'scheduled_render', 'set_planner', 'automatic_analysis',
                 'performance_contract', 'technique_selection', 'mix_execution',
                 'cut_boundaries', 'word_execution', 'jobs'):
        monkeypatch.setitem(sys.modules, name+'.'+leaf,
                            importlib.import_module('djai.'+leaf))
    loaded = {}
    for leaf in ('intro_rhythm_producer', 'mix_job'):
        source = HERE/(leaf+'.py')
        spec = importlib.util.spec_from_file_location(name+'.'+leaf, source)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        setattr(shell, leaf, module)
        spec.loader.exec_module(module)
        loaded[leaf] = module
    core = loaded['mix_job']
    assert core.analyze_automatic is importlib.import_module('djai.automatic_analysis').analyze_automatic
    assert core.plan_mix is importlib.import_module('djai.set_planner').plan_mix
    assert core.select_techniques is importlib.import_module('djai.technique_selection').select_techniques
    assert core.render_scheduled_plan is importlib.import_module('djai.scheduled_render').render_scheduled_plan
    return SimpleNamespace(core=core, producer=loaded['intro_rhythm_producer'])


@pytest.fixture
def producer(modules):
    return modules.producer


def changed_paths(left, right, prefix=''):
    if type(left) is not type(right):
        return [prefix]
    if isinstance(left, dict):
        return [item for key in sorted(left.keys()|right.keys()) for item in
                ([prefix+'/'+key] if key not in left or key not in right else
                 changed_paths(left[key], right[key], prefix+'/'+key))]
    if isinstance(left, list):
        if len(left) != len(right):
            return [prefix]
        return [item for index,(a,b) in enumerate(zip(left,right))
                for item in changed_paths(a,b,prefix+'/'+str(index))]
    return [] if left == right else [prefix]


@pytest.fixture
def connected(case, modules, monkeypatch):
    from djai import automatic_analysis
    from djai.contracts import validate_report
    from djai.pulse_cycles import observe_pulse_cycles
    import soundfile as sf
    # Original package-origin TEST admission stays explicit. Add only the exact
    # two successor implementations; no trained-runtime admission is implied.
    extra = [base.reference(HERE/name) for name in ('intro_rhythm_producer.py','mix_job.py')]
    case.admission['files'] = sorted({row['path']:row for row in
        case.admission['files']+extra}.values(), key=lambda row:row['path'])
    case.admission_ref.update(base.write(case.admission_path, case.admission))
    lineage_folder = case.worker/'test-only-baseline-lineage'
    lineage_folder.mkdir()
    lineage, selected, rendered, progress = [], [], [], []
    original_baseline = automatic_analysis.LocalAdapters.baseline
    original_select = modules.core.select_techniques
    original_render = modules.core.render_scheduled_plan
    original_plan = modules.core.plan_mix
    planned = []
    def measured(self, path, cache_root):
        original = original_baseline(self, path, cache_root)
        validate_report(original)
        report = deepcopy(original)
        duration = report['source']['duration_seconds']
        report['analysis']['rhythm'] = {'status':'estimated', 'bpm':120.,
            'beats_seconds':[i/2 for i in range(17)], 'downbeats_seconds':[]}
        report['analysis']['pulse_cycles'] = observe_pulse_cycles(report['analysis']['rhythm'], duration)
        validate_report(report)
        changed = changed_paths(original, report)
        assert changed and all(any(p==allowed or p.startswith(allowed+'/') for allowed in
            ('/analysis/rhythm','/analysis/pulse_cycles')) for p in changed)
        index = len(lineage)
        before = base.write(lineage_folder/f'{index}-actual-basic.json', original)
        after = base.write(lineage_folder/f'{index}-controlled-pulses.json', report)
        lineage.append({'source_sha256':report['source']['sha256'],
            'original_reference':before,'controlled_reference':after,
            'original_semantic_sha256':modules.core._digest(original),
            'controlled_semantic_sha256':modules.core._digest(report), 'changed_paths':changed})
        return report
    def selecting(planning, reports):
        outcome = original_select(planning, reports)
        selected.append(deepcopy(outcome))
        return outcome
    def planning(request, reports):
        outcome = original_plan(request, reports)
        planned.append(deepcopy(outcome))
        return outcome
    after_render = []
    def rendering(plan, destination):
        result = original_render(plan, destination)
        assert result['status'] == 'complete' and result['frames'] == 6*44100
        assert base.reference(Path(result['path']))['sha256'] == result['output_sha256']
        info = sf.info(result['path'])
        assert (info.frames,info.samplerate,info.channels) == (6*44100,44100,2)
        rendered.append(deepcopy(result))
        for callback in after_render:
            callback(result)
        return result
    monkeypatch.setattr(automatic_analysis.LocalAdapters, 'baseline', measured)
    monkeypatch.setattr(automatic_analysis.LocalAdapters, 'discover', lambda self,branch:None)
    monkeypatch.setattr(modules.core, 'plan_mix', planning)
    monkeypatch.setattr(modules.core, 'select_techniques', selecting)
    monkeypatch.setattr(modules.core, 'render_scheduled_plan', rendering)
    callbacks = []
    def observing(record):
        progress.append(deepcopy(record))
        for callback in callbacks:
            callback(record)
    def run():
        return modules.core.create_mix([row['source_path'] for row in case.request['tracks']], duration_seconds=6,
            output_root=case.worker, progress=observing, execution_context=case.context,
            intro_runtime_admission_reference=case.admission_ref)
    return SimpleNamespace(case=case,modules=modules,lineage=lineage,selected=selected,
        rendered=rendered,planned=planned,progress=progress,callbacks=callbacks,
        after_render=after_render,run=run)


def reached_maps_and_observations(value, record):
    assert len(value.lineage) == record['completed_analyses'] == 2
    assert [row[0] for row in value.case.calls] == ['constructor','inference']*2
    request = json.loads(Path(record['request_path']).read_text())
    assert len(record['map_paths']) == len(record['automatic_analysis']) == 2
    assert len(record['intro_observations']) == 2
    observations = []
    for index,(path,row) in enumerate(zip(record['map_paths'], record['intro_observations'])):
        report = json.loads(Path(path).read_text())
        source = request['tracks'][index]
        assert row['track_id'] == source['track_id']
        assert report['source']['sha256'] == row['source_sha256'] == source['source_sha256']
        assert base.reference(Path(source['source_path']))['sha256'] == source['source_sha256']
        assert report['analysis']['rhythm']['beats_seconds'] == [i/2 for i in range(17)]
        assert not report['analysis'].get('lyrics')
        assert row['eligibility'] == 'unsupported_missing_qualification'
        assert row['qualified_bar_profile_reference'] is None
        observation = value.modules.producer.verify_intro_observations(row['artifact_reference'],
            original_request=request, original_report=report,
            original_runtime_admission_reference=value.case.admission_ref)
        assert observation['baseline_report_semantic_sha256'] == value.modules.core._digest(report)
        assert observation['qualified_bar_profile_reference'] is None
        assert observation['phrase_status'].startswith('unknown')
        assert observation['no_intro_status'].startswith('unknown')
        learned = json.loads(Path(observation['rhythm_report_reference']['path']).read_text())
        assert learned['analysis']['rhythm']['downbeats_seconds'] == [0.,1.5,3.5,4.123,6.,8.]
        assert report['analysis']['rhythm']['downbeats_seconds'] == []
        assert observation['native_source_clock']['source_timeline']['frames'] == value.case.frames
        observations.append(observation)
    return observations


def assert_failed_retraction(value, result):
    assert len(value.selected) == len(value.rendered) == 1
    assert result['status'] == 'failed' and result['output_cleanup']['status'] == 'removed'
    assert not Path(value.rendered[0]['path']).exists()
    saved = json.loads(Path(result['manifest_path']).read_text())
    assert saved == result and saved['status'] == 'failed'
    assert value.progress[-1]['status'] == 'failed'


def test_genuine_core_retains_unqualified_observations_without_changing_mix_geometry(connected):
    result = connected.run()
    assert result['status'] == 'complete', result.get('error')
    reached_maps_and_observations(connected, result)
    assert len(connected.planned) == len(connected.selected) == len(connected.rendered) == 1
    chosen = result['planning']['plan']
    assert chosen == connected.selected[0]['plan']
    for field in ('tracks','transitions','target_frames','master_fade_in_frames','master_fade_out_frames'):
        # Selector may enrich control policy; source clock/frame geometry is
        # the genuine planned geometry, with no observation-driven insertion.
        if field in ('tracks','transitions'):
            continue
        assert chosen[field] == connected.planned[0]['plan'][field]
    for planned,selected in zip(connected.planned[0]['plan']['tracks'], chosen['tracks']):
        for key in ('track_id','source_sha256','source_start_seconds','start_frame','frames','tempo_multiplier'):
            assert selected[key] == planned[key]
    assert result['render']['frames'] == 264600 and result['render']['path'] == connected.rendered[0]['path']
    assert connected.case.context.deadline <= connected.case.context.started+600
    assert json.loads(Path(result['manifest_path']).read_text()) == result


def test_earlier_observation_changed_before_planning_cannot_be_used(connected):
    reached = []
    def change(record):
        if record['stage'] == 'planning' and not reached:
            reached_maps_and_observations(connected, record)
            path = Path(record['intro_observations'][0]['artifact_reference']['path'])
            path.write_bytes(path.read_bytes()+b' ')
            reached.append(True)
    connected.callbacks.append(change)
    result = connected.run()
    assert reached == [True] and result['status'] == 'failed'
    assert connected.planned == connected.selected == connected.rendered == []
    assert json.loads(Path(result['manifest_path']).read_text())['status'] == 'failed'


def test_model_authority_changed_after_actual_render_retracts_owned_output(connected):
    reached = []
    def change(rendered):
        current = connected.progress[-1]
        assert current['stage'] == 'rendering'
        reached_maps_and_observations(connected, current)
        assert base.reference(Path(rendered['path']))['sha256'] == rendered['output_sha256']
        connected.case.checkpoint.write_bytes(connected.case.checkpoint.read_bytes()+b'late model mutation')
        reached.append(True)
    connected.after_render.append(change)
    result = connected.run()
    assert reached == [True]
    assert_failed_retraction(connected, result)
    assert not any(row['status'] == 'complete' for row in connected.progress)


def test_final_callback_changed_learned_report_retracts_owned_output(connected):
    reached = []
    def change(record):
        if record['status'] == 'complete' and not reached:
            observations = reached_maps_and_observations(connected, record)
            assert len(connected.rendered) == 1
            assert base.reference(Path(record['render']['path']))['sha256'] == record['render']['output_sha256']
            path = Path(observations[0]['rhythm_report_reference']['path'])
            path.write_bytes(path.read_bytes()+b' ')
            reached.append(True)
    connected.callbacks.append(change)
    result = connected.run()
    assert reached == [True]
    assert_failed_retraction(connected, result)
