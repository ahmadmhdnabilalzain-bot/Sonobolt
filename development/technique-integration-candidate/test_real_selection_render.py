"""Optional actual selection-to-DSP gates; analyzer evidence stays synthetic.

These tests require a parent-granted guarded FFmpeg/EBU slot. They do not load
detectors, use artist reference audio, or establish musical quality.
"""
from copy import deepcopy
import os
from pathlib import Path
import time

import numpy as np
import pytest
import soundfile as sf

from djai.cache import file_hash
from djai.performance_contract import verify_performance_execution
from djai.scheduled_render import render_scheduled_plan

from _djai_technique_integration_harness import make_case, assert_selected_publication, RATE


pytestmark = pytest.mark.skipif(os.environ.get('DJAI_TECHNIQUES_REAL') != '1',
    reason='Actual FFmpeg/EBU execution requires a parent-granted guarded slot.')


@pytest.mark.parametrize('count,profile,expected', [(2, 'scratch', ['scratch']),
                                                  (3, 'cut', ['cut_exchange', 'echo'])])
def test_public_job_selects_and_executes_real_controls_with_exact_global_audio(
        tmp_path, monkeypatch, count, profile, expected):
    job, paths, duration, old_ctx, calls = make_case(tmp_path, monkeypatch,
        count=count, profile=profile, real_renderer=True)
    # Real audio processing uses the original finite wall-clock policy; no fake
    # clock is used for this optional gate. The enclosing test runner owns hard
    # process-tree supervision and memory admission, as for existing real tests.
    from djai.mix_execution import ExecutionContext
    started = time.monotonic()
    ctx = ExecutionContext(started_monotonic=started, deadline_monotonic=started+600,
                           supervisor_guard=lambda: None)
    result = job.create_mix(paths, duration_seconds=duration, instructions='keep upload order',
                            output_root=tmp_path/'selected', execution_context=ctx)
    assert_selected_publication(result, calls, expected)
    plan = result['planning']['plan']
    rendered = result['render']
    verify_performance_execution(plan, rendered)
    assert rendered['gain_application_count'] == 1
    assert rendered['true_peak_publication']['published']['true_peak_dbfs'] <= -1.1
    assert all(row['preparation']['method'].startswith('FFmpeg') for row in rendered['tracks'])
    assert all(file_hash(Path(row['source_path'])) == row['source_sha256'] for row in plan['tracks'])
    info = sf.info(rendered['path'])
    assert info.frames == round(duration*RATE) and info.samplerate == RATE and info.channels == 2
    with sf.SoundFile(rendered['path']) as stream:
        for block in stream.blocks(blocksize=8192, dtype='float64', always_2d=True):
            assert np.isfinite(block).all()

    # Compare against exactly the same real schedule with its original bass
    # exchanges. This baseline is a measurement control, not an injected chosen
    # plan for the customer-path run above.
    baseline = deepcopy(plan)
    baseline['plan_schema_version'] = 'scheduled-performance-plan-v1'
    baseline.pop('effect_automation', None)
    baseline['transitions'] = [{key: edge[key] for key in
        ('outgoing_track_id', 'incoming_track_id', 'start_frame', 'frames')} | {'technique': 'bass_exchange'}
        for edge in baseline['transitions']]
    baseline['planning_evidence'].pop('technique_selection')
    ctx.guard()
    comparison = render_scheduled_plan(baseline, tmp_path/'baseline')
    ctx.guard()
    assert comparison['status'] == 'complete', comparison.get('error')
    assert comparison['frames'] == rendered['frames']
    verify_performance_execution(baseline, comparison)
    for index, edge in enumerate(plan['transitions']):
        control = next((row for row in plan.get('effect_automation', [])
                        if row['transition_index'] == index), None)
        begin = control['start_frame'] if control else edge['start_frame']
        end = control['output_end_frame'] if control else edge['start_frame']+edge['frames']
        with sf.SoundFile(rendered['path']) as selected_stream, sf.SoundFile(comparison['path']) as baseline_stream:
            selected_stream.seek(begin); baseline_stream.seek(begin)
            selected = selected_stream.read(end-begin, dtype='float64', always_2d=True)
            ordinary = baseline_stream.read(end-begin, dtype='float64', always_2d=True)
        assert len(selected) == end-begin
        assert float(np.sqrt(np.mean((selected-ordinary)**2))) > 1e-5

    # Every source has a solo audible window between its two overlap edges.
    # This verifies nonzero contribution rather than only ID presence in JSON.
    for index, track in enumerate(plan['tracks']):
        begin = (plan['transitions'][index-1]['start_frame']+plan['transitions'][index-1]['frames']
                 if index else track['start_frame'])+RATE//4
        end = min(begin+RATE//4, plan['transitions'][index]['start_frame'] if index < len(plan['transitions'])
                  else track['start_frame']+track['frames']-RATE//4)
        assert begin < end
        with sf.SoundFile(rendered['path']) as stream:
            stream.seek(begin)
            audio = stream.read(end-begin, dtype='float64', always_2d=True)
        assert float(np.sqrt(np.mean(audio**2))) > .005
    ctx.check_deadline()
