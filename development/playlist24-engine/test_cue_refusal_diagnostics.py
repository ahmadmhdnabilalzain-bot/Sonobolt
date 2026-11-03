"""Cue instrumentation controls: cloud-only execution, synthetic evidence only."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

HERE=Path(__file__).resolve().parent


def load(name):
    spec=importlib.util.spec_from_file_location('cue_diagnostic_control_'+name,HERE/(name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_real_guard_refusal_retains_exact_proposed_and_earlier_evidence_without_override():
    T=load('test_local_grid');R=T.load('runner')
    report,frames,*_=T.synthetic([3,5]*4+[4]*8)
    grid=R.grid_from_rhythm(report,'a'*64,frames,8000,grid_policy='local_observed')
    vocals=np.zeros((frames,2),dtype=np.float32)
    vocals[:64000]=.125;vocals[128000:192000]=.125
    before=vocals.tobytes();retained=[]
    with pytest.raises(ValueError,match='^earlier_sustained_voice_precedes_supported_local_cue$'):
        R.select_vocal_cue(vocals,grid,8000)
    with pytest.raises(ValueError,match='^earlier_sustained_voice_precedes_supported_local_cue$'):
        R.select_vocal_cue(vocals,grid,8000,diagnostic_sink=retained.append)
    assert len(retained)==1 and vocals.tobytes()==before
    row=json.loads(json.dumps(retained[0],allow_nan=False))
    assert row['schema']=='playlist24-vocal-guard-refusal-diagnostics-v1'
    assert row['source_sha256']=='a'*64 and row['sample_rate_hz']==8000 and row['source_frames']==frames
    assert row['activity_hop_frames']==400 and row['active_window_runs']==[[0,160],[320,480]]
    assert row['active_window_count']==320 and row['activity_window_count']==len(range(0,frames,400))
    reconstructed=[False]*row['activity_window_count']
    for a,b in row['active_window_runs']:reconstructed[a:b]=[True]*(b-a)
    expected=[bool(np.any(vocals[i:i+400])) for i in range(0,frames,400)]
    assert reconstructed==expected
    assert row['last_activity_window_frames']==frames-(len(expected)-1)*400
    assert row['proposed_cue']['onset_frame']==128000 and row['candidate_count']>=1
    assert row['earlier_voice_guard']['onset_frame']==0 and row['earlier_voice_guard']['active_seconds']>=3
    assert row['earlier_voice_guard']['audit_windows_are_not_asserted_bars'] is True
    assert row['threshold_rms']==row['proposed_cue']['threshold_rms']
    assert row['strongest_99th_percentile_window_rms']==row['proposed_cue']['strongest_99th_percentile_window_rms']
    assert row['guard_unchanged'] is True and row['word_onset_verified'] is row['musical_acceptance'] is False
    assert not any(key in row for key in ('path','lyrics','audio','samples','recording_name'))
    def write_failed(row):raise OSError('synthetic diagnostic sink failure')
    with pytest.raises(OSError):R.select_vocal_cue(vocals,grid,8000,diagnostic_sink=write_failed)
    assert vocals.tobytes()==before


def test_success_and_other_refusal_paths_keep_existing_results_and_never_call_sink():
    T=load('test_local_grid');R=T.load('runner')
    report,frames,*_=T.synthetic([4]*16)
    local=R.grid_from_rhythm(report,'a'*64,frames,8000,grid_policy='local_observed')
    global_grid=R.grid_from_rhythm(report,'a'*64,frames,8000)
    vocals=np.zeros((frames,2),dtype=np.float32);vocals[128000:192000]=.125
    calls=[]
    for grid in (local,global_grid):
        expected=R.select_vocal_cue(vocals,grid,8000)
        assert R.select_vocal_cue(vocals,grid,8000,diagnostic_sink=calls.append)==expected
    with pytest.raises(ValueError,match='^no_supported_sustained_vocal_activity$'):
        R.select_vocal_cue(np.zeros_like(vocals),local,8000,diagnostic_sink=calls.append)
    for start in (8000,24000,40000,56000):vocals[start:start+1600]=.125
    vocals[128000:192000]=0
    with pytest.raises(ValueError,match='^no_four_bar_sustained_vocal_cue$'):
        R.select_vocal_cue(vocals,local,8000,diagnostic_sink=calls.append)
    assert calls==[]


def test_local_renderer_saves_bound_diagnostic_before_refusal_and_never_masters(tmp_path,monkeypatch):
    B=load('test_runner');R=B.D
    job,arrays,state=B.render_seam(tmp_path,monkeypatch)
    captured={}
    def refuse(vocals,grid,rate=44100,*,diagnostic_sink=None):
        assert vocals is arrays['vocals'] and grid['grid_policy']=='local_observed'
        assert callable(diagnostic_sink)
        payload={'schema':'synthetic_boundary_projection','source_sha256':grid['source_sha256'],
            'source_frames':len(vocals),'sample_rate_hz':rate,'guard_unchanged':True}
        captured.update(payload);diagnostic_sink(payload)
        raise ValueError('earlier_sustained_voice_precedes_supported_local_cue')
    monkeypatch.setattr(R,'select_vocal_cue',refuse)
    root=tmp_path/'local-refused'
    with pytest.raises(ValueError,match='^earlier_sustained_voice_precedes_supported_local_cue$'):
        R.render_saved(job,root,review_policy='reference_engineering',grid_policy='local_observed')
    row=json.loads((root/'CUE-REFUSAL-DIAGNOSTICS.json').read_text(encoding='utf8'))
    assert {k:row[k] for k in captured}==captured
    assert row['grid_publication_identity']==R.identity(root/'GRID.json')
    assert row['input_identities']=={role:R.identity(Path(job['inputs'][role]['path'])) for role in ('source','vocals')}
    assert state['masters']==[]
    assert not (root/'CUE.json').exists() and not (root/'DONOR.json').exists()
    assert not (root/'export/RESULT.json').exists() and not (root/'unmastered.wav').exists()
    for role,path in job['inputs'].items():assert R.identity(Path(path['path']))['sha256']==path['sha256']
