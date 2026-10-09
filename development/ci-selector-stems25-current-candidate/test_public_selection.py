"""RED at actual public create_mix; actual planner/controls/receipts, synthetic evidence."""
from copy import deepcopy
from pathlib import Path

import pytest

from djai.set_planner import plan_mix
from djai.mix_request import prepare_mix_request

from _djai_technique_integration_harness import make_case, kinds, digest, read, assert_selected_publication


@pytest.mark.parametrize('profile,expected', [('cut', 'cut_exchange'), ('echo', 'echo'), ('scratch', 'scratch')])
def test_supervised_public_job_selects_then_renders_and_persists_controls(tmp_path, monkeypatch, profile, expected):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch, profile=profile)
    result = job.create_mix(paths, duration_seconds=duration, instructions='keep upload order',
                            output_root=tmp_path/'jobs', execution_context=ctx)
    assert_selected_publication(result, calls, [expected])
    assert result['planning']['plan']['plan_schema_version'] == 'scheduled-performance-plan-v2'
    request = read(result['request_path'])
    maps = [read(path) for path in result['map_paths']]
    baseline = plan_mix(request, maps)
    assert result['planning']['plan']['tracks'] == baseline['plan']['tracks']
    assert result['planning']['plan']['target_frames'] == request['target_frames']
    assert result['planning']['plan']['planning_evidence']['technique_selection']['baseline_plan_sha256'] == baseline['plan_sha256']
    assert result['planning']['plan_sha256'] != baseline['plan_sha256']
    assert [row['remaining_tracks'] for row in calls['analysis']] == [1, 0]
    assert all(row['budget'] is ctx.analysis_budget() for row in calls['analysis'])
    assert ctx.analysis_budget().deadline == 700.


def test_three_source_public_job_uses_each_local_evidence_without_changing_source_geometry(tmp_path, monkeypatch):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch, profile='cut', count=3)
    result = job.create_mix(paths, duration_seconds=duration, instructions='keep upload order',
                            output_root=tmp_path/'jobs', execution_context=ctx)
    assert_selected_publication(result, calls, ['cut_exchange', 'echo'])
    baseline = plan_mix(read(result['request_path']), [read(path) for path in result['map_paths']])
    assert result['planning']['plan']['tracks'] == baseline['plan']['tracks']
    assert len({row['track_id'] for row in result['planning']['plan']['tracks']}) == 3
    assert [row['remaining_tracks'] for row in calls['analysis']] == [2, 1, 0]


@pytest.mark.parametrize('missing', ['dedicated_voice_activity', 'lyrics', 'polyphonic_notes', 'source_activity'])
def test_public_job_retains_unknown_evidence_and_baseline_controls(tmp_path, monkeypatch, missing):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch)
    del calls['reports'][0]['analysis'][missing]
    result = job.create_mix(paths, duration_seconds=duration, output_root=tmp_path/'jobs', execution_context=ctx)
    assert_selected_publication(result, calls, ['bass_exchange'])
    assert result['planning']['plan']['plan_schema_version'] == 'scheduled-performance-plan-v1'
    decision = result['planning']['plan']['planning_evidence']['technique_selection']['decisions'][0]
    assert any(row['kind'] == 'scratch' and row['reason_codes'] for row in decision['excluded'])


@pytest.mark.parametrize('which', [0, 1])
def test_public_job_protects_voice_after_outgoing_cut_or_before_incoming_cut(tmp_path, monkeypatch, which):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch, profile='cut')
    request = prepare_mix_request(paths, duration_seconds=duration, instructions='keep upload order')
    baseline = plan_mix(request, deepcopy(calls['reports']))
    from djai.candidate_proposals import propose_technique_candidates, source_time
    by_id = {track['track_id']: report for track, report in zip(request['tracks'], calls['reports'])}
    candidate = next(row for row in propose_technique_candidates(baseline['plan'], by_id)['transitions'][0]['candidates']
                     if row['kind'] == 'cut_exchange')
    edge = candidate['transition']
    track = baseline['plan']['tracks'][which]
    begin_frame = (edge['cut_start_frame']+edge['cut_frames']+4410 if which == 0 else edge['start_frame']+4410)
    end_frame = begin_frame+4410
    assert end_frame < (edge['start_frame']+edge['frames'] if which == 0 else edge['cut_start_frame'])
    identity = calls['reports'][which]['source']['sha256']
    calls['reports'][which]['analysis']['dedicated_voice_activity'] = calls['fixture'].voice_artifact(
        identity, positive=(source_time(track, begin_frame), source_time(track, end_frame)))
    result = job.create_mix(paths, duration_seconds=duration, instructions='keep upload order',
                            output_root=tmp_path/'jobs', execution_context=ctx)
    assert_selected_publication(result, calls, ['bass_exchange'])
    decisions = result['planning']['plan']['planning_evidence']['technique_selection']['decisions']
    assert any('observed_positive_voice_bins' in row['reason_codes'] for row in decisions[0]['excluded'])


def test_context_free_public_library_call_preserves_baseline_behavior_even_with_rich_reports(tmp_path, monkeypatch):
    # The already-published observed-word route deliberately admits rich lyric
    # estimates without a context. Ordinary no-lyrics calls remain baseline.
    from djai import word_execution
    for rich in (False, True):
        with monkeypatch.context() as scoped:
            case_root = tmp_path / ('rich' if rich else 'baseline')
            case_root.mkdir()
            job, paths, duration, ctx, calls = make_case(case_root, scoped)
            if not rich:
                for report in calls['reports']:
                    report['analysis']['lyrics'] = None
            selections, observed_audits, paired_audits = [], [], []
            genuine_selection = job.select_techniques
            genuine_observed = word_execution.verify_observed_word_execution
            genuine_paired = word_execution.verify_paired_word_execution

            def select(planning, reports):
                selections.append(True)
                return genuine_selection(planning, reports)

            def observed(plan, rendered, *, request, reports):
                assert len(calls['render']) == 1
                observed_audits.append(digest(plan))
                return genuine_observed(plan, rendered, request=request, reports=reports)

            def paired(plan, rendered, *, request, reports, original_paired_decision):
                assert len(calls['render']) == 1
                paired_audits.append(digest(plan))
                return genuine_paired(plan, rendered, request=request, reports=reports,
                    original_paired_decision=original_paired_decision)

            scoped.setattr(job, 'select_techniques', select)
            scoped.setattr(word_execution, 'verify_observed_word_execution', observed)
            scoped.setattr(word_execution, 'verify_paired_word_execution', paired)
            result = job.create_mix(paths, duration_seconds=duration, output_root=case_root/'jobs')
            assert result['status'] == 'complete', result.get('error')
            assert len(calls['render']) == 1
            chosen = calls['render'][0]
            assert kinds(chosen) == (['scratch'] if rich else ['bass_exchange'])
            assert selections == ([True] if rich else [])
            evidence = result['planning']['plan']['planning_evidence']
            assert ('technique_selection' in evidence) is rich
            if rich:
                assert evidence['technique_selection']['policy'] == 'bounded-evidence-technique-selection-v1'
                assert evidence['technique_selection']['artistic_quality_status'] == 'not_evaluated'
                assert chosen['plan_schema_version'] == 'scheduled-performance-plan-v2'
            assert chosen == result['planning']['plan'] == read(result['planning_path'])['plan']
            assert result['planning']['plan_sha256'] == result['render']['plan_sha256'] == digest(chosen)
            assert read(result['manifest_path']) == result
            assert observed_audits == paired_audits == [digest(chosen), digest(chosen)]
            assert calls['analysis'] == []
            assert 'execution' not in result


def test_unsupported_instruction_does_not_enter_selector_or_renderer(tmp_path, monkeypatch):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch)
    invoked = []
    monkeypatch.setattr(job, 'select_techniques', lambda *args: invoked.append(True), raising=False)
    result = job.create_mix(paths, duration_seconds=duration, instructions='switch after the second chorus',
                            output_root=tmp_path/'jobs', execution_context=ctx)
    assert result['status'] == 'unsupported'
    assert invoked == [] and calls['render'] == []
    assert not list(Path(result['output_directory']).rglob('mix.wav'))


def test_selector_time_cannot_reset_the_shared_deadline_or_reach_renderer(tmp_path, monkeypatch):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch)
    def expire(planning, reports):
        calls['now'][0] = 700.
        return deepcopy(planning)
    monkeypatch.setattr(job, 'select_techniques', expire, raising=False)
    result = job.create_mix(paths, duration_seconds=duration, output_root=tmp_path/'jobs', execution_context=ctx)
    assert result['status'] == 'failed'
    assert result['error']['type'] == 'WorkerResourceError'
    assert calls['render'] == [] and ctx.deadline == 700.


@pytest.mark.parametrize('damage', ['stale_digest', 'omitted_source', 'wrong_source'])
def test_selector_cannot_replace_source_authority_or_publish_stale_controls(tmp_path, monkeypatch, damage):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch)
    def corrupt(planning, reports):
        changed = deepcopy(planning)
        if damage == 'stale_digest':
            changed['plan']['master_fade_out_frames'] += 1
        elif damage == 'omitted_source':
            changed['plan']['tracks'].pop()
            changed['plan_sha256'] = digest(changed['plan'])
        else:
            changed['plan']['tracks'][0]['source_sha256'] = '0'*64
            changed['plan_sha256'] = digest(changed['plan'])
        return changed
    monkeypatch.setattr(job, 'select_techniques', corrupt, raising=False)
    result = job.create_mix(paths, duration_seconds=duration, output_root=tmp_path/'jobs', execution_context=ctx)
    assert result['status'] == 'failed'
    assert calls['render'] == []
    assert not list(Path(result['output_directory']).rglob('mix.wav'))


def test_changed_selected_execution_is_rejected_and_owned_wav_removed(tmp_path, monkeypatch):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch, profile='scratch')
    original = job.render_scheduled_plan
    def corrupt(plan, destination):
        rendered = original(plan, destination)
        if rendered['effect_automation']:
            rendered['effect_automation'][0]['wet_gain'] = .01
        return rendered
    monkeypatch.setattr(job, 'render_scheduled_plan', corrupt)
    result = job.create_mix(paths, duration_seconds=duration, output_root=tmp_path/'jobs', execution_context=ctx)
    assert kinds(calls['render'][0]) == ['scratch']
    assert result['status'] == 'failed'
    assert calls['output'] is not None and not calls['output'].exists()
    assert read(result['manifest_path'])['status'] == 'failed'


def test_selected_planning_callback_mutation_retracts_success_and_removes_audio(tmp_path, monkeypatch):
    job, paths, duration, ctx, calls = make_case(tmp_path, monkeypatch)
    def callback(state):
        if state['stage'] == 'complete':
            with Path(state['planning_path']).open('ab') as stream:
                stream.write(b'late selected-plan mutation')
    result = job.create_mix(paths, duration_seconds=duration, output_root=tmp_path/'jobs',
                            execution_context=ctx, progress=callback)
    assert kinds(calls['render'][0]) == ['scratch']
    assert result['status'] == 'failed' and not calls['output'].exists()
    assert read(result['manifest_path'])['status'] == 'failed'
