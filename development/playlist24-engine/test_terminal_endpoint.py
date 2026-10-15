"""Independent terminal-endpoint opt-in controls; execute target code in cloud only."""
import copy
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE=Path(__file__).resolve().parent


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


C=load('terminal_endpoint_existing_controls',HERE/'test_ending_pulse.py')
E=C.E
T=C.T
ADDITIONAL='tail_candidates_earliest_event_both_roles_refused'


def select(value,**changes):
    return C.select(value,**changes)


def earlier_pairs_short_final_endpoint_regular(*,partial_frames=4800):
    """Synthetic metadata: first decline has two half-width pairs, final4 regular.

    This is a software fixture, not an inferred or certified musical grid.
    V2 itself produces its real two-role refusal; no selector stub is used.
    """
    value=C.synthetic(partial_frames=partial_frames);tail=value['tail'];anchors=[0,4000,6000,8000,12000,16000,20000,24000,28000]
    template=copy.deepcopy(tail['bars'][0]);bars=[]
    for i,(start,end) in enumerate(zip(anchors,anchors[1:])):
        row=copy.deepcopy(template);row.update(start_frame=start,end_frame=end)
        level=1. if i<2 else .5
        row['source_rms']=level
        for role in row['roles'].values():
            role.update(rms=level,sample_peak=2*level,strongest_50ms_RMS_rise_frame=None)
        bars.append(row)
    tail.update(observed_downbeats_frames=anchors,bars=bars)
    beats=[]
    for start,end in zip(anchors,anchors[1:]):
        beats.extend(range(start,end,(end-start)//4))
    beats.extend(range(anchors[-1],tail['source_frames']+1,1000))
    value['grid'].update(beat_frames=beats,downbeat_frames=anchors,
        downbeat_indices=[beats.index(x) for x in anchors])
    value['caller_bindings']['expected_observed_downbeats_frames']=list(anchors)
    for role in ('source','drums'):
        for row in value['endpoint']['roles'][role]['bins']:
            level=.25 if row['start_frame']>=28000 else .5 if row['start_frame']>=6000 else 1.
            row.update(rms=level,sample_peak=2*level)
    return value


def test_default_and_explicit_false_keep_v1_results_and_prior_two_role_refusal():
    value=C.synthetic();before=copy.deepcopy(value)
    default=select(value);explicit=select(value,terminal_event_fallback=False)
    assert default==explicit and default['policy']=='ending_pulse_observed_endpoint_v1'
    assert type(default['policy_version']) is int and default['policy_version']==1
    assert default['prior_policy_refusal']==E.ELIGIBLE_V2_REFUSAL
    enabled=select(value,terminal_event_fallback=True)
    assert enabled['policy']=='ending_pulse_terminal_endpoint_v2' and enabled['policy_version']==2
    for key,expected in default.items():
        if key not in ('policy','policy_version'):assert enabled[key]==expected
    assert value==before
    value=earlier_pairs_short_final_endpoint_regular()
    for kwargs in ({},{'terminal_event_fallback':False}):
        with pytest.raises(ValueError,match=ADDITIONAL):select(value,**kwargs)


def test_optin_reaches_real_additional_refusal_then_keeps_exact_final_observed_pair_and_EOF():
    value=earlier_pairs_short_final_endpoint_regular();before=copy.deepcopy(value)
    args={k:v for k,v in value['caller_bindings'].items()
        if k not in ('expected_source_pcm_sha256','expected_drums_pcm_sha256')}
    with pytest.raises(ValueError,match=ADDITIONAL):
        T.select_tail_candidates(value['tail'],32000,
            bed_bar_offsets_frames=value['offsets'],**args)
    result=select(value,terminal_event_fallback=True)
    assert result['policy']=='ending_pulse_terminal_endpoint_v2'
    assert type(result['policy_version']) is int and result['policy_version']==2
    assert result['prior_policy_refusal']==ADDITIONAL
    assert result['delegated_V2'] is False and result['endpoint_measurements_interpreted'] is True
    assert result['entry_frame']==28000 and result['previous_bar_frame']==24000
    assert result['entry_frame'] in value['grid']['downbeat_frames']
    assert result['complete_original_tail_fits_bed'] is True
    assert result['end_fade_start_frame']>=value['tail']['source_frames']
    assert result['ending_decay_evidence']['continuous_terminal_low_frames']==4800
    assert result['source_evidence_binding']['source_PCM_sha256']==value['caller_bindings']['expected_source_pcm_sha256']
    assert result['source_evidence_binding']['drums_PCM_sha256']==value['caller_bindings']['expected_drums_pcm_sha256']
    assert result['physical_fade_onset_established'] is result['musical_acceptance'] is result['professional_qualified'] is False
    assert value==before


def test_successful_V2_delegation_precedes_endpoint_interpretation_under_both_modes(monkeypatch):
    tail,offsets=C.V.synthetic();kwargs=C.V.arguments(tail,offsets)
    prior=T.select_tail_candidates(tail,offsets[-1],**kwargs)
    value=C.synthetic();value.update(tail=tail,offsets=offsets);value['caller_bindings'].update(kwargs)
    monkeypatch.setattr(E,'_measurements',lambda *a,**k:pytest.fail('Successful V2 reached endpoint fallback'))
    for enabled,tag,version in ((False,'ending_pulse_observed_endpoint_v1',1),(True,'ending_pulse_terminal_endpoint_v2',2)):
        result=select(value,endpoint_report=object(),grid=object(),terminal_event_fallback=enabled)
        assert result['policy']==tag and type(result['policy_version']) is int and result['policy_version']==version
        assert result['delegated_V2'] is True and result['endpoint_measurements_interpreted'] is False
        assert result['delegated_V2_selection']==prior
        for key,expected in prior.items():
            if key not in ('policy','policy_version'):assert result[key]==expected


def test_optin_only_accepts_two_exact_owned_ValueErrors_and_rejects_nonboolean_policy(monkeypatch):
    value=earlier_pairs_short_final_endpoint_regular()
    def forbidden(*args,**kwargs):pytest.fail('Invalid policy/error reached endpoint measurement')
    with monkeypatch.context() as patch:
        patch.setattr(E,'tail_policy',forbidden)
        for flag in (None,0,1,'true',[],object()):
            with pytest.raises(ValueError,match='ending_pulse_explicit_policy_invalid'):
                select(value,terminal_event_fallback=flag)
    class Foreign(ValueError):pass
    errors=(ValueError('other_owned_reason'),ValueError(ADDITIONAL,'extra'),
        Foreign(ADDITIONAL),RuntimeError(ADDITIONAL),ValueError(None),ValueError([]))
    for error in errors:
        with monkeypatch.context() as patch:
            def refuse(*args,**kwargs):raise error
            patch.setattr(E,'tail_policy',lambda:SimpleNamespace(select_tail_candidates=refuse))
            patch.setattr(E,'_measurements',forbidden)
            with pytest.raises(type(error)) as raised:select(value,terminal_event_fallback=True)
            assert raised.value is error


def test_new_refusal_route_still_requires_current_PCM_raw_source_and_native_bin_bindings():
    mutations=(
        lambda x:x['endpoint']['roles']['source'].update(full_original_PCM_sha256='f'*64),
        lambda x:x['endpoint']['roles']['drums'].update(full_original_PCM_sha256='f'*64),
        lambda x:x['endpoint']['roles']['vocals'].update(full_original_PCM_sha256='f'*64),
        lambda x:x['endpoint']['input_identities']['source'].update(sha256='f'*64),
        lambda x:x['endpoint'].update(full_original_frames=True),
        lambda x:x['endpoint']['roles']['other']['bins'][0].update(start_frame=1),
        lambda x:x['endpoint']['roles']['drums']['bins'][0].update(rms=float('nan')),
    )
    for mutate in mutations:
        value=earlier_pairs_short_final_endpoint_regular();mutate(value)
        with pytest.raises(ValueError,match='ending_pulse_endpoint_source_or_clock_binding_invalid'):
            select(value,terminal_event_fallback=True)


def test_optin_retains_existing_actual_geometry_and_complete_EOF_refusals():
    for order,reason in ((4,'ending_pulse_complete_original_tail_does_not_fit_bed'),
            (22,'ending_pulse_complete_original_tail_does_not_fit_bed'),
            (28,'ending_pulse_four_regular_observed_bars_required')):
        value=C.actual(order);before=copy.deepcopy(value)
        with pytest.raises(ValueError,match=reason):select(value,terminal_event_fallback=True)
        assert value==before


def test_terminal_endpoint_requires_both_roles_contiguous400ms_with_first_bar_start():
    for role in ('source','drums'):
        for variant in ('hot_EOF','only300ms','starts_one_bar_late'):
            value=earlier_pairs_short_final_endpoint_regular(
                partial_frames=9600 if variant=='starts_one_bar_late' else 4800)
            bins=value['endpoint']['roles'][role]['bins']
            if variant=='hot_EOF':bins[-1].update(rms=1.,sample_peak=2.)
            else:
                cutoff=value['tail']['source_frames']-2400 if variant=='only300ms' else 32000
                for row in bins:
                    if 28000<=row['start_frame']<cutoff:row.update(rms=1.,sample_peak=2.)
                if variant=='starts_one_bar_late':
                    assert value['tail']['source_frames']-cutoff>=3200
            with pytest.raises(ValueError,match='ending_pulse_forward_terminal_decay_not_supported'):
                select(value,terminal_event_fallback=True)
    exact=earlier_pairs_short_final_endpoint_regular()
    for role in ('source','drums'):
        for row in exact['endpoint']['roles'][role]['bins']:
            if 28000<=row['start_frame']<29600:row.update(rms=1.,sample_peak=2.)
    assert select(exact,terminal_event_fallback=True)['ending_decay_evidence']['continuous_terminal_low_frames']==3200
