"""Prospective natural refusal and neutral arithmetic; no natural truth fixture.

The actual pair record stays an observation, with its historical producer
paths untouched. Composed sources exercise the genuine create_mix boundary
separately; they do not confer musical qualification on the actual pair.
"""
from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
import time

import pytest
from . import controlled_sources as f


def actual_pair():
    record = json.loads((Path(__file__).parents[1]/'evidence/prepared-natural-diagnostic.json').read_bytes())
    coordinate_q = json.loads((Path(__file__).parents[1]/'evidence/native-coordinate-qualification.json').read_bytes())
    tracks = []
    reports = []
    for i, entry in enumerate(record['source_entries']):
        source = entry['prepared_entry']['original_source']
        original = coordinate_q['tracks'][i]['source_reference']
        assert (original['path'], original['sha256']) == (source['path'], source['sha256'])
        tracks.append({'track_id': str(i), 'source_path': source['path'],
                       'source_sha256': source['sha256'], 'source_bytes': original['bytes']})
        # A semantic binding control, not a reconstructed automatic report.
        reports.append({'source': deepcopy(source), 'scope': 'observation_binding_only'})
    return record, {'tracks': tracks, 'target_frames': 75*44100}, reports


def test_actual_unqualified_pair_cannot_compile_positive_contract(subjects):
    _, prepared, _ = subjects
    from djai.prepared_set.natural_contract import compile_natural_entry
    record, request, reports = actual_pair()
    # Lengths come from the separately earned coordinate Q, not a reconstructed
    # historical field or an audio read in this metadata-only control.
    result = compile_natural_entry(request, reports, record)
    assert result['status'] == 'unsupported' and result['refuse_playable_output'] is True
    assert result['natural_observations'] == record
    assert result['prepared_entry_count'] == 2 and result['render_authorized'] is False
    assert all(p['status'] == 'conditional_observed_cycles_only' for p in result['conditional_coordinate_plans'])
    assert all(set(p['prefixes']) == {'4','5','6','7','8'} for p in result['conditional_coordinate_plans'])
    assert set(result['missing_authorities']) == set(prepared.natural_contract.REQUIRED_ROLES)
    assert result['policy_reference'] is None and result['new_worker_calls'] == 0
    assert all(not e['prepared_entry']['musical_entry_qualified'] for e in record['source_entries'])


def test_caller_qualified_flags_and_test_purpose_do_not_admit_natural(subjects):
    from djai.prepared_set.natural_contract import compile_natural_entry
    record, request, reports = actual_pair()
    record.update(qualified=True, status='qualified_natural_geometry_and_components',
                  purpose='independently_composed_TEST_only', render_authorized=True)
    result = compile_natural_entry(request, reports, record)
    assert result['status'] == 'unsupported' and result['render_authorized'] is False
    assert result['natural_observations'] == record and result['policy_reference'] is None


def test_natural_source_substitution_refuses_before_planning(subjects):
    from djai.prepared_set.natural_contract import compile_natural_entry
    record, request, reports = actual_pair()
    record['source_entries'][1]['prepared_entry']['original_source']['sha256'] = '0'*64
    with pytest.raises(ValueError, match='another original'):
        compile_natural_entry(request, reports, record)


def test_neutral_ramp_uses_midpoint_ratios_and_preserves_varied_cycles(subjects):
    from djai.prepared_set.natural_clock import ramp_frames, observed_cycle_prefixes
    source = [0, 29400, 58800, 88200, 117600]
    # Independent exact midpoint integral, including individual rounding.
    expected = [300000]
    cumulative = Fraction(0)
    for i in range(4):
        ratio = Fraction(1) + (Fraction(91,90)-1)*Fraction(2*i+1,8)
        cumulative += Fraction(29400)/ratio
        expected.append(300000+round(cumulative))
    assert ramp_frames(source, [1,1], [91,90], output_start=300000) == expected
    boundaries = [0, 300, 700, 1000, 1400, 1700, 2100, 2400, 2800]
    prefixes = observed_cycle_prefixes(boundaries, start_frame=0, end_frame=2800)
    assert prefixes['5']['source_end_frame'] == 1700 and prefixes['7']['source_end_frame'] == 2400
    assert prefixes['8']['observed_cycle_frames'] == boundaries
    assert all(p['physical_bars_qualified'] is False for p in prefixes.values())
    with pytest.raises(ValueError):
        observed_cycle_prefixes(boundaries[:-1], start_frame=0, end_frame=2800)


def test_genuine_create_mix_natural_branch_refuses_without_ordinary_fallback(subjects, tmp_path):
    job, prepared, _ = subjects
    from djai.automatic_analysis import LocalAdapters
    from djai.mix_execution import ExecutionContext
    (tmp_path/'originals').mkdir()
    rows = f.make_sources(tmp_path/'originals')[:2]
    original = f.raw(rows)
    started = time.monotonic()
    import psutil
    pid = os.getpid(); birth = psutil.Process(pid).create_time()
    def supervisor():
        process = psutil.Process(pid)
        assert process.create_time() == birth and process.is_running()
        assert sum(p.memory_info().rss for p in [process,*process.children(recursive=True)] if p.is_running()) <= 3072*1024**2
        assert psutil.virtual_memory().available >= 256*1024**2
    context = ExecutionContext(started_monotonic=started, deadline_monotonic=started+600, supervisor_guard=supervisor)
    class Unavailable(LocalAdapters):
        def discover(self, branch):
            return None
    original_analysis = job.analyze_automatic
    original_pair_analysis = job.analyze_automatic_pair
    original_observer = prepared.observe_entry_evidence
    original_planner = job.plan_mix
    analysis_calls = []; fallback = []
    def analyze(path, **kwargs):
        analysis_calls.append(str(Path(path).resolve()))
        return original_analysis(path, **kwargs, adapters=Unavailable())
    def analyze_pair(paths, **kwargs):
        analysis_calls.extend(str(Path(path).resolve()) for path in paths)
        return original_pair_analysis(paths, **kwargs, adapters=Unavailable())
    def observe(request, reports, folder):
        return {'schema': 'natural-prepared-entry-evidence-v1',
                'purpose': 'natural_observation_and_independent_qualification',
                'status': 'observed_only', 'source_entries': [
                    {'source_reference': {'path': t['source_path'], 'bytes': t['source_bytes'], 'sha256': t['source_sha256']},
                     'report_semantic_sha256': prepared.C._digest(r),
                     'meter': None, 'residual_voice_absence': None, 'wet_tail_authority': 'unknown'}
                    for t,r in zip(request['tracks'], reports)],
                'uncertainty': {'meter_alternatives': [3,4], 'voice_absence': 'unqualified'}}
    def forbidden(request, reports):
        fallback.append(True)
        raise AssertionError('Unsupported natural evidence reached ordinary planner.')
    job.analyze_automatic = analyze; job.analyze_automatic_pair = analyze_pair
    prepared.observe_entry_evidence = observe; job.plan_mix = forbidden
    try:
        result = job.create_mix([r['source']['path'] for r in rows], duration_seconds=75,
                                output_root=tmp_path/'output', execution_context=context)
        assert result['status'] == 'unsupported', result.get('error')
        assert analysis_calls == [r['source']['path'] for r in rows] and fallback == []
        policy = result['prepared_entry_policy']
        assert policy['refuse_playable_output'] is True
        compiled = policy['policy_observation']
        assert compiled['purpose'] == 'natural_prepared_entry_contract'
        assert compiled['natural_observations']['uncertainty']['meter_alternatives'] == [3,4]
        assert compiled['render_authorized'] is False and 'render' not in result
        assert not list(Path(result['output_directory']).rglob('*.wav'))
    finally:
        job.analyze_automatic = original_analysis; job.analyze_automatic_pair = original_pair_analysis
        prepared.observe_entry_evidence = original_observer; job.plan_mix = original_planner
        assert f.raw(rows) == original
        context.guard(); context.verify_dependencies()
