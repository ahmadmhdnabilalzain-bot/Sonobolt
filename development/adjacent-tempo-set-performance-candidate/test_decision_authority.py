"""Original authority refusals for the private performance successor."""
from copy import deepcopy
from importlib import import_module
from pathlib import Path
import pytest
from test_set_connection import source_epoch,modules,sources,planning


def authority_module(modules):
    return import_module(modules[2].__package__+'.decision_authority')


def test_resealed_event_cannot_replace_the_original_bound_decision(modules,sources,tmp_path):
    _,_,_,reference,_=planning(modules,sources[0],tmp_path,75)
    authority=authority_module(modules);decision=authority.bind_set_decision(reference)
    clock=decision.snapshot();event=deepcopy(clock['prepared_events'][0])
    assert decision.require_event(event)
    event['source_to_output_keyframes'][1]['source_frame']+=1
    C=modules[2].C;event['event_sha256']=C._digest({k:v for k,v in event.items() if k!='event_sha256'})
    with pytest.raises(ValueError,match='original all-required-track'):
        decision.require_event(event)


def test_bound_decision_rejects_current_original_report_mutation(modules,sources,tmp_path):
    _,_,inputs,reference,_=planning(modules,sources[0],tmp_path,75)
    decision=authority_module(modules).bind_set_decision(reference)
    event=decision.snapshot()['prepared_events'][0]
    assert decision.require_event(event)
    report=Path(inputs['tracks'][0]['report_reference']['path'])
    original=report.read_bytes();report.write_bytes(original+b' ')
    with pytest.raises(ValueError,match='Original intro dependency changed'):
        decision.require_event(event)


def test_duplicate_original_contradiction_rejects_before_any_hash(modules,sources,tmp_path,monkeypatch):
    _,_,_,reference,_=planning(modules,sources[0],tmp_path,75)
    authority=authority_module(modules);decision=authority.bind_set_decision(reference)
    row=deepcopy(decision.snapshot()['retained_dependencies'][0]);changed=deepcopy(row)
    changed['physical']=list(changed['physical']);changed['physical'][2]+=1
    calls=[]
    def unexpected(rows):
        calls.append(rows)
        raise AssertionError('Contradictory original declarations must fail before current-path hashing')
    monkeypatch.setattr(authority.C,'_verify',unexpected)
    with pytest.raises(ValueError,match='contradicts its original authority'):
        authority.unique_original_proofs([row,changed])
    assert calls==[]
