"""Pure pilot API admission controls; execute only on the cloud runner."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


spec=importlib.util.spec_from_file_location('reference_pilot_dependency_controls',
    Path(__file__).with_name('pilot.py'))
P=importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)


def modules():
    function=lambda *args,**kwargs:None
    outro=SimpleNamespace(**{name:function for name in ('dependencies','acquire','analyze_tail',
        'select_tail_entry','assemble_outro','master_peak_copy','apply_uniform_output_gain',
        'identity','pcm_hash','loudness','audit_intro_handoff')})
    intro=SimpleNamespace(**{name:function for name in ('write_json','download','pair_intro',
        'fit_whoosh','match_intro_levels','join_pair')})
    return outro,intro


def test_callable_contract_accepts_current_api_without_alternate_branch_fill_and_rejects_missing_fit(monkeypatch):
    outro,intro=modules()
    monkeypatch.setattr(P,'D',outro)
    assert not hasattr(outro,'rising_whoosh_fill')
    accepted=P.dependency_contract(intro)
    assert accepted['status']=='passed_callable_contract'
    assert accepted['before_acquisition_and_DSP'] is True
    assert accepted['musical_acceptance'] is False
    intro.fit_whoosh=None
    refused=P.dependency_contract(intro)
    assert refused['status']=='failed_callable_contract'
    assert refused['callables']['intro']['fit_whoosh'] is False


def test_missing_outro_api_retains_contract_and_refuses_before_acquisition_or_master(tmp_path,monkeypatch):
    outro,intro=modules()
    calls=[]
    outro.dependencies=lambda:({},intro)
    outro.acquire=lambda *args:calls.append('acquire')
    outro.master_peak_copy=lambda *args,**kwargs:calls.append('master')
    del outro.assemble_outro
    monkeypatch.setattr(P,'D',outro)
    with pytest.raises(ValueError,match='pilot_dependency_callable_contract_failed'):
        P.run(tmp_path)
    retained=json.loads((tmp_path/'analysis/DEPENDENCY-CONTRACT.json').read_text(encoding='utf-8'))
    assert retained['status']=='failed_callable_contract'
    assert retained['callables']['outro']['assemble_outro'] is False
    assert retained['callables']['intro']['fit_whoosh'] is True
    assert calls==[]
    assert not (tmp_path/'inputs').exists()
    assert not (tmp_path/'unmastered-complete.wav').exists()
    assert not (tmp_path/'analysis/REFERENCE-REVIEW.json').exists()
    assert not (tmp_path/'export/RESULT.json').exists()
