"""Connected fixed-pair RED; original comparison fixtures and real bridge reused.

Only the existing fixture's expensive worker/model/resource boundaries are fake.
No real source, checkpoint, package or cloud process is needed by this packet.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT/'development/arabic-pair-readiness-candidate'
CURRENT_FIXTURES = Path(__file__).resolve().parent
ORIGINAL_SHA = '38f5dc60bee0aed03039b283116698d6abff113bb2267c04f424670f29aace53'


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


fixtures = load('_pair_previous_connected_fixtures',
    CURRENT_FIXTURES/'test_comparison_driver.py')


@pytest.fixture
def case(tmp_path,monkeypatch):
    state=fixtures.run_case.__wrapped__(tmp_path,monkeypatch)
    state.first={}
    # Every pair case declares the same simulated inventory cost. The original
    # run start/deadline stay100/700; the dedicated preflight test adds100 more.
    # Under current lyrics weight3, the first grants are64.2857 and42.8571.
    state.fixture_inventory_cost_seconds=200.
    original_inventory=state.driver.runtime_inventory
    def inventory():
        state.now+=state.fixture_inventory_cost_seconds
        return original_inventory()
    monkeypatch.setattr(state.driver,'runtime_inventory',inventory)
    private=state.root/'development/arabic-pair-readiness-candidate'
    private.mkdir()
    for name in ('pair_candidate.py','execution_candidate.py'):
        shutil.copyfile(HERE/name,private/name)
    state.pair=load('_private_first_source_pair',private/'pair_candidate.py')
    state.pair_folder=private
    def guard():state.guard_calls+=1
    state.run=lambda:state.pair.run_pair(state.root,output_root=state.output,
        supervisor_guard=guard,clock=lambda:state.now,contract=state.driver)
    return state


def read(path):return json.loads(Path(path).read_bytes())


def denied(state):
    with pytest.raises((ValueError,RuntimeError,OSError)):state.run()
    output=state.output/'results.json'
    if output.exists():assert read(output)['status']!='complete_diagnostic_execution_only'


def test_exact_first_source_base_then_turbo_pair_once(case):
    result=case.run()
    assert [(r['source_index'],r['backend'])for r in case.calls]==[(0,'base'),(0,'turbo-int8')]
    assert [(r['source_index'],r['backend'])for r in result['cases']]==[(0,'base'),(0,'turbo-int8')]
    assert all(r['status']=='complete' for r in result['cases'])
    assert len(case.reports)==len(case.closures)==2


def test_one_original_budget_and_two_slot_fair_share(case):
    case.step_seconds=20.
    result=case.run()
    assert len(case.budgets)==1 and case.budgets[0].deadline==700.
    assert [event[3]for event in case.events]==[1,0]
    assert {id(event[2])for event in case.events}=={id(case.budgets[0])}
    assert all(call['memory_mib']==3072 and 20<call['timeout_seconds']<=600 for call in case.calls)
    assert len(result['cases'])==2


def test_all_six_original_references_remain_in_the_saved_protocol(case):
    result=case.run()
    protocol=read(case.output/'protocol.json')
    assert protocol['references']==case.bundle
    assert len(protocol['references']['references'])==6
    assert len(protocol['planned_cases'])==2
    assert case.verify_calls>=3
    assert result['experiment']==case.pair.EXPERIMENT
    assert protocol['experiment']==case.pair.EXPERIMENT


def test_readiness_scope_exposes_prior_attempt_without_accuracy_claim(case):
    result=case.run()
    assert result['experiment']['source_previously_attempted'] is True
    assert result['experiment']['reference_freeze_unchanged'] is True
    assert result['experiment']['purpose']=='execution_readiness_only'
    assert result['experiment']['training_overlap']=='unknown'
    assert result['experiment']['population_accuracy_measured'] is False
    assert result['experiment']['singing_accuracy_measured'] is False
    assert 'no comparison score' in result['experiment']['previous_attempt'].lower()
    assert result['scope']==case.bundle['scope']


def test_pair_passes_only_original_decoder_kwargs_and_complete_first_source(case):
    case.run()
    assert len(case.calls)==2
    for call in case.calls:
        assert set(call)=={'source_index','path','backend','vocal_evidence_path','timeout_seconds','memory_mib'}
        assert call['path']==Path(case.references[0]['source']['path'])
    for reference,_ in case.score_calls:
        assert reference==case.references[0]
        assert reference['source']['source_interval_frames']==[0,reference['source']['frames']]


@pytest.mark.parametrize('outcome',['failed','abstained'])
def test_unhelpful_first_outcome_is_retained_without_retry_or_extra_sources(case,outcome):
    if outcome=='failed':case.failure_index=0
    else:case.abstention_index=0
    result=case.run()
    assert len(case.calls)==len(result['cases'])==len(case.score_calls)==2
    assert result['cases'][0]['diagnostic']['metrics'] is None
    expected='not_scored_failed_worker' if outcome=='failed' else 'not_scored_no_accepted_text'
    assert result['cases'][0]['diagnostic']['status']==expected
    assert result['cases'][1]['status']=='complete'


def test_runtime_preflight_time_consumes_the_original_pair_budget(case,monkeypatch):
    original=case.driver.runtime_inventory
    def inventory():
        case.now+=100.
        return original()
    monkeypatch.setattr(case.driver,'runtime_inventory',inventory)
    result=case.run()
    assert len(case.budgets)==1 and case.budgets[0].deadline==700.
    assert [event[3]for event in case.events]==[1,0]
    assert 20<case.calls[0]['timeout_seconds']<50
    assert len(result['cases'])==2


def test_expiry_keeps_only_two_planned_slots_and_never_starts_a_fresh_job_budget(case):
    case.step_seconds=600.
    denied(case)
    result=read(case.output/'results.json')
    assert len(case.calls)==1 and len(case.budgets)==1
    assert len(result['cases'])==2
    assert result['cases'][0]['status']=='failed'
    assert result['cases'][1]['status']=='not_attempted_deadline'


@pytest.mark.parametrize('invalid',['missing-sixth','training-disjoint'])
def test_pair_cannot_shorten_or_relabel_the_full_reference_authority(case,invalid):
    if invalid=='missing-sixth':case.bundle['references'].pop()
    else:case.bundle['scope']['training_overlap']='guaranteed disjoint'
    denied(case)
    assert not case.calls


@pytest.mark.parametrize('role',['source','metadata','manifest'])
def test_unselected_sixth_reference_is_still_frozen_after_second_worker(case,role):
    def mutation(index):
        if index==1:
            reference=case.references[5]
            path=Path(reference['source']['path'] if role=='source' else reference['files'][role]['path'])
            path.write_bytes(path.read_bytes()+b' ')
            case.hook_fired=True
    case.worker_hook=mutation
    denied(case)
    assert case.hook_fired and len(case.calls)==2


@pytest.mark.parametrize('role',['pair-code','execution-code','runtime','sixth-source','sixth-metadata'])
def test_terminal_writer_cannot_rebase_pair_code_runtime_or_unselected_references(case,role):
    def terminal(path):
        targets={'pair-code':case.pair_folder/'pair_candidate.py',
            'execution-code':case.pair_folder/'execution_candidate.py','runtime':case.runtime,
            'sixth-source':Path(case.references[5]['source']['path']),
            'sixth-metadata':Path(case.references[5]['files']['metadata']['path'])}
        target=targets[role];target.write_bytes(target.read_bytes()+b' ')
    case.terminal_hook=terminal
    denied(case)
    assert case.hook_fired and len(case.calls)==2


def test_terminal_callback_cannot_replace_the_readiness_scope(case):
    def terminal(path):
        value=read(path);value['experiment']={'purpose':'population_accuracy'}
        fixtures.save(path,value)
    case.terminal_hook=terminal
    denied(case)
    assert case.hook_fired and len(case.calls)==2


def test_terminal_callback_deadline_remains_the_original_whole_pair_cutoff(case):
    case.terminal_hook=lambda path:setattr(case,'now',701.)
    denied(case)
    assert case.hook_fired and len(case.calls)==2


def test_original_six_source_driver_is_unchanged():
    path=ROOT/'development/arabic-comparison-driver-candidate/driver_candidate.py'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==ORIGINAL_SHA


@pytest.mark.parametrize('args',[[],['--run','--source-index','5']])
def test_cli_requires_explicit_run_and_has_no_source_selection_override(case,args):
    with pytest.raises(SystemExit)as failure:case.pair.main(args)
    assert failure.value.code==2
    assert not case.calls
