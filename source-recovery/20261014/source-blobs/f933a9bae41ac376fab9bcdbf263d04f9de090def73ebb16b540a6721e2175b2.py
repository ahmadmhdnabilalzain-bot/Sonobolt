"""Seven genuine library-pipeline controls for paired accepted-word decisions.

Only the explicit basic-report rhythm/word fields are substituted. All sources,
analysis, planner calls, selection, renders, word audits and publication are real.
The independent rational oracle observes estimates, never lyrics/voice truth.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import types

import pytest

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p/'src/djai/__init__.py').is_file() and (p/'pyproject.toml').is_file())
HERE = Path(__file__).resolve().parent
ORIGINAL_HERE = ROOT/'development/paired-word-overlap-tests'
CANDIDATE_HERE = ROOT/'development/paired-word-overlap-repair-v2'
SOURCE_PINS_PIN = (42013, '6c69105556670b32132bf86b9c08c7f5e3bd010968a8aac40c9e712261cc9748')
PROPOSAL_PIN = (48395, '26264123f91a12c7540eabe9e7f481668092d724cd20f5162303167cce4de402')
CANDIDATE_PINS = {
    'word_execution': (15541, '7a5558347aeb8fe361fd10a60931d9fed6129f5d333aeb6fb28b5653f5c90f18'),
    'set_planner': (17497, '9ba0136a9f97d4426e99c0e1c5c4d2b536f7ae1665bdfcde42f34320202e7dd6'),
    'mix_job': (18808, 'd1c80bce4c5bed2e19b60179deabff2bb14a22e2f34025cc71ca9f2461fffa4d'),
}
RATE = 44100
FIXTURE_PATH = ROOT/'tests/test_observed_word_planner.py'
FIXTURE_PIN = (26655, '23a913111cd8e85030f2368ce9f369e1f4b4750560fca820a7b585676b4a770e')
EPOCH_PATH = ROOT/'development/observed-word-fixture-compatibility/FULL-SUITE-COMPATIBILITY-PINS.json'
EPOCH_PIN = (37734, 'd97b16f62746b85fb0bc29a09aaed609324801cacdb5e2455a72eccbd4ccad42')
ORIGINAL_PINS = {
    'set_planner': (13984, 'b833d6dcf7e4ee1992ba2cee52b93fb7fb27778d13733548cc627cdbf07beb22'),
    'word_execution': (7665, 'c86a6d70b61eb464a7865efeafe01c6fd47922fed3f28afa0943190e8194164c'),
}


def pinned(path, expected):
    raw = path.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == expected, str(path)
    return raw


# This immutable imported file defines fixtures only; it imports no project code
# and creates no media until root explicitly executes pytest.
fixture_bytes = pinned(FIXTURE_PATH, FIXTURE_PIN)
spec = importlib.util.spec_from_file_location('_paired_word_original_fixture', FIXTURE_PATH)
f = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = f
exec(compile(fixture_bytes, str(FIXTURE_PATH), 'exec'), f.__dict__)
reference = f.reference
basic_sources = f.basic_sources


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    manifest = json.loads(pinned(EPOCH_PATH, EPOCH_PIN))['files']
    closure = json.loads(pinned(HERE/'SOURCE-PINS.json', SOURCE_PINS_PIN))['files']
    original_test_bytes = Path(__file__).read_bytes()
    def verify():
        pinned(HERE/'SOURCE-PINS.json', SOURCE_PINS_PIN)
        assert Path(__file__).read_bytes() == original_test_bytes
        for name, row in closure.items():
            pinned(ROOT/name, (row['bytes'], row['sha256']))
        for name, row in manifest.items():
            pinned(ROOT/name, (row['bytes'], row['sha256']))
        expected = {name for name in manifest if name.startswith('src/djai/') and name.endswith('.py')}
        assert len(expected) == 114
        assert {p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')} == expected
        pinned(FIXTURE_PATH, FIXTURE_PIN)
    verify()
    try:
        yield
    finally:
        # All function-scoped subject monkeypatches have been restored first.
        verify()


@pytest.fixture
def modules(monkeypatch, source_epoch):
    # Admit every candidate buffer before importing any private subject.
    pinned(CANDIDATE_HERE/'SOURCE-PROPOSAL.json', PROPOSAL_PIN)
    candidate_buffers = {name: pinned(CANDIDATE_HERE/(name+'.py'), identity)
                         for name, identity in CANDIDATE_PINS.items()}
    canonical = {}
    for name in ('cache', 'contracts', 'engine', 'mix_instructions', 'mix_request',
                 'scheduled_render', 'automatic_analysis', 'performance_contract',
                 'technique_selection', 'cut_boundaries', 'mix_execution'):
        module = importlib.import_module('djai.'+name)
        assert Path(module.__file__).resolve() == (ROOT/'src/djai'/(name+'.py')).resolve()
        canonical[name] = module
    package = 'djai._paired_green_subject'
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
    # Exact old planner/observer remain witnesses in a separate test namespace.
    package = 'djai._paired_original_witness'
    shell = types.ModuleType(package)
    shell.__path__ = [str(ROOT/'src/djai')]
    monkeypatch.setitem(sys.modules, package, shell)
    for name in ('contracts', 'mix_instructions', 'cut_boundaries', 'cache',
                 'performance_contract', 'scheduled_render'):
        monkeypatch.setitem(sys.modules, package+'.'+name, canonical[name])
    originals = {}
    for name in ('word_execution', 'set_planner'):
        path = ORIGINAL_HERE/'originals'/(name+'.py.txt')
        raw = pinned(path, ORIGINAL_PINS[name])
        name_spec = importlib.util.spec_from_loader(package+'.'+name, loader=None)
        module = importlib.util.module_from_spec(name_spec)
        module.__file__ = str(path)
        monkeypatch.setitem(sys.modules, name_spec.name, module)
        exec(compile(raw, str(path), 'exec'), module.__dict__)
        originals[name] = module
    try:
        yield types.SimpleNamespace(**loaded, original_planner=originals['set_planner'],
                                    original_word=originals['word_execution'])
    finally:
        pinned(CANDIDATE_HERE/'SOURCE-PROPOSAL.json', PROPOSAL_PIN)
        for name, identity in CANDIDATE_PINS.items():
            assert pinned(CANDIDATE_HERE/(name+'.py'), identity) == candidate_buffers[name]
        for name, identity in ORIGINAL_PINS.items():
            pinned(ORIGINAL_HERE/'originals'/(name+'.py.txt'), identity)


def pairs(report):
    return [(word['start_seconds'], word['end_seconds'])
            for window in report['analysis'].get('lyrics', {}).get('windows', [])
            if window.get('status') in (None, 'transcribed_candidate')
            for segment in window.get('segments', []) if segment.get('status') in (None, 'estimated')
            for word in segment.get('words', [])]


def rational(value):
    # Match the actual JSON-decoded binary number, not a decimal reinterpretation.
    return Fraction(value)


def merged(intervals):
    result = []
    for start, end in sorted(intervals):
        if start >= end:
            continue
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(result[-1][1], end))
        else:
            result.append((start, end))
    return result


def oracle(plan, reports):
    """Independent finite control oracle; no candidate observation helper calls."""
    assert len(plan['transitions']) == 1
    edge = plan['transitions'][0]
    assert edge['technique'] == 'bass_exchange'
    tracks = {row['track_id']: row for row in plan['tracks']}
    by_source = {report['source']['sha256']: report for report in reports}
    first, last = Fraction(edge['start_frame']), Fraction(edge['start_frame']+edge['frames'])
    projected, coverage = [], []
    for identity in (edge['outgoing_track_id'], edge['incoming_track_id']):
        track = tracks[identity]
        report = by_source[track['source_sha256']]
        def frame(time):
            return track['start_frame']+(rational(time)-rational(track['source_start_seconds']))*RATE/rational(track['tempo_multiplier'])
        projected.append(merged((max(first, frame(a)), min(last, frame(b))) for a, b in pairs(report)))
        regions = [(segment['start_seconds'], segment['end_seconds'])
                   for window in report['analysis'].get('lyrics', {}).get('windows', [])
                   if window.get('status') in (None, 'transcribed_candidate')
                   for segment in window.get('segments', [])
                   if segment.get('status') in (None, 'estimated') and segment.get('words')]
        rows = merged((max(first, frame(a)), min(last, frame(b))) for a, b in regions)
        coverage.append(sum((b-a for a, b in rows), Fraction()))
    intersections = merged((max(a, c), min(b, d))
                           for a, b in projected[0] for c, d in projected[1])
    total = sum((b-a for a, b in intersections), Fraction())
    return {'frames': total, 'pieces': len(intersections), 'projected': projected,
            'covered': coverage, 'unknown': [last-first-n for n in coverage],
            'first': first, 'last': last}


def check_record(plan, reports, *, required):
    observed = oracle(plan, reports)
    holder = plan['planning_evidence']['observed_word_boundaries']
    expected_reports = {row['track_id']: f.digest(next(report for report in reports
                        if report['source']['sha256'] == row['source_sha256'])) for row in plan['tracks']}
    assert holder['report_sha256_by_track_id'] == expected_reports
    record = holder.get('paired_overlaps')
    if record is None:
        assert not required, 'Actual completed plan lacks paired accepted-word observations.'
        return observed
    assert record['policy'] == 'observed-paired-word-bass-overlap-v1'
    assert record['status'] == 'accepted_estimate_observations' and len(record['transitions']) == 1
    item = record['transitions'][0]
    assert item['transition_index'] == 0 and item['technique'] == 'bass_exchange'
    edge = plan['transitions'][0]
    assert item['outgoing_track_id'] == edge['outgoing_track_id']
    assert item['incoming_track_id'] == edge['incoming_track_id']
    assert (item['output_start_frame'], item['output_end_frame']) == (observed['first'], observed['last'])
    def fraction(row):
        value = Fraction(row['numerator'], row['denominator'])
        assert row == {'numerator': value.numerator, 'denominator': value.denominator}
        return value
    assert fraction(item['paired_duration_frames']) == observed['frames']
    assert item['paired_duration_seconds'] == float(observed['frames']/RATE)
    assert item['positive_pair_union_piece_count'] == observed['pieces']
    assert item['coverage_status'] == ('estimated' if observed['unknown'] == [0, 0] else 'unknown')
    assert len(item['source_regions']) == 2
    for index, region in enumerate(item['source_regions']):
        role = ('outgoing', 'incoming')[index]
        track = next(t for t in plan['tracks'] if t['track_id'] == edge[role+'_track_id'])
        report = next(r for r in reports if r['source']['sha256'] == track['source_sha256'])
        assert region['role'] == role and region['track_id'] == track['track_id']
        assert region['source_sha256'] == track['source_sha256']
        assert region['start_seconds'] == track['source_start_seconds']+(edge['start_frame']-track['start_frame'])/RATE*track['tempo_multiplier']
        assert region['end_seconds'] == track['source_start_seconds']+(edge['start_frame']+edge['frames']-track['start_frame'])/RATE*track['tempo_multiplier']
        assert fraction(region['covered_duration_frames']) == observed['covered'][index]
        assert fraction(region['unknown_duration_frames']) == observed['unknown'][index]
        assert region['accepted_word_interval_count'] == sum(
            a < region['end_seconds'] and b > region['start_seconds'] for a, b in pairs(report))
    return observed


def install_control(monkeypatch, variant):
    original = f.controlled_report
    config = {'pairs': [[[15.25, 15.75], [15.5, 15.75]], [[.25, .75], [.4, .6]]],
              'coverage': [[0., 24.], [0., 24.]], 'periods': (.5, .5)}
    if variant == 'touch':
        config['pairs'] = [[[15.25, 15.75]], [[.75, 1.25]]]
    elif variant == 'one_sided':
        config['pairs'] = [[[15.25, 15.75]], [[3., 3.5]]]
    elif variant == 'unknown_alternative':
        config['coverage'][0] = [15., 17.]
    elif variant == 'positive_unknown':
        config['coverage'][0] = [0., 2.]
    elif variant == 'tempo':
        config['periods'] = (.51, .43)
    elif variant == 'selector_intrusion':
        config['pairs'] = [[[14.25, 14.75]], [[.25, .75]]]
    def controlled(raw, path, index, reference, unused_variant, **kwargs):
        from djai.contracts import validate_report
        report, unused = original(raw, path, index, reference, 'standard', periods=config['periods'])
        first, last = config['coverage'][index]
        words = [{'start_seconds': a, 'end_seconds': b, 'text': f'fictional-control-{index}-{j}',
                  'score_kind': 'uncalibrated_model'} for j, (a, b) in enumerate(config['pairs'][index])]
        report['analysis']['lyrics']['windows'] = [{'status': 'transcribed_candidate',
            'start_seconds': first, 'end_seconds': last,
            'segments': [{'status': 'estimated', 'start_seconds': first, 'end_seconds': last, 'words': words}]}]
        validate_report(report)
        return report, f.changed_paths(raw, report)
    monkeypatch.setattr(f, 'controlled_report', controlled)
    return config


def nearby_placement(planning, value, modules, *, original_observer=False):
    """Disclosed 16-second original-pulse construction, validated by real APIs."""
    from djai.scheduled_render import _validate_plan
    result = deepcopy(planning)
    plan = result['plan']
    assert plan['plan_schema_version'] == 'scheduled-performance-plan-v1'
    assert [row['tempo_multiplier'] for row in plan['tracks']] == [1., 1.]
    assert [row['source_start_seconds'] for row in plan['tracks']] == [0., 0.]
    first, second = plan['tracks']
    first['frames'] = 16*RATE
    second.update(start_frame=14*RATE, frames=16*RATE)
    plan['transitions'][0].update(start_frame=14*RATE, frames=2*RATE)
    row = plan['planning_evidence']['tracks'][0]
    row.update(exit_source_pulse_index=32, transition_max_pulse_residual_seconds=0.)
    assert value.reports[0]['analysis']['rhythm']['beats_seconds'][32] == 16.
    assert value.reports[0]['analysis']['rhythm']['beats_seconds'][28] == 14.
    observer = modules.original_word if original_observer else modules.word_execution
    plan['planning_evidence']['observed_word_boundaries'] = observer.observe_word_plan(value.request, value.reports, plan)
    result['plan_sha256'] = f.digest(plan)
    _validate_plan(plan)
    return result


def run_core(tmp_path, basic_sources, reference, modules, monkeypatch, variant):
    from djai.technique_selection import select_techniques
    from djai.scheduled_render import render_scheduled_plan, _validate_plan
    config = install_control(monkeypatch, variant)
    value = f.case(tmp_path, basic_sources, reference, variant=variant, periods=config['periods'])
    baseline = modules.original_planner.plan_mix(value.request, value.reports)
    assert baseline['status'] == 'planned' and baseline['plan_sha256'] == f.digest(baseline['plan'])
    if variant == 'tempo':
        # Derive independent fictional times from the actual original transform;
        # then revalidate the same genuine original schedule with those reports.
        first_frame = baseline['plan']['transitions'][0]['start_frame']
        for index, track in enumerate(baseline['plan']['tracks']):
            assert track['tempo_multiplier'] != 1.
            config['pairs'][index] = [[track['source_start_seconds']+
                (first_frame/RATE+offset-track['start_frame']/RATE)*track['tempo_multiplier']
                for offset in (.25, .75)]]
        for index, (path, raw_row) in enumerate(zip(value.paths, basic_sources)):
            report, changed = f.controlled_report(raw_row[1], path, index, reference, variant)
            value.reports[index] = report
            f.save(tmp_path/f'controlled-report-{index}.json', report)
            f.save(tmp_path/f'lineage-{index}.json', {'purpose':'software_control_only',
                'original_raw_bytes':raw_row[2][0], 'original_raw_sha256':raw_row[2][1],
                'original_semantic_sha256':f.digest(raw_row[1]), 'controlled_semantic_sha256':f.digest(report),
                'exact_changed_leaf_paths':changed, 'inference_accuracy_claimed':False})
        repeated = modules.original_planner.plan_mix(value.request, value.reports)
        assert repeated['status'] == 'planned' and repeated['plan']['tracks'] == baseline['plan']['tracks']
        baseline = repeated
    else:
        assert f.dry_exit(baseline['plan']['tracks'][0]) == 17.
        assert baseline['plan']['transitions'][0]['start_frame'] == 15*RATE
    _validate_plan(baseline['plan'])
    baseline_observation = oracle(baseline['plan'], value.reports)
    if variant in ('paired', 'unknown_alternative'):
        alternative = nearby_placement(baseline, value, modules, original_observer=True)
        assert oracle(alternative['plan'], value.reports)['frames'] == 0
        if variant == 'paired':
            # This is a genuine rendered feasibility witness, not a fake planner
            # result returned to create_mix. Main job below uses its real solver.
            feasible = f.checked_render(alternative['plan'], tmp_path/'nearby-feasibility')
            modules.original_word.verify_observed_word_execution(
                alternative['plan'], feasible, request=value.request, reports=value.reports)
            assert feasible['frames'] == 30*RATE
        else:
            assert oracle(alternative['plan'], value.reports)['unknown'][0] == RATE
    produced = f.job_analysis_boundary(tmp_path, monkeypatch, modules, reference, variant)
    chosen, rendered, audits, notifications = [], [], [], []
    assert modules.mix_job.select_techniques is select_techniques
    assert modules.mix_job.render_scheduled_plan is render_scheduled_plan
    original_audit = modules.word_execution.verify_observed_word_execution
    def selecting(planning, reports):
        assert len(produced) == 2 and not chosen
        # Real analysis elapsed/resource fields naturally differ between runs.
        # Retain both full original epochs and compare only explicit controls;
        # the incumbent below is computed from this job's exact full reports.
        for prior, current in zip(value.reports, produced):
            assert current['source']['sha256'] == prior['source']['sha256']
            for name in ('rhythm', 'pulse_cycles', 'lyrics'):
                assert current['analysis'][name] == prior['analysis'][name]
        actual_baseline = modules.original_planner.plan_mix(value.request, deepcopy(produced))
        assert actual_baseline['status'] == 'planned'
        assert actual_baseline['plan']['tracks'] == baseline['plan']['tracks']
        original = deepcopy(planning)
        actual = select_techniques(planning, reports)
        assert planning == original and actual['status'] == 'planned'
        assert actual['plan_sha256'] == f.digest(actual['plan'])
        assert actual['plan']['transitions'][0]['technique'] == 'bass_exchange'
        selected = deepcopy(actual)
        if variant == 'selector_intrusion':
            assert oracle(actual['plan'], produced)['frames'] == 0
            assert f.dry_exit(actual['plan']['tracks'][0]) == 17.
            selected = nearby_placement(actual, types.SimpleNamespace(
                request=value.request, reports=produced), modules)
            assert oracle(selected['plan'], produced)['frames'] == RATE/2
        chosen.append({'original_baseline': actual_baseline,
                       'before_selector': original, 'genuine_selector': deepcopy(actual),
                       'returned': deepcopy(selected)})
        f.save(tmp_path/'selector-boundary.json', {'purpose':'software_control_only', **chosen[0]})
        return selected
    def rendering(plan, destination):
        assert len(chosen) == 1 and not rendered
        _validate_plan(plan)
        actual = f.checked_render(plan, destination)
        rendered.append(deepcopy(actual))
        status = json.loads((Path(actual['path']).parent/'status.json').read_bytes())
        assert status['status'] == 'complete'
        return actual
    def auditing(plan, result, *, request, reports, **authority):
        assert len(rendered) == 1 and Path(result['path']).is_file()
        assert f.digest(request) == f.digest(value.request)
        assert [f.digest(row) for row in reports] == [f.digest(row) for row in produced]
        audits.append({'plan_sha256':f.digest(plan), 'paired':oracle(plan, reports)})
        return original_audit(plan, result, request=request, reports=reports, **authority)
    monkeypatch.setattr(modules.mix_job, 'select_techniques', selecting)
    monkeypatch.setattr(modules.mix_job, 'render_scheduled_plan', rendering)
    monkeypatch.setattr(modules.word_execution, 'verify_observed_word_execution', auditing)
    result = modules.mix_job.create_mix(value.paths, duration_seconds=30, output_root=tmp_path/'job',
        progress=lambda state: notifications.append((state['status'], state['stage'])))
    assert len(produced) == 2 and len(chosen) == len(rendered) == 1 and audits
    assert result['render'] == rendered[0] and rendered[0]['status'] == 'complete'
    assert rendered[0]['frames'] == 30*RATE and rendered[0]['completed_preparations'] == 2
    assert json.loads(Path(result['manifest_path']).read_bytes()) == result
    assert json.loads(Path(result['planning_path']).read_bytes()) == chosen[0]['returned']
    assert [f.digest(json.loads(Path(path).read_bytes())) for path in result['map_paths']] == [f.digest(row) for row in produced]
    assert [f.pin(path)[1] for path in value.paths] == [row['source_sha256'] for row in value.request['tracks']]
    return types.SimpleNamespace(value=value, baseline=chosen[0]['original_baseline'], baseline_observation=baseline_observation,
        result=result, selection=chosen[0], plan=chosen[0]['returned']['plan'], reports=produced,
        audits=audits, notifications=notifications)


def complete(run):
    assert run.result['status'] == 'complete', run.result.get('error')
    assert len(run.audits) == 2 and run.notifications.count(('complete', 'complete')) == 1
    assert f.pin(Path(run.result['render']['path']))[1] == run.result['render']['output_sha256']
    assert 'output_cleanup' not in run.result


def test_connected_choice_reduces_strict_paired_union_on_feasible_original_pulses(tmp_path, basic_sources, reference, modules, monkeypatch):
    run = run_core(tmp_path, basic_sources, reference, modules, monkeypatch, 'paired')
    complete(run)
    assert run.baseline_observation['frames'] == RATE/2 and run.baseline_observation['pieces'] == 1
    assert run.baseline_observation['covered'] == [2*RATE, 2*RATE]
    actual = oracle(run.plan, run.reports)
    assert actual['frames'] == 0, 'Fair baseline still places simultaneous accepted words in its bass blend.'
    assert run.plan['tracks'] != run.baseline['plan']['tracks']
    assert [t['source_start_seconds'] for t in run.plan['tracks']] == [0., 0.]
    check_record(run.plan, run.reports, required=True)


def test_exact_endpoint_contact_keeps_genuine_fair_placement(tmp_path, basic_sources, reference, modules, monkeypatch):
    run = run_core(tmp_path, basic_sources, reference, modules, monkeypatch, 'touch')
    complete(run)
    observed = oracle(run.plan, run.reports)
    assert run.plan['tracks'] == run.baseline['plan']['tracks']
    assert observed['projected'][0][-1][1] == observed['projected'][1][0][0]
    assert observed['frames'] == 0 and observed['pieces'] == 0 and observed['unknown'] == [0, 0]
    check_record(run.plan, run.reports, required=False)


def test_one_sided_words_keep_covered_observation_without_voice_absence_claim(tmp_path, basic_sources, reference, modules, monkeypatch):
    run = run_core(tmp_path, basic_sources, reference, modules, monkeypatch, 'one_sided')
    complete(run)
    observed = oracle(run.plan, run.reports)
    assert run.plan['tracks'] == run.baseline['plan']['tracks']
    assert observed['projected'][0] and observed['projected'][1] == []
    assert observed['frames'] == 0 and observed['unknown'] == [0, 0]
    selection = run.plan['planning_evidence']['technique_selection']['decisions'][0]
    assert all(row['voice_absence_established'] is False for row in selection['voice_observations'])
    check_record(run.plan, run.reports, required=False)


def test_unknown_zero_alternative_does_not_outrank_covered_incumbent(tmp_path, basic_sources, reference, modules, monkeypatch):
    run = run_core(tmp_path, basic_sources, reference, modules, monkeypatch, 'unknown_alternative')
    complete(run)
    assert run.baseline_observation['unknown'] == [0, 0]
    assert run.baseline_observation['frames'] == RATE/2
    assert run.plan['tracks'] == run.baseline['plan']['tracks']
    assert oracle(run.plan, run.reports)['frames'] == RATE/2
    check_record(run.plan, run.reports, required=False)


def test_positive_pair_outside_coverage_survives_unknown_observation(tmp_path, basic_sources, reference, modules, monkeypatch):
    run = run_core(tmp_path, basic_sources, reference, modules, monkeypatch, 'positive_unknown')
    complete(run)
    assert run.plan['tracks'] == run.baseline['plan']['tracks']
    observed = oracle(run.plan, run.reports)
    assert observed['unknown'] == [2*RATE, 0] and observed['frames'] == RATE/2
    cuts = run.plan['planning_evidence']['observed_word_boundaries']['tracks'][0]['cut_observations']['cuts']
    assert cuts[1]['words']['status'] == 'unknown' and cuts[1]['words']['count'] is None
    check_record(run.plan, run.reports, required=True)


def test_nonunit_tempo_uses_actual_integer_placement_and_native_projection(tmp_path, basic_sources, reference, modules, monkeypatch):
    run = run_core(tmp_path, basic_sources, reference, modules, monkeypatch, 'tempo')
    complete(run)
    assert all(t['tempo_multiplier'] != 1. for t in run.baseline['plan']['tracks'])
    baseline = run.baseline_observation
    assert float(baseline['frames']/RATE) == pytest.approx(.5, abs=1e-12)
    first_native = pairs(run.reports[0])[0]
    second_native = pairs(run.reports[1])[0]
    assert min(first_native[1], second_native[1]) <= max(first_native[0], second_native[0])
    assert any(Fraction(t['frames'], RATE)*Fraction(t['tempo_multiplier']) !=
               Fraction(run.reports[i]['analysis']['rhythm']['beats_seconds'][run.baseline['plan']['planning_evidence']['tracks'][i]['exit_source_pulse_index']])
               for i, t in enumerate(run.baseline['plan']['tracks'][:-1]))
    assert oracle(run.plan, run.reports)['frames'] == 0, 'Native intervals were not compared on their actual common output clock.'
    check_record(run.plan, run.reports, required=True)


def test_real_selector_geometry_intrusion_is_retracted_after_actual_render(tmp_path, basic_sources, reference, modules, monkeypatch):
    run = run_core(tmp_path, basic_sources, reference, modules, monkeypatch, 'selector_intrusion')
    assert oracle(run.selection['before_selector']['plan'], run.reports)['frames'] == 0
    assert oracle(run.selection['genuine_selector']['plan'], run.reports)['frames'] == 0
    assert run.audits[0]['paired']['frames'] == RATE/2
    assert run.result['status'] == 'failed' and run.result['failed_at_stage'] == 'rendering'
    assert run.result['error']['type'] == 'ValueError' and 'pair' in run.result['error']['message'].lower()
    assert run.result['output_cleanup'] == {'status':'removed'}
    assert not Path(run.result['render']['path']).exists() and len(run.audits) == 1
    assert not any(status == 'complete' for status, stage in run.notifications)
