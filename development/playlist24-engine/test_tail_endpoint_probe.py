"""Independent endpoint controls; synthetic WAV creation executes on cloud only.

No source song, model, network or renderer is used by these controls. Energy and
zero counts deliberately provide no words, cue choice or musical acceptance.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import soundfile as sf
import pytest


def load():
    path=Path(__file__).with_name('tail_endpoint_probe.py')
    spec=importlib.util.spec_from_file_location('independent_tail_endpoint_probe',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


P=load()
RATE=44100


def dump(path,value):
    path.write_text(json.dumps(value,allow_nan=False),encoding='utf-8')


def references(frames=12*RATE+RATE//2):
    beats=list(range(0,frames+1,RATE//4));anchors=beats[::4]
    grid=dict(status='estimated',sample_rate_hz=RATE,source_sha256='a'*64,
        beat_frames=beats,downbeat_frames=anchors,downbeat_indices=list(range(0,len(beats),4)),beats_per_bar=4)
    tail=dict(schema='observed-tail-bar-energy-v1',status='tail_analysis_complete',rate=RATE,
        source_frames=frames,observed_downbeats_frames=anchors[-13:],original_vocal_stem_PCM_sha256='b'*64,
        terminal_partial=dict(start_frame=anchors[-1],end_frame=frames,frames=frames-anchors[-1],
            duration_seconds=(frames-anchors[-1])/RATE,is_complete_observed_bar=False,
            status='measured' if frames>anchors[-1] else 'empty_at_observed_EOF'))
    donor=dict(repeat=1,bar_offsets_frames=list(range(0,8*RATE+1,RATE)))
    return grid,tail,donor


def prepare(tmp_path):
    frames=12*RATE+RATE//2;arrays={};inputs={}
    native=tmp_path/'native';native.mkdir()
    for role,level in (('source',.25),('drums',.125),('other',.0625),('vocals',.03125),('bass',.015625)):
        value=np.full((frames,2),level,np.float32);arrays[role]=value
        path=native/(role+'.wav');sf.write(path,value,RATE,format='WAV',subtype='FLOAT')
        inputs[role]=dict(path=str(path),sha256=P.identity(path)['sha256'])
    job=native/'job.json';dump(job,dict(inputs=inputs))
    grid,tail,donor=references(frames)
    grid['source_sha256']=inputs['source']['sha256']
    tail['original_vocal_stem_PCM_sha256']=hashlib.sha256(np.asarray(arrays['vocals'],dtype='<f4').tobytes()).hexdigest()
    paths=[]
    for name,value in (('grid',grid),('tail',tail),('donor',donor)):
        path=tmp_path/(name+'.json');dump(path,value);paths.append(path)
    return job,*paths,tmp_path/'measurements',arrays


def test_reference_interval_and_donor_are_descriptions_not_invented_anchors_or_selections():
    grid,tail,donor=references();before=copy.deepcopy((grid,tail,donor))
    result=P.references(grid,tail,donor,source_sha256='a'*64,frames=tail['source_frames'])
    last=result['last_complete_observed_interval']
    assert (last['start_frame'],last['end_frame'])==tuple(grid['downbeat_frames'][-2:])
    assert last['observed_beats']==4 and last['frames']==RATE
    assert result['retained_terminal_partial_frames']==RATE//2
    assert result['effective_eight_bar_bed_frames']==8*RATE
    assert result['reference_is_not_a_selection_or_invented_anchor'] is True
    assert tail['source_frames'] not in grid['downbeat_frames']
    assert not any(key in result for key in ('entry_frame','selected_cue','trim_frame'))
    assert (grid,tail,donor)==before


def test_reference_source_grid_typed_clock_vocal_digest_and_EOF_span_refuse_forgery():
    grid,tail,donor=references();frames=tail['source_frames']
    mutations=[lambda g,t,d:g.update(source_sha256='c'*64),
        lambda g,t,d:g.update(sample_rate_hz=44100.),lambda g,t,d:t.update(rate=44100.),
        lambda g,t,d:g['downbeat_indices'].__setitem__(1,True),
        lambda g,t,d:t['observed_downbeats_frames'].pop(),
        lambda g,t,d:t.update(original_vocal_stem_PCM_sha256='not-a-digest'),
        lambda g,t,d:t['terminal_partial'].update(end_frame=frames-1),
        lambda g,t,d:t['terminal_partial'].update(frames=True),
        lambda g,t,d:t['terminal_partial'].update(duration_seconds=True),
        lambda g,t,d:t['terminal_partial'].update(is_complete_observed_bar=True),
        lambda g,t,d:d.update(repeat=True),lambda g,t,d:d['bar_offsets_frames'].__setitem__(2,False)]
    for mutate in mutations:
        g,t,d=copy.deepcopy((grid,tail,donor));mutate(g,t,d)
        with pytest.raises(ValueError):P.references(g,t,d,source_sha256='a'*64,frames=frames)


def test_cloud_FLOAT_stream_hashes_entire_original_but_retains_exact_last60_seconds():
    # Fixed synthetic61s+17f means the retention edge is not a100ms boundary.
    # This exercises prefix hashing and chunk splitting without a source recording.
    import tempfile
    with tempfile.TemporaryDirectory() as directory:
        frames=61*RATE+17;value=np.zeros((frames,2),np.float32)
        value[:,0]=.25;value[0,0]=.5;value[-17:,1]=-.125
        path=Path(directory)/'controlled.wav';sf.write(path,value,RATE,format='WAV',subtype='FLOAT')
        before=P.identity(path);start=frames-60*RATE;result=P.measure(path,frames,start)
        assert result['full_original_PCM_sha256']==hashlib.sha256(np.asarray(value,dtype='<f4').tobytes()).hexdigest()
        assert result['decoded_frames']==frames and result['window_start_frame']==start
        rows=result['bins'];assert len(rows)==600
        assert rows[0]['start_frame']==start and rows[-1]['end_frame']==frames
        assert all(a['end_frame']==b['start_frame'] for a,b in zip(rows,rows[1:]))
        assert sum(row['frames'] for row in rows)==60*RATE
        assert max(row['sample_peak'] for row in rows)==.25 # prefix .5 excluded from rows, included in SHA
        assert rows[-1]['per_channel_sample_peak']==[.25,.125]
        assert rows[-1]['per_channel_exact_zero_samples']==[0,RATE//10-17]
        assert P.identity(path)==before


def test_cloud_native_rate_channel_frame_and_nonfinite_PCM_refuse_without_export(tmp_path):
    value=np.zeros((RATE,2),np.float32)
    for name,rate,data,declared in (('rate',48000,value,RATE),('channel',RATE,value[:,:1],RATE),
            ('frames',RATE,value,RATE+1)):
        path=tmp_path/(name+'.wav');sf.write(path,data,rate,format='WAV',subtype='FLOAT')
        with pytest.raises(ValueError,match='endpoint_native_header_changed'):P.measure(path,declared,0)
    value[10,0]=float('nan');path=tmp_path/'nonfinite.wav';sf.write(path,value,RATE,format='WAV',subtype='FLOAT')
    with pytest.raises(ValueError,match='endpoint_invalid_native_PCM_or_short_read'):P.measure(path,RATE,0)
    assert not (tmp_path/'ENDPOINT-MEASUREMENTS.json').exists()


def test_connected_probe_rehashes_full_vocal_and_inputs_and_never_deletes_or_selects(tmp_path):
    job,grid,tail,donor,output,arrays=prepare(tmp_path)
    paths=[job,grid,tail,donor]+list(job.parent.glob('*.wav'));before={str(p):P.identity(p) for p in paths}
    report=P.probe(job,grid,tail,donor,output)
    assert report['status']=='endpoint_measurements_complete' and report['full_vocal_PCM_binding_verified'] is True
    assert report['whole_source_EOF_preserved_and_measured'] is True
    assert report['audio_exports']==report['model_calls']==report['provider_requests']==0
    assert report['selection_or_trim_applied'] is report['musical_acceptance'] is False
    assert set(report['roles'])=={'source','drums','other','vocals'}
    for role,value in arrays.items():
        if role=='bass':continue
        assert report['roles'][role]['full_original_PCM_sha256']==hashlib.sha256(np.asarray(value,dtype='<f4').tobytes()).hexdigest()
        assert report['roles'][role]['decoded_frames']==len(value)
    assert {str(p):P.identity(p) for p in paths}==before
    assert {p.name for p in output.iterdir()}=={'ENDPOINT-MEASUREMENTS.json'}
    assert json.loads((output/'ENDPOINT-MEASUREMENTS.json').read_bytes())==report


def test_probe_file_SHA_owned_path_full_vocal_and_final_readback_required(tmp_path,monkeypatch):
    for fault,reason in (('file_hash','endpoint_input_identity_mismatch'),
            ('foreign_path','endpoint_owned_normalized_file_required'),
            ('vocal_pcm','endpoint_full_vocal_PCM_identity_mismatch'),
            ('input_changed','endpoint_input_changed_during_measurement'),
            ('reference_changed','endpoint_reference_changed_during_measurement')):
        with monkeypatch.context() as patch:
            root=tmp_path/fault;root.mkdir();job,grid,tail,donor,output,arrays=prepare(root)
            if fault in ('file_hash','foreign_path'):
                record=json.loads(job.read_bytes())
                if fault=='file_hash':record['inputs']['source']['sha256']='0'*64
                else:
                    foreign=root/'foreign.wav';foreign.write_bytes((job.parent/'source.wav').read_bytes())
                    record['inputs']['source']['path']=str(foreign)
                dump(job,record)
            if fault=='vocal_pcm':
                record=json.loads(tail.read_bytes());record['original_vocal_stem_PCM_sha256']='0'*64;dump(tail,record)
            original=P.measure;calls=[]
            def measured(path,frames,start):
                result=original(path,frames,start);calls.append(Path(path).stem)
                if len(calls)==4:
                    if fault=='input_changed':
                        with (job.parent/'drums.wav').open('ab') as stream:stream.write(b'changed')
                    elif fault=='reference_changed':dump(donor,{'changed':True})
                return result
            patch.setattr(P,'measure',measured)
            with pytest.raises(ValueError,match=reason):P.probe(job,grid,tail,donor,output)
            assert not (output/'ENDPOINT-MEASUREMENTS.json').exists()
            assert all((job.parent/(role+'.wav')).exists() for role in arrays)


def load_case():
    path=Path(__file__).with_name('endpoint_case.py')
    spec=importlib.util.spec_from_file_location('independent_endpoint_case',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def case_seam(tmp_path,monkeypatch,*,fault=None):
    E=load_case()
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(name,raising=False)
    artifact=tmp_path/'artifact';artifact.mkdir();(artifact/'preserved.bin').write_bytes(b'original artifact member')
    pins=tmp_path/'pins.json';baseline=tmp_path/'baseline.json'
    values=dict(schema='playlist24-original-source-pins-v1',
        files=[dict(order=n,bytes=12345,sha256='a'*64) for n in range(1,31)])
    reports={name:{'retained_fixture_role':name} for name in E.REFERENCE_NAMES}
    bundle=dict(schema='playlist24-tail-endpoint-baseline-v1',run_id=38787814013,
        head='73e9122b121ad2419eb5d2483e351d96724edf77',not_audio_or_musical_acceptance=True,
        cases={f'{n:02d}':copy.deepcopy(reports) for n in E.ALLOWED_ORDERS})
    dump(pins,values);dump(baseline,bundle)
    state=dict(restore=0,normalize=0,probe=0,cleanup=0);work=tmp_path/'case'
    def read(path,cap=2*1024**2):
        assert Path(path) in (pins,baseline)
        if Path(path)==pins:return json.loads(pins.read_bytes()),P.identity(pins)
        identity=dict(bytes=E.BASELINE_BYTES,sha256=E.BASELINE_SHA256)
        if fault=='baseline_identity':identity['sha256']='0'*64
        return json.loads(baseline.read_bytes()),identity
    def restore(root,output,**kwargs):
        state['restore']+=1
        assert Path(root)==artifact and kwargs==dict(order=4,expected_source_bytes=12345,expected_source_sha256='a'*64)
        output.mkdir(parents=True);native=output/'native.mp3';native.write_bytes(b'preserve native input')
        manifest=output/'manifest.json';dump(manifest,{'software_fixture':True})
        return manifest,dict(status='seven_saved_stems_recovered_exactly')
    def normalize(manifest,output):
        state['normalize']+=1;output.mkdir();dump(output/'PRIVATE-RENDER-JOB.json',{'software_fixture':True})
        return dict(status='seven_common_rate_files_equal_length',whole_file_decode_no_crop_padding_or_timewarp=True,
            gain_compression_limiting_applied=False)
    def probe(job,grid,tail,donor,output):
        state['probe']+=1
        assert Path(job)==work/'analysis/common/PRIVATE-RENDER-JOB.json'
        assert [Path(x).name for x in (grid,tail,donor)]==list(E.REFERENCE_NAMES)
        for path in (grid,tail,donor):assert json.loads(Path(path).read_bytes())==reports[Path(path).name]
        if fault=='probe':raise RuntimeError('https://private.invalid/?token=SECRET')
        output.mkdir();report=dict(status='endpoint_measurements_complete',software_fixture=True)
        P.save(output/'ENDPOINT-MEASUREMENTS.json',report);return report
    def cleanup(root):
        assert Path(root)==work;state['cleanup']+=1
        if fault=='cleanup':raise RuntimeError('SECRET cleanup URL')
        # Scope/control fake: leave originals and every diagnostic untouched.
        return []
    modules=dict(tail_endpoint_probe=SimpleNamespace(read=read,save=P.save,probe=probe,identity=P.identity),
        launch=SimpleNamespace(restore_saved_stems=restore),normalize=SimpleNamespace(normalize=normalize),
        batch_render=SimpleNamespace(MINIMUM_SCRATCH_FREE_BYTES=3*1024**3,cleanup_owned_intermediates=cleanup))
    monkeypatch.setattr(E,'load_adapter',lambda name:modules[name])
    monkeypatch.setattr(E,'shutil',SimpleNamespace(disk_usage=lambda path:SimpleNamespace(free=8*1024**3)))
    return E,artifact,pins,baseline,work,state


def test_wrapper_restores_exact_case_and_finally_preserves_success_or_failed_diagnostic(tmp_path,monkeypatch):
    for fault in (None,'probe','cleanup'):
        with monkeypatch.context() as patch:
            root=tmp_path/(fault or 'success');root.mkdir()
            E,artifact,pins,baseline,work,state=case_seam(root,patch,fault=fault)
            before=P.identity(artifact/'preserved.bin');result=E.endpoint_case(artifact,pins,baseline,4,work)
            assert state==dict(restore=1,normalize=1,probe=1,cleanup=1)
            assert result['status']==('endpoint_diagnostic_complete' if fault is None else 'endpoint_case_failed')
            assert result['provider_requests']==result['model_calls']==result['audio_exports']==0
            assert result['selection_or_trim_applied'] is result['musical_acceptance'] is result['professional_qualified'] is False
            assert json.loads((work/'CASE-RESULT.json').read_bytes())==result
            assert P.identity(artifact/'preserved.bin')==before and (work/'analysis/native.mp3').exists()
            assert len(list((work/'baseline').glob('*.json')))==3
            payload=json.dumps(result);assert 'SECRET' not in payload and 'private.invalid' not in payload
            if fault=='probe':assert result['failed_phase']=='read_only_endpoint_measurements'
            if fault=='cleanup':assert result['cleanup']['status']=='owned_cleanup_failed'


def test_wrapper_pinned_baseline_credentials_order_and_artifact_ownership_refuse_before_recovery(tmp_path,monkeypatch):
    E,artifact,pins,baseline,work,state=case_seam(tmp_path,monkeypatch,fault='baseline_identity')
    with pytest.raises(ValueError,match='endpoint_original_baseline_identity_mismatch'):
        E.endpoint_case(artifact,pins,baseline,4,work)
    assert not work.exists() and state['restore']==0
    for order in (True,1,31):
        with pytest.raises(ValueError,match='endpoint_case_outside_fixed_nine'):
            E.endpoint_case(artifact,pins,baseline,order,work)
    monkeypatch.setenv('GH_TOKEN','SECRET')
    with pytest.raises(ValueError,match='endpoint_case_credentials_must_not_be_injected'):
        E.endpoint_case(artifact,pins,baseline,4,work)
    monkeypatch.delenv('GH_TOKEN')
    # Use an otherwise admitted baseline, so this negative cannot accidentally
    # pass because the independent baseline digest was already invalid.
    with monkeypatch.context() as patch:
        root=tmp_path/'owned_destination';root.mkdir()
        E,artifact,pins,baseline,work,state=case_seam(root,patch)
        with pytest.raises(ValueError,match='endpoint_case_must_not_write_inside_saved_artifact'):
            E.endpoint_case(artifact,pins,baseline,4,artifact/'forbidden')
        assert not (artifact/'forbidden').exists() and state['restore']==0
