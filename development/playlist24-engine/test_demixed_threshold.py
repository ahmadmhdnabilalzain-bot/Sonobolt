"""Independent metadata-only diagnostic controls; cloud execution only.

Synthetic Boolean activity cells are never converted into a waveform. These
controls verify replay/admission semantics, not musical accuracy or calibration.
"""
import ast
import copy
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
from types import SimpleNamespace
import sys
import zipfile
import numpy as np
import pytest


def load(name,path=None):
    path=Path(path) if path is not None else Path(__file__).with_name(name+'.py')
    spec=importlib.util.spec_from_file_location('independent_threshold_'+name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


C=load('diagnose_demixed_threshold')
SOURCE=Path(__file__).parent
RATE=44100
FRAMES=20*RATE
STRONG=.2
FLOOR=max(10**(-45/20),STRONG*10**(-24/20))


def diagnostic(source='a'*64):
    return {'sample_rate_hz':RATE,'source_frames':FRAMES,'source_sha256':source,
            'activity_hop_frames':2205,'activity_window_count':400,
            'last_activity_window_frames':2205,'active_window_runs':[[0,400]],
            'active_window_count':400,'strongest_99th_percentile_window_rms':STRONG,
            'threshold_rms':FLOOR}


def grid(source='a'*64):
    return {'status':'estimated','source_sha256':source,'sample_rate_hz':RATE,
            'grid_policy':'local_observed','beats_per_bar':4,
            'beat_frames':list(range(0,FRAMES,22050)),
            'downbeat_frames':list(range(0,FRAMES,88200)),
            'downbeat_indices':list(range(0,40,4)),
            'qualifying_local_four_bar_start_indices':list(range(6))}


def expected_cue():
    return {'cue_source_frame':0,'onset_frame':0,'previous_bar_frame':None,
            'four_bar_activity_fractions':[1.,1.,1.,1.],'active_seconds_in_four_bars':8.,
            'threshold_rms':FLOOR,'strongest_99th_percentile_window_rms':STRONG,
            'status':'estimated','word_onset_verified':False,
            'method':'50ms separated-vocals RMS, relative24dB/absolute45dB floor, sustained4bar occupancy',
            'pickup_frames':0,'one_bar_pickup_available':False,
            'earlier_voice_guard':{'status':'no_earlier_sustained_activity_found',
                'word_onset_verified':False,'audit_windows_are_not_asserted_bars':True,
                'method':'same50ms stem activity and four-group occupancy; actual beat endpoints only',
                'limitations':'A short effect plus later singing can conservatively mimic sustained activity; absence is not proven.'}}


def posterior_fixture():
    count=(FRAMES+4096)//1024+1;prob=np.zeros((count,2),dtype=np.float32)
    beats=list(range(10,count,20));down=list(range(10,count,80))
    prob[beats,0]=.75;prob[down,1]=.75
    # Lower thresholds deliberately expose extra beat peaks; no claim of accuracy.
    prob[list(range(20,count,20)),0]=.2
    beats=[x for x in beats if x*1024<FRAMES];down=[x for x in down if x*1024<FRAMES]
    baseline={'beats_seconds':[x*1024/RATE for x in beats],
        'downbeats_seconds':[x*1024/RATE for x in down],
        'raw_downbeat_association_ledger':[{'raw_downbeat_index':x,'nearest_actual_beat_peak_index':x,'distance_frames':0,'associated':True} for x in down],
        'probability_threshold':.5,'maximum_association_feature_frames':2,
        'method':'demixed_independent_local_probability_peaks_with_explicit_2frame_downbeat_association',
        'meter_or_regular_spacing_enforced':False,'musical_accuracy_established':False}
    buffer=io.BytesIO();np.save(buffer,prob,allow_pickle=False)
    return prob,baseline,buffer.getvalue()


def setup_probe(tmp_path,monkeypatch,*,fault=None):
    import scipy
    repo=tmp_path/'repo';engine=repo/'development/playlist24-engine';engine.mkdir(parents=True)
    for name in ('runner.py','local_grid.py','diagnose_demixed.py'):
        (engine/name).write_bytes((SOURCE/name).read_bytes())
    script=engine/'diagnose_demixed_threshold.py';script.write_bytes(Path(C.__file__).read_bytes())
    monkeypatch.setattr(C,'__file__',str(script))
    renderer=C.load_renderer(repo)
    state={'grids':[],'audio_attempts':0}
    def forbidden(*a,**kw):state['audio_attempts']+=1;raise AssertionError('No waveform operation is allowed in a retained-mask replay')
    renderer.select_vocal_cue=forbidden;renderer.validate_pcm=forbidden;renderer._rms=forbidden
    def observed(report,sha,frames,rate,*,grid_policy):
        assert report['source_sha256']==sha and frames==FRAMES and rate==RATE and grid_policy=='local_observed'
        value=report['analysis']['rhythm']['probability_threshold'];state['grids'].append((sha,value))
        if value<=.2:raise ValueError('local_observed_no_supported_four_bar_run')
        return grid(sha)
    renderer.grid_from_rhythm=observed
    monkeypatch.setattr(C,'load_renderer',lambda r:renderer)
    probabilities,baseline,npy=posterior_fixture();members={}
    for order in (12,17):
        source=('a' if order==12 else 'b')*64
        inputs={'files':{'source':{'sha256':source}},'whole_PCM':{'vocals':{'frames':FRAMES,'sample_rate_hz':RATE,'channels':2,'PCM_sha256':'c'*64}}}
        d=diagnostic(source);original={'grid':grid(source),'cue':expected_cue(),'status':'cue_estimate_returned_not_accepted','refusal_diagnostics':[]}
        documents={'INPUTS.json':inputs,'POSTERIOR.json':{'probabilities_identity':C.identity(npy)},'REFERENCE-CUE.json':{'refusal_diagnostics':[d]},'DEMIXED-local_observed-CUE.json':original,'PEAK-HYPOTHESIS.json':copy.deepcopy(baseline)}
        if order==12:
            if fault=='mask':documents['REFERENCE-CUE.json']['refusal_diagnostics'][0]['active_window_count']=399
            if fault=='source_clock':documents['REFERENCE-CUE.json']['refusal_diagnostics'][0]['sample_rate_hz']=48000
            if fault=='raw_identity':documents['POSTERIOR.json']['probabilities_identity']['sha256']='0'*64
            if fault=='baseline':documents['DEMIXED-local_observed-CUE.json']['cue']['onset_frame']=1
        for name,value in documents.items():members[f'_temp/demixed-comparisons/{order}/'+name]=json.dumps(value).encode()
        members[f'_temp/demixed-comparisons/{order}/PROBABILITIES.npy']=npy
        members[f'_temp/demixed-comparisons/{order}/RAW-LOGITS.npy']=npy
    for n in range(60-len(members)):members[f'_evidence/filler-{n:02d}.json']=b'{}'
    archive=tmp_path/'original-compact.zip';stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w') as z:
        for name,value in members.items():z.writestr(name,value)
    archive.write_bytes(stream.getvalue())
    config={'thresholds':list(C.THRESHOLDS),'orders':list(C.ORDERS),
        'reused_files':{'development/playlist24-engine/'+name:C.identity((engine/name).read_bytes()) for name in ('runner.py','local_grid.py','diagnose_demixed.py')},
        'dependency_versions':{'numpy':np.__version__,'scipy':scipy.__version__},
        'diagnostic_actual':C.identity(archive.read_bytes())}
    (engine/'THRESHOLD-SOURCE.json').write_text(json.dumps(config),encoding='utf8')
    if fault=='code':(engine/'local_grid.py').write_bytes(b'changed source before interpretation')
    if fault=='archive':archive.write_bytes(archive.read_bytes()+b'changed archive')
    work=tmp_path/'out'
    return SimpleNamespace(archive=archive,work=work,config=config,state=state,renderer=renderer,
        run=lambda:C.probe(archive,work),engine=engine)


def test_peak_AST_changes_only_declared_heights_and_label(tmp_path):
    source=(SOURCE/'diagnose_demixed.py').read_bytes();prob,expected,_=posterior_fixture()
    peak,observed=C.peak_function(source)
    original=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='peak_hypothesis')
    assert observed==C.identity(ast.dump(original).encode()) and peak(prob,FRAMES,.5)==expected
    lower=peak(prob,FRAMES,.1)
    assert len(lower['beats_seconds'])>len(expected['beats_seconds'])
    assert lower['downbeats_seconds']==expected['downbeats_seconds'] and lower['probability_threshold']==.1
    with pytest.raises(ValueError,match='binding_invalid'):
        C.peak_function(source.replace(b'height=.5',b'height=.4',1))


def test_retained_mask_rejects_source_clock_runs_counts_and_threshold_tampering():
    inputs={'files':{'source':{'sha256':'a'*64}},'whole_PCM':{'vocals':{'frames':FRAMES}}}
    mask,rate,frames,strongest,threshold=C.active_mask(diagnostic(),inputs)
    assert mask.dtype==bool and len(mask)==400 and mask.all() and (rate,frames,strongest,threshold)==(RATE,FRAMES,STRONG,FLOOR)
    bads=[dict(diagnostic(),source_sha256='b'*64),dict(diagnostic(),sample_rate_hz=48000),dict(diagnostic(),source_frames=True),dict(diagnostic(),active_window_runs=[[0,201],[200,400]]),dict(diagnostic(),active_window_count=399),dict(diagnostic(),last_activity_window_frames=1),dict(diagnostic(),threshold_rms=FLOOR*2)]
    for changed in bads:
        with pytest.raises(ValueError,match='binding_invalid'):C.active_mask(changed,inputs)


def test_real_cue_continuation_replays_boolean_cells_without_audio(tmp_path):
    renderer=C.load_renderer(SOURCE.parents[1])
    replay,whole,tail=C.mask_cue_function(renderer,(SOURCE/'runner.py').read_bytes())
    events=[];answer=replay(np.ones(400,dtype=bool),grid(),RATE,STRONG,FLOOR,FRAMES,events.append)
    assert answer==expected_cue() and events==[]
    assert whole['bytes']>tail['bytes']>0 and len(whole['sha256'])==len(tail['sha256'])==64
    with pytest.raises(ValueError,match='no_four_bar_sustained_vocal_cue'):
        replay(np.zeros(400,dtype=bool),grid(),RATE,STRONG,FLOOR,FRAMES,events.append)


def test_archive_requires_original_identity_CRC_paths_and_member_set(tmp_path):
    def make(name,entries,*,corrupt=False):
        path=tmp_path/name;raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w') as z:
            for p,b in entries:z.writestr(p,b)
        data=raw.getvalue()
        if corrupt:
            changed=bytearray(data);offset=30+int.from_bytes(changed[26:28],'little')+int.from_bytes(changed[28:30],'little');changed[offset]^=1;data=bytes(changed)
        path.write_bytes(data);return path,C.identity(data)
    good=[(f'fixed/{i}.json',b'{}') for i in range(60)]
    path,spec=make('good.zip',good);assert len(C.retained_archive(path,spec).infolist())==60
    wrong=dict(spec,sha256='0'*64)
    with pytest.raises(ValueError,match='binding_invalid'):C.retained_archive(path,wrong)
    link=zipfile.ZipInfo('fixed/link.json');link.create_system=3;link.external_attr=0o120777<<16
    badsets=[good[:-1],good[:-1]+[('../escape.json',b'{}')],good[:-1]+[('song.mp3',b'audio')],good[:-1]+[(link,b'target')],good[:-1]+[good[0]]]
    for n,entries in enumerate(badsets):
        path,spec=make(f'bad-{n}.zip',entries)
        with pytest.raises(ValueError):C.retained_archive(path,spec)
    path,spec=make('CRC.zip',good,corrupt=True)
    with pytest.raises((ValueError,zipfile.BadZipFile)):C.retained_archive(path,spec)


def test_all_ten_sensitivity_outcomes_and_point5_reproduce_without_waveform(tmp_path,monkeypatch):
    x=setup_probe(tmp_path,monkeypatch);before=x.archive.read_bytes();answer=x.run()
    assert answer['status']=='retained_threshold_diagnostic_complete' and len(answer['outcomes'])==10
    assert [(r['order'],r['diagnostic_threshold']) for r in answer['outcomes']]==[(o,t) for o in (12,17) for t in (.1,.2,.3,.4,.5)]
    assert len(x.state['grids'])==10 and x.state['audio_attempts']==0
    assert sum(r['status']=='grid_refused' for r in answer['outcomes'])==4
    assert answer['baseline_point5_exact_reproduction'] is True and answer['activity_mask_recomputed_from_audio'] is False
    assert answer['new_audio_model_provider_requests']==0 and answer['activation'] is answer['musical_acceptance'] is False
    assert len(list(x.work.glob('CASE-*.json')))==10 and x.archive.read_bytes()==before
    for order in (12,17):
        r=json.loads((x.work/f'CASE-{order}-THRESHOLD-05.json').read_bytes());assert r['cue']==expected_cue()


def test_point5_baseline_mismatch_prevents_complete_and_keeps_prior_observations(tmp_path,monkeypatch):
    x=setup_probe(tmp_path,monkeypatch,fault='baseline')
    with pytest.raises(ValueError,match='binding_invalid'):x.run()
    assert not (x.work/'THRESHOLD-RESULT.json').exists() and len(list(x.work.glob('CASE-*.json')))==4
    assert x.state['audio_attempts']==0


def test_bad_original_archive_code_raw_mask_or_clock_cannot_complete(tmp_path,monkeypatch):
    for fault in ('archive','code','raw_identity','mask','source_clock'):
        with monkeypatch.context() as patch:
            x=setup_probe(tmp_path/fault,patch,fault=fault)
            with pytest.raises(ValueError,match='binding_invalid'):x.run()
            assert not (x.work/'THRESHOLD-RESULT.json').exists() and x.state['grids']==[] and x.state['audio_attempts']==0


def test_CLI_deadline_and_unknown_errors_publish_only_safe_owned_failure(tmp_path,monkeypatch,capsys):
    x=setup_probe(tmp_path/'deadline',monkeypatch)
    clock=iter((0.,600.));monkeypatch.setattr(C,'time',SimpleNamespace(monotonic=lambda:next(clock)))
    monkeypatch.setattr(sys,'argv',['probe','--archive',str(x.archive),'--work-root',str(x.work)])
    assert C.main()==2
    failure=json.loads((x.work/'THRESHOLD-FAILED.json').read_bytes())
    assert failure['reason']=='threshold_diagnostic_deadline' and not (x.work/'THRESHOLD-RESULT.json').exists()
    other=tmp_path/'unowned';other.mkdir()
    monkeypatch.setattr(C,'probe',lambda *a,**kw:(_ for _ in ()).throw(ValueError('https://private.invalid/?key=SECRET')))
    monkeypatch.setattr(sys,'argv',['probe','--archive',str(x.archive),'--work-root',str(other)])
    assert C.main()==2 and not (other/'THRESHOLD-FAILED.json').exists()
    text=capsys.readouterr().out;assert 'private.invalid' not in text and 'SECRET' not in text
