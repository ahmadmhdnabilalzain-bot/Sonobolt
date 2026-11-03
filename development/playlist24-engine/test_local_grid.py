"""Source-only authored controls; execute with the guarded cloud suite only.

Observed arrays below are selected verbatim from retained final0 reports, not
audio or annotations. Synthetic activity demonstrates software safeguards only.
"""
import base64
import copy
import importlib.util
import json
from pathlib import Path
import zlib

import numpy as np
import pytest

HERE=Path(__file__).resolve().parent
FIXTURES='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'


def load(name):
    spec=importlib.util.spec_from_file_location('independent_local_'+name,HERE/(name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def actual(order):
    return json.loads(zlib.decompress(base64.b64decode(FIXTURES)))[str(order)]


def synthetic(spacings,*,widths=None,rate=8000):
    """Make model events on explicit variable-width intervals, no audio inference."""
    widths=widths or [pulse_count*4000 for pulse_count in spacings]
    assert len(widths)==len(spacings)
    beats=[0];indices=[0];downbeats=[0]
    for pulse_count,width in zip(spacings,widths):
        start=beats[-1]
        beats.extend(start+round(width*i/pulse_count) for i in range(1,pulse_count+1))
        indices.append(len(beats)-1);downbeats.append(beats[-1])
    frames=beats[-1]+rate
    report={'status':'complete','source_sha256':'a'*64,'analysis':{'rhythm':{
        'status':'estimated','beats_seconds':[v/rate for v in beats],
        'downbeats_seconds':[v/rate for v in downbeats],'method':'synthetic_observed_events'}}}
    return report,frames,beats,downbeats,indices


def local_grid(report,frames,rate=8000):
    return load('runner').grid_from_rhythm(report,report['source_sha256'],frames,rate,grid_policy='local_observed')


def test_actual_unique_four_local_run_admits_without_rewriting_global_failure_or_events():
    R=load('runner');f=actual(12);report=f['report'];before=copy.deepcopy(report)
    with pytest.raises(ValueError,match='^unsupported_or_inconsistent_observed_meter$'):
        R.grid_from_rhythm(report,report['source_sha256'],f['frames'],f['rate'])
    grid=R.grid_from_rhythm(report,report['source_sha256'],f['frames'],f['rate'],grid_policy='local_observed')
    rhythm=report['analysis']['rhythm']
    assert report==before and grid['beat_frames']==[round(x*f['rate']) for x in rhythm['beats_seconds']]
    assert grid['downbeat_frames']==[round(x*f['rate']) for x in rhythm['downbeats_seconds']]
    assert grid['raw_global_beat_spacing_histogram']=={'1':1,'2':71,'4':64}
    assert grid['beats_per_bar']==4 and grid['grid_policy']=='local_observed'
    assert grid['global_meter_consistency_established'] is False and grid['professional_qualified'] is False
    assert grid['all_raw_events_retained'] is True and grid['invented_or_projected_anchors']==0
    assert sum(x['bars']==8 for x in grid['qualified_local_runs'])==26
    assert sum(x['bars']==4 for x in grid['qualified_local_runs'])==43
    evidence=grid['local_observed_evidence']
    assert evidence['policy']=='unique_local_observed_runs_v1' and type(evidence['policy_version']) is int and evidence['policy_version']==1
    assert evidence['source_sha256']==report['source_sha256'] and evidence['musical_phase_independently_verified'] is False
    for run in grid['qualified_local_runs']:
        i=run['start_downbeat_index'];count=run['bars'];bounds=grid['downbeat_frames'][i:i+count+1]
        assert run['bar_offsets_frames']==[x-bounds[0] for x in bounds]
        assert run['start_frame']==bounds[0] and run['end_frame']==bounds[-1]
        assert run['maximum_relative_bar_width_deviation']<=.03 and run['all_boundaries_are_original_model_events'] is True


def test_actual_three_six_local_ambiguity_refuses_instead_of_picking_more_windows():
    R=load('runner');f=actual(27);report=f['report'];before=copy.deepcopy(report)
    with pytest.raises(ValueError,match='^local_observed_supported_meter_ambiguous$'):
        R.grid_from_rhythm(report,report['source_sha256'],f['frames'],f['rate'],grid_policy='local_observed')
    assert report==before
    with pytest.raises(ValueError,match='^unsupported_or_inconsistent_observed_meter$'):
        R.grid_from_rhythm(report,report['source_sha256'],f['frames'],f['rate'])


def test_local_grid_source_binding_and_malformed_model_events_refuse():
    R=load('runner');report,frames,_,_,_=synthetic([4]*8)
    with pytest.raises(ValueError,match='^rhythm_source_binding_invalid$'):
        R.grid_from_rhythm(report,'b'*64,frames,8000,grid_policy='local_observed')
    negatives=[]
    for field in ('beats_seconds','downbeats_seconds'):
        for replacement in (True,float('nan'),float('inf'),-1.,frames/8000+1.):
            bad=copy.deepcopy(report);bad['analysis']['rhythm'][field][1]=replacement;negatives.append(bad)
        bad=copy.deepcopy(report);bad['analysis']['rhythm'][field][1]=bad['analysis']['rhythm'][field][0];negatives.append(bad)
    for bad in negatives:
        with pytest.raises(ValueError,match='^rhythm_events_invalid$'):
            R.grid_from_rhythm(bad,'a'*64,frames,8000,grid_policy='local_observed')
    bad=copy.deepcopy(report);bad['analysis']['rhythm']['beats_seconds'][1]=.00001
    with pytest.raises(ValueError,match='^rhythm_native_event_collision$'):
        R.grid_from_rhythm(bad,'a'*64,frames,8000,grid_policy='local_observed')
    bad=copy.deepcopy(report);bad['analysis']['rhythm']['downbeats_seconds'][1]+=.001
    with pytest.raises(ValueError,match='^downbeat_not_observed_on_beat$'):
        R.grid_from_rhythm(bad,'a'*64,frames,8000,grid_policy='local_observed')
    for value in (True,7999,192001):
        with pytest.raises(ValueError,match='^rhythm_source_binding_invalid$'):
            R.grid_from_rhythm(report,'a'*64,frames,value,grid_policy='local_observed')
    two,frames,*_=synthetic([2]*12)
    with pytest.raises(ValueError,match='^local_observed_no_supported_four_bar_run$'):
        R.grid_from_rhythm(two,'a'*64,frames,8000,grid_policy='local_observed')


def test_local_width_bound_is_uniform_and_only_original_event_offsets_are_returned():
    L=load('local_grid')
    for last,accepted in ((16478,True),(16482,False)):
        _,_,beats,downbeats,indices=synthetic([4]*4,widths=[16000]*3+[last])
        original=copy.deepcopy((beats,downbeats,indices))
        if not accepted:
            with pytest.raises(ValueError,match='^local_observed_no_supported_four_bar_run$'):
                L.build_local_grid(beats,downbeats,indices,rate=8000,source_sha256='a'*64,method='synthetic')
            continue
        grid=L.build_local_grid(beats,downbeats,indices,rate=8000,source_sha256='a'*64,method='synthetic')
        assert (beats,downbeats,indices)==original
        assert len(grid['qualified_local_runs'])==1 and grid['qualified_local_runs'][0]['bars']==4
        assert grid['qualified_local_runs'][0]['bar_offsets_frames']==downbeats
        assert grid['qualified_local_runs'][0]['maximum_relative_bar_width_deviation']<.03
        grid['beat_frames'][0]=123
        assert beats[0]==0  # The caller's retained model events are not aliased.


def test_connected_local_cue_refuses_skipping_earlier_sustained_voice_in_irregular_region(monkeypatch):
    R=load('runner');L=load('local_grid')
    report,frames,*_=synthetic([3,5]*4+[4]*8)
    grid=R.grid_from_rhythm(report,'a'*64,frames,8000,grid_policy='local_observed')
    vocals=np.zeros((frames,2),dtype=np.float32)
    vocals[:64000]=.125  # Eight seconds of earlier synthetic activity.
    vocals[128000:192000]=.125
    monkeypatch.setattr(R,'load_local_grid',lambda:L)
    with monkeypatch.context() as scoped:
        scoped.setattr(L,'earlier_sustained_voice',lambda *a,**k:{'status':'no_earlier_sustained_activity_found'})
        counterfactual=R.select_vocal_cue(vocals,grid,8000)
    assert counterfactual['onset_frame']==128000
    with pytest.raises(ValueError,match='^earlier_sustained_voice_precedes_supported_local_cue$'):
        R.select_vocal_cue(vocals,grid,8000)
    active=[True]*160+[False]*160+[True]*160+[False]*((frames//400)-480+1)
    guard=L.earlier_sustained_voice(active,grid,hop=400,rate=8000,selected_onset_frame=128000)
    assert guard['status']=='earlier_sustained_activity_estimated' and guard['onset_frame']==0
    assert guard['active_seconds']>=3 and guard['audit_windows_are_not_asserted_bars'] is True
    assert guard['word_onset_verified'] is False


def test_short_vocal_effects_do_not_become_a_sustained_cue_or_earlier_phrase():
    R=load('runner');L=load('local_grid');report,frames,*_=synthetic([4]*12)
    grid=R.grid_from_rhythm(report,'a'*64,frames,8000,grid_policy='local_observed')
    vocals=np.zeros((frames,2),dtype=np.float32)
    for start in (8000,24000,40000,56000):vocals[start:start+1600]=.125
    with pytest.raises(ValueError,match='^no_four_bar_sustained_vocal_cue$'):
        R.select_vocal_cue(vocals,grid,8000)
    active=[False]*((frames+399)//400)
    for start in (20,60,100,140):active[start:start+4]=[True]*4
    guard=L.earlier_sustained_voice(active,grid,hop=400,rate=8000,selected_onset_frame=128000)
    assert guard['status']=='no_earlier_sustained_activity_found' and guard['word_onset_verified'] is False


def test_supported_later_voice_with_distant_short_effect_preserves_first_observed_cue():
    R=load('runner');report,frames,*_=synthetic([4]*16)
    grid=R.grid_from_rhythm(report,'a'*64,frames,8000,grid_policy='local_observed')
    vocals=np.zeros((frames,2),dtype=np.float32)
    vocals[8000:9600]=.125
    vocals[128000:192000]=.125
    cue=R.select_vocal_cue(vocals,grid,8000)
    assert cue['onset_frame']==cue['cue_source_frame']==128000
    assert cue['cue_source_frame'] in grid['downbeat_frames'] and cue['pickup_frames']==0
    assert cue['earlier_voice_guard']['status']=='no_earlier_sustained_activity_found'
    assert cue['word_onset_verified'] is False and cue['status']=='estimated'


def test_default_global_policy_and_supported_three_six_semantics_stay_explicit(monkeypatch):
    R=load('runner');report,frames,*_=synthetic([4]*8)
    def forbidden():raise AssertionError('Default global mode must not load the local helper.')
    with monkeypatch.context() as scoped:
        scoped.setattr(R,'load_local_grid',forbidden)
        default=R.grid_from_rhythm(report,'a'*64,frames,8000)
        explicit=R.grid_from_rhythm(report,'a'*64,frames,8000,grid_policy='global')
    assert default==explicit and 'local_observed_evidence' not in default and 'grid_policy' not in default
    assert default['beats_per_bar']==4 and default['professional_qualified'] is False
    with pytest.raises(ValueError,match='^unsupported_explicit_grid_policy$'):
        R.grid_from_rhythm(report,'a'*64,frames,8000,grid_policy='unknown')
    for meter in (3,6):
        report,frames,*_=synthetic([meter]*8)
        grid=R.grid_from_rhythm(report,'a'*64,frames,8000,grid_policy='local_observed')
        assert grid['beats_per_bar']==meter and sum(x['bars']==8 for x in grid['qualified_local_runs'])==1
