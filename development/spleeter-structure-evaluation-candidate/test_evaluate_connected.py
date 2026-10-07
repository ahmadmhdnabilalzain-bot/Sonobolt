"""Real orchestration/fusion/extended closure with declared synthetic boundaries.

Reuses the unchanged22 bridge harness and real installed selection checks. Only
source/structure preflight authority and existing baseline/supervisor observations
are synthetic. No audio decoder, inference, new process or license grant is faked
as actual acceptance. Original licensed PJS remains the actual-driver source.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

from djai import automatic_analysis as automatic
from djai import jobs


def load(name, path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


ROOT=Path(__file__).resolve().parents[2]
cases=load('_connected_structure_bridge_harness',
    ROOT/'development/spleeter-automatic-bridge-candidate/test_bridge.py')
subject=load('_connected_structure_evaluation_red',Path(__file__).with_name('evaluate_candidate.py'))


@pytest.fixture
def harness(tmp_path,monkeypatch):
    h=cases.Harness(tmp_path,monkeypatch)
    checkpoint=tmp_path/'section-checkpoint.dat';checkpoint.write_bytes(b'Synthetic external model boundary.')
    notice=tmp_path/'publisher-notice.txt';notice.write_bytes(b'Synthetic retained rights observation boundary.')
    h.fake_section_manifest={'name':'synthetic bound functional model',
        'sha256':automatic.file_digest(checkpoint),'bytes':checkpoint.stat().st_size}
    h.structure_assets=[{**cases.identity(checkpoint),'role':'structure_checkpoint'},
                        {**cases.identity(notice),'role':'publisher_notice'}]
    h.authority={'source_identity':cases.identity(h.source),
        'source_geometry':{'frames':176400,'sample_rate_hz':44100,'channels':2,'bits_per_sample':16,
                          'format_tag':1,'expected_canonical_frames':176400,
                          'sha256':h.source_sha,'bytes':h.source.stat().st_size},
        'structure_model':deepcopy(h.fake_section_manifest),
        'dependencies':deepcopy(h.structure_assets),
        'source_license':'synthetic test-only authority; not actual PJS rights',
        'runtime_selection':cases.bridge._contract.installed_selection(h.model,h.runtime)}
    h.preflight_calls=[]
    def preflight(source,adapters):
        h.preflight_calls.append((source,adapters))
        return deepcopy(h.authority)
    h.preflight=preflight
    h.diagnostic_root=tmp_path/'diagnostic'
    return h


def run(h):
    return subject.run_evaluation(source_path=h.source,output_root=h.diagnostic_root,
        budget=h.budget,adapters=h.adapter,preflight=h.preflight)


def summary(h):
    path=next(h.diagnostic_root.glob('evaluation-*/results.json'))
    return path,json.loads(path.read_text())


def test_complete_connected_route_retains_real_map_extended_closure_and_no_accuracy_claim(harness):
    returned=run(harness)
    path,saved=summary(harness)
    assert returned==saved
    assert saved['status']=='complete_technical_execution_only'
    assert saved['limits']==subject.LIMITS
    assert saved['original_deadline_monotonic']==600.
    assert saved['music_structure_accuracy_verified'] is False
    assert saved['second_chorus_instruction_verified'] is False
    assert saved['outside_model_band']=='unknown'
    report=json.loads(Path(saved['automatic_map_path']).read_text())
    assert cases.states(report)['stems']==cases.states(report)['sections']=='complete'
    assert report['analysis']['sources']['model']['name']=='Spleeter 4stems'
    assert report['analysis']['semantic_structure']['model']==harness.fake_section_manifest
    automatic.verify_dependency_closure(saved['dependency_closure'])
    dependencies={row['path'] for row in saved['dependency_closure']['dependencies']}
    assert {row['path'] for row in harness.structure_assets}<=dependencies
    assert {row['path'] for row in report['analysis']['sources']['isolated_execution']['dependencies']}<=dependencies
    assert saved['source_geometry']['expected_canonical_frames']==176400
    assert len(harness.calls)==len(harness.section_calls)==len(harness.preflight_calls)==1
    assert path.is_file()


def test_deferred_sections_remain_partial_after_genuine_stems_not_complete_structure(harness,monkeypatch):
    # Actual admission policy: section headroom falls below1536MiB after
    # completed stems, while remaining above the unchanged256MiB fatal floor.
    monkeypatch.setattr(harness.adapter,'resources',lambda:
        {'available_mib':1024. if harness.calls else 4096.,'process_tree_mib':64.})
    result=run(harness)
    assert result['status']=='partial_evidence'
    report=json.loads(Path(result['automatic_map_path']).read_text())
    assert cases.states(report)['stems']=='complete'
    assert cases.states(report)['sections']=='deferred_memory'
    assert not harness.section_calls
    assert result['second_chorus_instruction_verified'] is False
    automatic.verify_dependency_closure(result['dependency_closure'])


def test_original_budget_cancellation_prevents_preflight_or_inference(harness):
    def stopped():raise jobs.WorkerResourceError('Existing outer supervisor stopped this experiment.')
    harness.budget.supervisor_guard=stopped
    with pytest.raises(automatic.FatalAnalysisError):run(harness)
    assert not harness.preflight_calls and not harness.calls


def test_preflight_time_cannot_reset_shared_analysis_or_whole_deadline(harness):
    original=harness.preflight
    def slow(*args):
        result=original(*args);harness.clock.now=590.;return result
    harness.preflight=slow
    with pytest.raises(automatic.BudgetExceeded):run(harness)
    assert not harness.calls


@pytest.mark.parametrize('target',['source','stem','request','terminal','publisher_notice'])
def test_late_summary_callback_mutation_rejects_completion_and_retracts_owned_summary(harness,monkeypatch,target):
    original=subject.publish_summary
    def changed(path,value,owned):
        returned=original(path,value,owned)
        if value.get('status')=='complete_technical_execution_only':
            paths={'source':harness.source,'stem':Path(harness.last['stems'][0]['path']),
                'request':Path(harness.last['result_path']).parent/'job.json',
                'terminal':Path(harness.last['result_path']).parent/'job-status.json',
                'publisher_notice':Path(harness.structure_assets[1]['path'])}
            paths[target].write_bytes(b'Changed after diagnostic publication callback.')
        return returned
    monkeypatch.setattr(subject,'publish_summary',changed)
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):run(harness)
    for path in harness.diagnostic_root.glob('evaluation-*/results.json'):
        assert json.loads(path.read_text())['status']!='complete_technical_execution_only'


def test_summary_writer_cannot_rebase_mutable_expected_closure_or_claim(harness,monkeypatch):
    original=subject.publish_summary
    def changed(path,value,owned):
        if value.get('status')=='complete_technical_execution_only':
            value['second_chorus_instruction_verified']=True
            value['dependency_closure']['dependencies']=[]
        return original(path,value,owned)
    monkeypatch.setattr(subject,'publish_summary',changed)
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):run(harness)
    for path in harness.diagnostic_root.glob('evaluation-*/results.json'):
        assert json.loads(path.read_text())['status']!='complete_technical_execution_only'


def test_failure_journal_cannot_mask_primary_or_leave_complete_owned_summary(harness,monkeypatch):
    original=subject.publish_summary
    primary=RuntimeError('Original summary writer failure')
    def failed(path,value,owned):
        if value.get('status')=='complete_technical_execution_only':
            original(path,value,owned);raise primary
        raise OSError('Secondary failed-journal write')
    monkeypatch.setattr(subject,'publish_summary',failed)
    with pytest.raises(RuntimeError) as captured:run(harness)
    assert captured.value is primary
    assert not list(harness.diagnostic_root.glob('evaluation-*/results.json'))


@pytest.mark.parametrize('damage',['source_sha','structure_sha','missing_publisher_notice'])
def test_invalid_preflight_authority_cannot_start_any_model(harness,damage):
    if damage=='source_sha':harness.authority['source_identity']['sha256']='0'*64
    if damage=='structure_sha':harness.authority['structure_model']['sha256']='0'*64
    if damage=='missing_publisher_notice':harness.authority['dependencies']=harness.authority['dependencies'][:1]
    with pytest.raises((jobs.WorkerFatalError,automatic.FatalAnalysisError)):run(harness)
    assert not harness.calls and not harness.section_calls
