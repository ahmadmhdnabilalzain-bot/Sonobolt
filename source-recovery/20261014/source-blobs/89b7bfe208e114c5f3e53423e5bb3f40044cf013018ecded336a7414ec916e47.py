"""Connected original-source word-boundary controls, not musical ground truth.

Pytest creates the owned tones and executes actual analysis and rendering. Fictional word timing and known pulses are explicit report-field
substitutions after genuine basic analysis; original and changed report digests
and changed leaf paths are retained. No model, reference or chorus is involved.
"""
from copy import deepcopy
import hashlib
import importlib.machinery
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys
import types

import pytest

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent/'src/djai/__init__.py').is_file() and (parent/'pyproject.toml').is_file())
HERE = Path(__file__).resolve().parent
RATE = 44100
FIXTURES = ROOT/'tests/fixtures/observed-word'
BASELINE_PIN = (12497, 'd6930c18eb3b21454b70c2ad61799ceb298502d59aed4f5c031892a9e6cd4267')
REFERENCE_PIN = (1054, '108b88d42668aec40d8104933784650f82e254b5a37bbf99a0b09ed93feff9f2')


CANDIDATE_HERE = ROOT/'development/paired-word-overlap-repair-v2'
PROPOSAL_PIN = (48395, '26264123f91a12c7540eabe9e7f481668092d724cd20f5162303167cce4de402')
CANDIDATE_PINS = {
 'word_execution': (15541, '7a5558347aeb8fe361fd10a60931d9fed6129f5d333aeb6fb28b5653f5c90f18'),
 'set_planner': (17497, '9ba0136a9f97d4426e99c0e1c5c4d2b536f7ae1665bdfcde42f34320202e7dd6'),
 'mix_job': (18808, 'd1c80bce4c5bed2e19b60179deabff2bb14a22e2f34025cc71ca9f2461fffa4d'),
}


def _pinned(path, identity):
    raw=path.read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest())==identity,str(path)
    return raw


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def pin(path):
    data = Path(path).read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_bytes(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False).encode('utf-8'))
    return path


def changed_paths(left, right, prefix=''):
    if type(left) is not type(right):
        return [prefix]
    if isinstance(left, dict):
        return [item for key in sorted(left.keys() | right.keys())
                for item in ([prefix+'/'+key] if key not in left or key not in right
                             else changed_paths(left[key], right[key], prefix+'/'+key))]
    if isinstance(left, list):
        if len(left) != len(right):
            return [prefix]
        return [item for index, (a, b) in enumerate(zip(left, right))
                for item in changed_paths(a, b, prefix+'/'+str(index))]
    return [] if left == right else [prefix]


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    # Capture current production membership and full bytes before subject imports.
    # This includes newly added modules; no historical source-count pin is used.
    source_root = ROOT/'src/djai'
    before = {path.relative_to(source_root).as_posix(): path.read_bytes()
              for path in source_root.rglob('*.py')}
    digests = {name: hashlib.sha256(raw).hexdigest() for name, raw in before.items()}
    assert before and '__init__.py' in before
    def verify():
        current = {path.relative_to(source_root).as_posix(): path.read_bytes()
                   for path in source_root.rglob('*.py')}
        assert current.keys() == before.keys(), 'Production source membership changed.'
        for name, raw in current.items():
            assert raw == before[name] and hashlib.sha256(raw).hexdigest() == digests[name], name
    verify()
    try:
        yield
    finally:
        # Module scope finishes after all function-scoped monkeypatch restoration.
        verify()



@pytest.fixture(scope='module')
def reference():
    path = FIXTURES/'FIXTURE-REFERENCE.json'
    assert pin(path) == REFERENCE_PIN
    original = path.read_bytes()
    try:
        yield json.loads(original)
    finally:
        assert path.read_bytes() == original



@pytest.fixture(scope='module')
def basic_sources(tmp_path_factory, reference, source_epoch):
    import numpy as np
    import soundfile as sf
    from djai.engine import analyze
    from djai.contracts import validate_report
    folder = tmp_path_factory.mktemp('observed-word-owned-controls')
    sources = []
    rate = reference['source_sample_rate_hz']
    for index, frequency in enumerate(reference['source_frequencies_hz']):
        path = folder/f'owned-{index}.wav'
        samples = .05*np.sin(2*np.pi*frequency*np.arange(reference['source_seconds']*rate)/rate)
        sf.write(path, samples, rate, subtype='FLOAT')
        report = analyze(path, rhythm_method='baseline', use_cache=False, sound_tags=False,
                         pitch=False, voice_activity=False, cache_root=folder/'cache')
        validate_report(report)
        assert report['source']['duration_seconds'] == 24
        saved = save(folder/f'actual-basic-{index}.json', report)
        sources.append((path, report, pin(saved)))
    return sources


@pytest.fixture
def modules(tmp_path, monkeypatch, source_epoch):
    # Admit every candidate buffer before importing any private subject.
    _pinned(CANDIDATE_HERE/'SOURCE-PROPOSAL.json', PROPOSAL_PIN)
    candidate_buffers = {name: _pinned(CANDIDATE_HERE/(name+'.py'), identity)
                         for name, identity in CANDIDATE_PINS.items()}
    canonical = {}
    for name in ('cache', 'contracts', 'engine', 'mix_instructions', 'mix_request',
                 'scheduled_render', 'automatic_analysis', 'performance_contract',
                 'technique_selection', 'cut_boundaries', 'mix_execution'):
        module = importlib.import_module('djai.'+name)
        assert Path(module.__file__).resolve() == (ROOT/'src/djai'/(name+'.py')).resolve()
        canonical[name] = module
    package = 'djai._paired_regression_subject'
    shell = types.ModuleType(package)
    shell.__path__ = [str(CANDIDATE_HERE)]
    shell.__version__ = importlib.import_module('djai').__version__
    monkeypatch.setitem(sys.modules, package, shell)
    for name, module in canonical.items():
        monkeypatch.setitem(sys.modules, package+'.'+name, module)
    loaded = {'cut_boundaries': canonical['cut_boundaries']}
    for name in ('word_execution', 'set_planner', 'mix_job'):
        path = CANDIDATE_HERE/(name+'.py')
        name_spec = importlib.util.spec_from_loader(package+'.'+name, loader=None)
        module = importlib.util.module_from_spec(name_spec)
        module.__file__ = str(path)
        monkeypatch.setitem(sys.modules, name_spec.name, module)
        exec(compile(candidate_buffers[name], str(path), 'exec'), module.__dict__)
        assert Path(module.__file__).resolve() == path.resolve()
        loaded[name] = module
    assert loaded['set_planner'].prepare_cut_evidence is canonical['cut_boundaries'].prepare_cut_evidence
    assert loaded['word_execution'].prepare_cut_evidence is canonical['cut_boundaries'].prepare_cut_evidence
    assert loaded['word_execution'].observe_cut_boundaries is canonical['cut_boundaries'].observe_cut_boundaries
    assert loaded['mix_job'].plan_mix is loaded['set_planner'].plan_mix
    assert loaded['mix_job'].analyze is canonical['engine'].analyze
    assert loaded['mix_job'].select_techniques is canonical['technique_selection'].select_techniques
    assert loaded['mix_job'].render_scheduled_plan is canonical['scheduled_render'].render_scheduled_plan
    assert loaded['word_execution'].verify_performance_execution is canonical['performance_contract'].verify_performance_execution
    assert loaded['word_execution']._validate_plan is canonical['scheduled_render']._validate_plan
    # Only the comparison witness uses preserved old source. This alias never
    # replaces djai.set_planner or any production validator/module.
    path = FIXTURES/'original-set_planner.py.txt'
    assert pin(path) == BASELINE_PIN
    original = path.read_bytes()
    name = 'djai._test_original_pulse_planner'
    assert name not in sys.modules
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    baseline = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, baseline)
    exec(compile(original, str(path), 'exec'), baseline.__dict__)
    assert Path(baseline.plan_mix.__code__.co_filename).resolve() == path.resolve()
    assert baseline.validate_report is importlib.import_module('djai.contracts').validate_report
    assert baseline.parse_mix_instructions is importlib.import_module('djai.mix_instructions').parse_mix_instructions
    try:
        yield types.SimpleNamespace(**loaded)
    finally:
        assert path.read_bytes() == original and pin(path) == BASELINE_PIN
        _pinned(CANDIDATE_HERE/'SOURCE-PROPOSAL.json', PROPOSAL_PIN)
        for name, identity in CANDIDATE_PINS.items():
            assert _pinned(CANDIDATE_HERE/(name+'.py'), identity) == candidate_buffers[name]



def controlled_report(raw, path, index, reference, variant, *, periods=(.5, .5)):
    from djai.contracts import validate_report
    from djai.pulse_cycles import observe_pulse_cycles
    report = deepcopy(raw)
    report['source'].update(path=str(path.resolve()), name=path.name)
    cue = .5 if variant == 'incoming_inside' and index == 1 else 0.
    period = periods[index]
    beats = [cue+i*period for i in range(math.floor((24-cue)/period)+1)]
    report['analysis']['rhythm'] = {'status': 'estimated', 'bpm': 60/period,
        'beats_seconds': beats, 'downbeats_seconds': []}
    report['analysis']['pulse_cycles'] = observe_pulse_cycles(report['analysis']['rhythm'], 24.)
    if variant == 'missing':
        report['analysis'].pop('lyrics', None)
    else:
        pairs = reference['variants'].get(variant, reference['standard_words'])[index]
        words = [{'start_seconds': start, 'end_seconds': end, 'text': f'owned-{index}-{j}',
                  'score_kind': 'uncalibrated_model'} for j, (start, end) in enumerate(pairs)]
        coverage_end = 2. if variant == 'gap' else 24.
        windows = [] if variant == 'empty' else [{
            'status': 'transcribed_candidate', 'start_seconds': 0., 'end_seconds': coverage_end,
            'segments': [{'status': 'estimated', 'start_seconds': 0., 'end_seconds': coverage_end, 'words': words}]}]
        report['analysis']['lyrics'] = {'status': 'complete', 'source_sha256': report['source']['sha256'],
            'duration_seconds': 24., 'method': 'owned-source-word-timing-control',
            'score_kind': 'uncalibrated_model', 'windows': windows}
    validate_report(report)
    assert 'semantic_structure' not in report['analysis']
    changed = changed_paths(raw, report)
    assert changed and all(any(p == allowed or p.startswith(allowed+'/') for allowed in (
        '/source/path', '/source/name', '/analysis/rhythm', '/analysis/pulse_cycles', '/analysis/lyrics')) for p in changed)
    return report, changed


def case(tmp_path, basic_sources, reference, *, variant='standard', target=30, periods=(.5, .5)):
    from djai.mix_request import prepare_mix_request
    paths, reports = [], []
    for index, (original, raw, raw_pin) in enumerate(basic_sources):
        path = tmp_path/f'source-{index}.wav'
        shutil.copyfile(original, path)
        assert pin(path) == pin(original)
        report, changed = controlled_report(raw, path, index, reference, variant, periods=periods)
        save(tmp_path/f'original-basic-{index}.json', raw)
        save(tmp_path/f'controlled-report-{index}.json', report)
        save(tmp_path/f'lineage-{index}.json', {'purpose': 'software_control_only',
            'original_raw_bytes': raw_pin[0], 'original_raw_sha256': raw_pin[1],
            'original_semantic_sha256': digest(raw), 'controlled_semantic_sha256': digest(report),
            'exact_changed_leaf_paths': changed, 'inference_accuracy_claimed': False})
        paths.append(path); reports.append(report)
    request = prepare_mix_request(paths, duration_seconds=target)
    return types.SimpleNamespace(paths=paths, request=request, reports=reports, variant=variant)


def plan(modules, value):
    original = canonical({'request': value.request, 'reports': value.reports})
    result = modules.set_planner.plan_mix(value.request, value.reports)
    assert canonical({'request': value.request, 'reports': value.reports}) == original
    assert result['request_sha256'] == value.request['request_sha256']
    if result['status'] == 'planned':
        assert result['plan_sha256'] == digest(result['plan'])
        record = result['plan']['planning_evidence']['observed_word_boundaries']
        assert record['report_sha256_by_track_id'] == {
            track['track_id']: digest(report) for track, report in zip(value.request['tracks'], value.reports)}
        assert record['request_sha256'] == value.request['request_sha256']
    return result


def dry_exit(track):
    return track['source_start_seconds']+track['frames']/RATE*track['tempo_multiplier']


def first_word(report):
    return report['analysis']['lyrics']['windows'][0]['segments'][0]['words'][0]


def checked_render(plan, destination):
    import numpy as np
    import soundfile as sf
    from djai.cache import file_hash
    from djai.performance_contract import verify_performance_execution
    from djai.scheduled_render import render_scheduled_plan
    result = render_scheduled_plan(plan, destination)
    assert result['status'] == 'complete', result.get('error')
    verify_performance_execution(plan, result)
    assert result['plan_sha256'] == digest(plan) and result['frames'] == plan['target_frames']
    assert result['completed_preparations'] == 2 and file_hash(Path(result['path'])) == result['output_sha256']
    with sf.SoundFile(result['path']) as stream:
        assert (stream.frames, stream.samplerate, stream.channels, stream.subtype) == (plan['target_frames'], RATE, 2, 'FLOAT')
        active = False
        for block in stream.blocks(blocksize=32768, dtype='float32', always_2d=True):
            assert np.isfinite(block).all()
            active = active or bool(np.any(block))
        assert active
    return result


def test_original_exit_crossing_uses_another_original_pulse(tmp_path, basic_sources, reference, modules):
    from djai._test_original_pulse_planner import plan_mix as original_planner
    value = case(tmp_path, basic_sources, reference, variant='alternate_exit')
    original = original_planner(value.request, value.reports)
    assert original['status'] == 'planned' and dry_exit(original['plan']['tracks'][0]) == 17.
    outcome = plan(modules, value)
    assert outcome['status'] == 'planned', outcome.get('reason')
    track = outcome['plan']['tracks'][0]
    word = first_word(value.reports[0])
    assert not word['start_seconds'] < dry_exit(track) < word['end_seconds']
    index = outcome['plan']['planning_evidence']['tracks'][0]['exit_source_pulse_index']
    assert value.reports[0]['analysis']['rhythm']['beats_seconds'][index] == dry_exit(track)
    assert track['source_start_seconds'] == 0. and outcome['plan']['target_frames'] == 30*RATE


def test_exact_word_end_is_a_valid_dry_exit(tmp_path, basic_sources, reference, modules):
    value = case(tmp_path, basic_sources, reference, variant='exact_end')
    outcome = plan(modules, value)
    assert outcome['status'] == 'planned'
    assert dry_exit(outcome['plan']['tracks'][0]) == first_word(value.reports[0])['end_seconds'] == 17.
    cut = outcome['plan']['planning_evidence']['observed_word_boundaries']['tracks'][0]['cut_observations']['cuts'][1]
    assert cut['id'] == 'dry_exit' and cut['words']['status'] == 'estimated' and cut['words']['count'] == 0


def test_words_inside_bass_overlap_do_not_trigger_a_blanket_veto(tmp_path, basic_sources, reference, modules):
    value = case(tmp_path, basic_sources, reference, variant='bass_overlap')
    outcome = plan(modules, value)
    assert outcome['status'] == 'planned'
    edge = outcome['plan']['transitions'][0]
    assert edge['technique'] == 'bass_exchange' and edge['start_frame'] == 15*RATE
    assert dry_exit(outcome['plan']['tracks'][0]) == 17.
    word = first_word(value.reports[0])
    assert edge['start_frame']/RATE < word['start_seconds'] < word['end_seconds'] < 17.


def test_fixed_incoming_cue_inside_word_refuses_without_later_cue(tmp_path, basic_sources, reference, modules):
    value = case(tmp_path, basic_sources, reference, variant='incoming_inside')
    assert value.reports[1]['analysis']['rhythm']['beats_seconds'][0] == .5
    outcome = plan(modules, value)
    assert outcome['status'] == 'unsupported' and 'plan' not in outcome


def test_no_original_pulse_exit_avoids_word_is_explicitly_unsupported(tmp_path, basic_sources, reference, modules):
    value = case(tmp_path, basic_sources, reference, variant='no_exit', target=12)
    assert .01 < first_word(value.reports[0])['start_seconds'] < 3
    assert first_word(value.reports[0])['end_seconds'] > 12
    outcome = plan(modules, value)
    assert outcome['status'] == 'unsupported' and 'plan' not in outcome


@pytest.mark.parametrize('variant', ['fade_contains_word', 'fade_partial_word'])
def test_forced_exact_target_master_fade_cannot_overlap_observed_word(tmp_path, basic_sources, reference, modules, variant):
    from djai._test_original_pulse_planner import plan_mix as original_planner
    value = case(tmp_path, basic_sources, reference, variant=variant, target=46)
    original = original_planner(value.request, value.reports)
    assert original['status'] == 'planned'
    assert [track['frames'] for track in original['plan']['tracks']] == [24*RATE, 24*RATE]
    assert original['plan']['master_fade_out_frames'] == RATE//10
    word = first_word(value.reports[1])
    assert word['start_seconds'] < 24. and word['end_seconds'] > 23.9
    if variant == 'fade_contains_word':
        assert 23.9 < word['start_seconds'] < word['end_seconds'] < 24.
    outcome = plan(modules, value)
    assert outcome['status'] == 'unsupported' and 'plan' not in outcome


@pytest.mark.parametrize('variant', ['missing', 'empty', 'gap'])
def test_unavailable_empty_and_gap_evidence_stays_explicitly_unknown(tmp_path, basic_sources, reference, modules, variant):
    from djai._test_original_pulse_planner import plan_mix as original_planner
    value = case(tmp_path, basic_sources, reference, variant=variant)
    original = original_planner(value.request, value.reports)
    outcome = plan(modules, value)
    assert outcome['status'] == 'planned'
    for key in ('tracks', 'transitions', 'target_frames', 'master_fade_in_frames', 'master_fade_out_frames'):
        assert outcome['plan'][key] == original['plan'][key]
    record = outcome['plan']['planning_evidence']['observed_word_boundaries']
    for track in record['tracks']:
        exit_cut = next(cut for cut in track['cut_observations']['cuts'] if cut['id'] == 'dry_exit')
        assert exit_cut['words']['status'] == 'unknown' and exit_cut['words']['count'] is None
    last_fade = record['tracks'][-1]['fade_regions'][-1]
    assert last_fade['status'] == 'unknown' and last_fade['unknown_seconds'] > 0
    assert not any(row.get('safe') is True or row.get('word_absence_established') is True for row in record['tracks'])


def test_actual_integer_frame_exit_is_checked_in_native_seconds(tmp_path, basic_sources, reference, modules):
    from djai._test_original_pulse_planner import plan_mix as original_planner
    from djai.contracts import validate_report
    value = case(tmp_path, basic_sources, reference, periods=(.51, .43))
    old = original_planner(value.request, value.reports)
    assert old['status'] == 'planned'
    track = old['plan']['tracks'][0]
    assert track['tempo_multiplier'] != 1.
    old_exit = dry_exit(track)
    index = old['plan']['planning_evidence']['tracks'][0]['exit_source_pulse_index']
    nominal = value.reports[0]['analysis']['rhythm']['beats_seconds'][index]
    difference = abs(old_exit-nominal)
    assert 0 < difference <= .5/RATE*track['tempo_multiplier']
    epsilon = difference/3
    observed = first_word(value.reports[0])
    observed.update(start_seconds=old_exit-epsilon, end_seconds=old_exit+epsilon)
    assert observed['start_seconds'] < old_exit < observed['end_seconds']
    assert not observed['start_seconds'] < nominal < observed['end_seconds']
    validate_report(value.reports[0])
    outcome = plan(modules, value)
    assert outcome['status'] == 'planned'
    actual_exit = dry_exit(outcome['plan']['tracks'][0])
    assert not observed['start_seconds'] < actual_exit < observed['end_seconds']
    evidence = outcome['plan']['planning_evidence']['observed_word_boundaries']['tracks'][0]['cut_observations']['cuts'][1]
    assert evidence['time_seconds'] == actual_exit and evidence['words']['count'] == 0


@pytest.mark.parametrize('changed', ['source', 'report'])
def test_original_source_and_full_report_authorities_survive_to_execution(tmp_path, basic_sources, reference, modules, changed):
    from djai.scheduled_render import render_scheduled_plan
    value = case(tmp_path, basic_sources, reference)
    outcome = plan(modules, value)
    assert outcome['status'] == 'planned'
    if changed == 'source':
        with value.paths[0].open('ab') as stream:
            stream.write(b'owned late source mutation')
        destination = tmp_path/'render-source-mutation'
        with pytest.raises(ValueError, match='(?i)source changed'):
            render_scheduled_plan(outcome['plan'], destination)
        statuses = list(destination.glob('scheduled-set-*/status.json'))
        assert len(statuses) == 1
        failed = json.loads(statuses[0].read_bytes())
        assert failed['status'] == 'failed' and 'source changed' in failed['error'].lower()
        assert not (statuses[0].parent/'mix.wav').exists()
    else:
        rendered = checked_render(outcome['plan'], tmp_path/'render-report-mutation')
        first_word(value.reports[0])['text'] += '-changed-after-plan'
        with pytest.raises(ValueError, match='(?i)report|evidence'):
            modules.word_execution.verify_observed_word_execution(
                outcome['plan'], rendered, request=value.request, reports=value.reports)


def job_analysis_boundary(tmp_path, monkeypatch, modules, reference, variant):
    from djai.engine import analyze
    produced = []
    def measured(path, **kwargs):
        raw = analyze(path, **{**kwargs, 'use_cache': False})
        report, changed = controlled_report(raw, path, len(produced), reference, variant)
        assert all(any(p == allowed or p.startswith(allowed+'/') for allowed in (
            '/analysis/rhythm', '/analysis/pulse_cycles', '/analysis/lyrics')) for p in changed)
        index = len(produced)
        saved = save(tmp_path/f'job-actual-basic-{index}.json', raw)
        save(tmp_path/f'job-override-lineage-{index}.json', {'purpose': 'software_control_only',
            'original_raw_sha256': pin(saved)[1], 'original_semantic_sha256': digest(raw),
            'controlled_semantic_sha256': digest(report), 'exact_changed_leaf_paths': changed,
            'inference_accuracy_claimed': False})
        produced.append(deepcopy(report))
        return report
    monkeypatch.setattr(modules.mix_job, 'analyze', measured)
    return produced


def core_run(tmp_path, basic_sources, reference, modules, monkeypatch, *, variant, enlarge_fade=False):
    from djai.technique_selection import select_techniques
    from djai.scheduled_render import _validate_plan, render_scheduled_plan
    value = case(tmp_path, basic_sources, reference, variant=variant)
    produced = job_analysis_boundary(tmp_path, monkeypatch, modules, reference, variant)
    selected, rendered, notifications, audits = [], [], [], []
    assert modules.mix_job.select_techniques is select_techniques
    assert modules.mix_job.render_scheduled_plan is render_scheduled_plan
    original_audit = modules.word_execution.verify_observed_word_execution
    def selecting(planning, reports):
        assert len(produced) == 2 and not selected
        actual = select_techniques(planning, reports)
        assert actual['status'] == 'planned'
        assert actual['plan_sha256'] == digest(actual['plan'])
        before = deepcopy(actual)
        chosen = deepcopy(actual)
        if variant == 'terminal_fade':
            # Coherent test-only return from the genuine selector, not a stale
            # evidence failure: preserve original result and reissue real
            # observations/SHA for the deliberately changed fade geometry.
            assert chosen['plan']['master_fade_out_frames'] == RATE//10
            chosen['plan']['master_fade_out_frames'] = RATE//2 if enlarge_fade else RATE//10
            chosen['plan']['planning_evidence']['observed_word_boundaries'] = modules.word_execution.observe_word_plan(
                value.request, produced, chosen['plan'])
            chosen['plan_sha256'] = digest(chosen['plan'])
            _validate_plan(chosen['plan'])
            fade = chosen['plan']['planning_evidence']['observed_word_boundaries']['tracks'][-1]['fade_regions'][-1]
            assert fade['intersection_count'] == (1 if enlarge_fade else 0)
        assert actual == before
        selected.append({'original': before, 'chosen': deepcopy(chosen)})
        return chosen
    def rendering(plan, output):
        assert len(selected) == 1 and not rendered
        result = checked_render(plan, output)
        rendered.append(deepcopy(result))
        return result
    def auditing(plan, result, *, request, reports):
        assert len(rendered) == 1 and Path(result['path']).is_file()
        assert digest(request) == digest(value.request)
        assert [digest(report) for report in reports] == [digest(report) for report in produced]
        audits.append(digest(plan))
        return original_audit(plan, result, request=request, reports=reports)
    monkeypatch.setattr(modules.mix_job, 'select_techniques', selecting)
    monkeypatch.setattr(modules.mix_job, 'render_scheduled_plan', rendering)
    monkeypatch.setattr(modules.word_execution, 'verify_observed_word_execution', auditing)
    result = modules.mix_job.create_mix(value.paths, duration_seconds=30, output_root=tmp_path/'job',
        progress=lambda state: notifications.append((state['status'], state['stage'])))
    # Reach predicates precede the expected semantic success/failure result.
    assert len(produced) == 2 and len(selected) == len(rendered) == 1 and audits
    assert result['render'] == rendered[0] and result['render']['status'] == 'complete'
    assert json.loads(Path(result['manifest_path']).read_bytes()) == result
    assert json.loads(Path(result['planning_path']).read_bytes()) == selected[0]['chosen']
    saved = [json.loads(Path(path).read_bytes()) for path in result['map_paths']]
    assert [digest(report) for report in saved] == [digest(report) for report in produced]
    assert [pin(path)[1] for path in value.paths] == [row['source_sha256'] for row in value.request['tracks']]
    return value, result, selected[0], notifications, audits


def test_real_customer_job_selects_alternative_exit_and_publishes_bound_render(tmp_path, basic_sources, reference, modules, monkeypatch):
    value, result, selection, notifications, audits = core_run(
        tmp_path, basic_sources, reference, modules, monkeypatch, variant='alternate_exit')
    assert result['status'] == 'complete', result.get('error')
    chosen = selection['chosen']['plan']
    word = first_word(value.reports[0])
    assert not word['start_seconds'] < dry_exit(chosen['tracks'][0]) < word['end_seconds']
    assert result['render']['frames'] == 30*RATE and len(audits) == 2
    assert pin(Path(result['render']['path']))[1] == result['render']['output_sha256']
    assert notifications.count(('complete', 'complete')) == 1


@pytest.mark.parametrize('unsafe', [True, False])
def test_real_selector_fade_perturbation_is_audited_before_terminal_publication(tmp_path, basic_sources, reference, modules, monkeypatch, unsafe):
    value, result, selection, notifications, audits = core_run(
        tmp_path, basic_sources, reference, modules, monkeypatch, variant='terminal_fade', enlarge_fade=unsafe)
    if unsafe:
        assert result['status'] == 'failed' and result['failed_at_stage'] == 'rendering'
        assert result['error']['type'] == 'ValueError' and 'word' in result['error']['message'].lower()
        assert result['output_cleanup'] == {'status': 'removed'}
        assert not Path(result['render']['path']).exists() and len(audits) == 1
        assert not any(status == 'complete' for status, stage in notifications)
    else:
        assert result['status'] == 'complete' and len(audits) == 2
        assert pin(Path(result['render']['path']))[1] == result['render']['output_sha256']
        assert notifications.count(('complete', 'complete')) == 1 and 'output_cleanup' not in result
