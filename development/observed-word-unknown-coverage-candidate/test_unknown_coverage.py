"""Positive accepted timing under unknown coverage: connected control cases only.

Reuse the exact previously admitted owned-source/basic-analysis fixtures. The
coverage mismatch is explicit report data, not an inference accuracy claim.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/'development/observed-word-planner-candidate'
BASE_TEST_PIN = (24887, 'cf01f58ae692de2df4808c241e17cf76dfa68b973f8724b3a9d07ef2178995a9')
BASE_GREEN_PIN = (29705, '40b8480831706fabc0df708b35869edf855caeba87d63434a459437f8eccfd01')


def exact(path, expected):
    raw = path.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == expected
    return raw


exact(BASE/'GREEN-FREEZE.json', BASE_GREEN_PIN)
exact(BASE/'test_observed_word_planner.py', BASE_TEST_PIN)
LOCAL_FIXTURE = Path(__file__).resolve().parent/'test_base16.py'
exact(LOCAL_FIXTURE, BASE_TEST_PIN)
spec = importlib.util.spec_from_file_location('_unknown_coverage_original_fixture', LOCAL_FIXTURE)
fixture = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = fixture
spec.loader.exec_module(fixture)

# Pytest uses the original fixture function objects without changing their body.
source_epoch = fixture.source_epoch
reference = fixture.reference
basic_sources = fixture.basic_sources
modules = fixture.modules


@pytest.fixture(autouse=True)
def immutable_fixture_epoch():
    manifest = exact(BASE/'GREEN-FREEZE.json', BASE_GREEN_PIN)
    rows = json.loads(manifest)
    def verify():
        assert exact(BASE/'GREEN-FREEZE.json', BASE_GREEN_PIN) == manifest
        for section, directory in (('files', BASE), ('external_files', ROOT)):
            for name, pin in rows[section].items():
                exact(directory/name, (pin['bytes'], pin['sha256']))
    verify()
    yield
    verify()


def install_unknown_coverage(monkeypatch, *, unsafe):
    from djai.contracts import validate_report
    original = fixture.controlled_report
    def controlled(raw, path, index, reference, variant, **kwargs):
        report, unused = original(raw, path, index, reference, variant, **kwargs)
        if index == 0:
            window = report['analysis']['lyrics']['windows'][0]
            segment = window['segments'][0]
            window['end_seconds'] = segment['end_seconds'] = 2.
            word = segment['words'][0]
            word.update(start_seconds=16.9 if unsafe else 16., end_seconds=17.1 if unsafe else 17.)
            assert segment['status'] == 'estimated' and window['status'] == 'transcribed_candidate'
            assert segment['end_seconds'] < word['start_seconds']
        validate_report(report)
        return report, fixture.changed_paths(raw, report)
    monkeypatch.setattr(fixture, 'controlled_report', controlled)


def accepted_unknown_at(modules, report, time, *, crossing):
    context = modules.cut_boundaries.prepare_cut_evidence(report)
    assert context.source_sha256 == report['source']['sha256']
    assert context.words is not None and context.words['intervals'].shape == (1, 2)
    assert context.words['coverage'].tolist() == [[0., 2.]]
    rows = context.words['intervals']
    assert bool(((rows[:, 0] < time) & (rows[:, 1] > time)).any()) is crossing
    observed = modules.cut_boundaries.observe_cut_boundaries(context, [{'id': 'old_exit', 'time_seconds': time}])
    assert observed['cuts'][0]['words']['status'] == 'unknown'
    assert observed['cuts'][0]['words']['count'] is None
    return context


def test_planner_avoids_positive_accepted_crossing_when_coverage_is_unknown(
        tmp_path, basic_sources, reference, modules, monkeypatch):
    from djai.set_planner import plan_mix as original_planner
    install_unknown_coverage(monkeypatch, unsafe=True)
    value = fixture.case(tmp_path, basic_sources, reference, variant='alternate_exit')
    original = original_planner(value.request, value.reports)
    assert original['status'] == 'planned'
    old_exit = fixture.dry_exit(original['plan']['tracks'][0])
    assert old_exit == 17.
    accepted_unknown_at(modules, value.reports[0], old_exit, crossing=True)
    outcome = fixture.plan(modules, value)
    assert outcome['status'] == 'planned', outcome.get('reason')
    actual = fixture.dry_exit(outcome['plan']['tracks'][0])
    word = fixture.first_word(value.reports[0])
    assert not word['start_seconds'] < actual < word['end_seconds']


@pytest.mark.parametrize('unsafe', [True, False])
def test_customer_terminal_checks_positive_interval_without_claiming_unknown_absence(
        tmp_path, basic_sources, reference, modules, monkeypatch, unsafe):
    from djai.set_planner import plan_mix as original_planner
    from djai.technique_selection import select_techniques
    from djai.scheduled_render import _validate_plan, render_scheduled_plan
    install_unknown_coverage(monkeypatch, unsafe=unsafe)
    value = fixture.case(tmp_path, basic_sources, reference, variant='alternate_exit')
    produced = fixture.job_analysis_boundary(tmp_path, monkeypatch, modules, reference, 'alternate_exit')
    selected, renders, audits, notifications = [], [], [], []
    assert modules.mix_job.select_techniques is select_techniques
    assert modules.mix_job.render_scheduled_plan is render_scheduled_plan
    original_audit = modules.word_execution.verify_observed_word_execution
    def selecting(planning, reports):
        assert len(produced) == 2 and not selected
        assert planning['status'] == 'planned'
        # Explicit terminal-control boundary: preserve the actual candidate
        # proposal, then feed the genuine selector the original pulse planner's
        # valid geometry. This isolates terminal rejection after solver repair.
        ordered_reports = [reports[row['track_id']] for row in value.request['tracks']]
        baseline = original_planner(value.request, ordered_reports)
        assert baseline['status'] == 'planned'
        assert fixture.dry_exit(baseline['plan']['tracks'][0]) == 17.
        baseline['plan']['planning_evidence']['observed_word_boundaries'] = modules.word_execution.observe_word_plan(
            value.request, produced, baseline['plan'])
        baseline['plan_sha256'] = fixture.digest(baseline['plan'])
        before = deepcopy(baseline)
        chosen = select_techniques(baseline, reports)
        assert baseline == before and chosen['status'] == 'planned'
        chosen['plan']['planning_evidence']['observed_word_boundaries'] = modules.word_execution.observe_word_plan(
            value.request, produced, chosen['plan'])
        chosen['plan_sha256'] = fixture.digest(chosen['plan'])
        _validate_plan(chosen['plan'])
        assert fixture.dry_exit(chosen['plan']['tracks'][0]) == 17.
        accepted_unknown_at(modules, produced[0], 17., crossing=unsafe)
        fixture.save(tmp_path/'terminal-selector-boundary.json', {
            'purpose': 'software_control_only', 'candidate_proposal': planning,
            'original_pulse_planner': before, 'genuine_selector_result': chosen,
            'request_sha256': value.request['request_sha256'],
            'report_sha256_by_track_id': {
                row['track_id']: fixture.digest(report) for row, report in zip(value.request['tracks'], produced)}})
        selected.append(deepcopy(chosen))
        return chosen
    def rendering(plan, destination):
        assert len(selected) == 1 and not renders
        result = fixture.checked_render(plan, destination)
        renders.append(deepcopy(result))
        return result
    def auditing(plan, rendered, *, request, reports):
        assert len(renders) == 1 and Path(rendered['path']).is_file()
        assert fixture.digest(request) == fixture.digest(value.request)
        assert [fixture.digest(report) for report in reports] == [fixture.digest(report) for report in produced]
        accepted_unknown_at(modules, reports[0], 17., crossing=unsafe)
        audits.append(fixture.digest(plan))
        return original_audit(plan, rendered, request=request, reports=reports)
    monkeypatch.setattr(modules.mix_job, 'select_techniques', selecting)
    monkeypatch.setattr(modules.mix_job, 'render_scheduled_plan', rendering)
    monkeypatch.setattr(modules.word_execution, 'verify_observed_word_execution', auditing)
    result = modules.mix_job.create_mix(value.paths, duration_seconds=30, output_root=tmp_path/'job',
        progress=lambda state: notifications.append((state['status'], state['stage'])))
    assert len(produced) == 2 and len(selected) == len(renders) == 1 and audits
    assert result['render'] == renders[0] and result['render']['status'] == 'complete'
    assert json.loads(Path(result['manifest_path']).read_bytes()) == result
    assert json.loads(Path(result['planning_path']).read_bytes()) == selected[0]
    assert [fixture.digest(json.loads(Path(path).read_bytes())) for path in result['map_paths']] == [
        fixture.digest(report) for report in produced]
    assert [fixture.pin(path)[1] for path in value.paths] == [row['source_sha256'] for row in value.request['tracks']]
    if unsafe:
        assert result['status'] == 'failed' and result['failed_at_stage'] == 'rendering'
        assert result['error']['type'] == 'ValueError' and 'word' in result['error']['message'].lower()
        assert result['output_cleanup'] == {'status': 'removed'}
        assert not Path(result['render']['path']).exists() and len(audits) == 1
        assert not any(status == 'complete' for status, stage in notifications)
    else:
        assert result['status'] == 'complete' and len(audits) == 2
        assert fixture.pin(Path(result['render']['path']))[1] == result['render']['output_sha256']
        assert notifications.count(('complete', 'complete')) == 1 and 'output_cleanup' not in result
