from types import SimpleNamespace
import numpy as np
import pytest
from djai import basic_pitch_model as model
from djai.basic_pitch_worker import infer_windows, note_candidates, WINDOW, HOP
from djai.basic_pitch_notes import model_frames_to_time
from djai import basic_pitch_worker as worker


def zeros(block):
    return {key:np.zeros((1,172,bins),np.float32) for key,bins in [('note',88),('onset',88),('contour',264)]}


@pytest.mark.parametrize('frames',[1,3839,43844,72001,100003])
def test_stream_windows_equal_official_padding_and_crop(frames):
    audio=np.arange(frames,dtype=np.float32)/frames
    padded=np.r_[np.zeros(3840,np.float32),audio]
    calls=[]
    def predict(block):
        position=len(calls)*HOP
        expected=np.pad(padded[position:position+WINDOW],(0,max(0,position+WINDOW-len(padded))))
        np.testing.assert_array_equal(block[0,:,0],expected)
        calls.append(block.shape)
        return {key:np.broadcast_to(np.arange(172,dtype=np.float32)[None,:,None]/172,(1,172,bins)).copy()
                for key,bins in [('note',88),('onset',88),('contour',264)]}
    output,windows=infer_windows(lambda start,count:audio[start:start+count],frames,predict)
    expected=int(frames/HOP*142)
    assert windows==len(range(0,len(padded),HOP))
    for key in output:
        np.testing.assert_array_equal(output[key][:,0],np.tile(np.arange(15,157,dtype=np.float32)/172,windows)[:expected])


def test_bad_input_and_predictions():
    with pytest.raises(ValueError):infer_windows(lambda a,b:np.full(b,np.nan),100,zeros)
    with pytest.raises(ValueError):infer_windows(lambda a,b:np.zeros(b),0,zeros)
    with pytest.raises(ValueError):infer_windows(lambda a,b:np.zeros(b),22050*1201,zeros)
    def bad(block):
        result=zeros(block);result['note'][0,0,0]=1.1;return result
    with pytest.raises(ValueError):infer_windows(lambda a,b:np.zeros(b),100,bad)


def test_silence_finite_and_empty():
    output={key:array[0] for key,array in zeros(None).items()}
    events,adjustments=note_candidates(output,2)
    assert events==[] and adjustments['clipped_intervals']==0
    assert all(np.isfinite(v).all() for v in output.values())


def test_note_and_bend_and_timing_preserved():
    output={key:array[0] for key,array in zeros(None).items()}
    output['note'][20:70,48]=.9
    output['onset'][20,48]=.9
    output['contour'][20:70,48*3+1]=1
    original=output['note'].copy()
    events,_=note_candidates(output,2)
    event=next(v for v in events if v['midi_pitch']==69)
    assert event['frequency_hz']==440
    assert event['start_frame']==20
    assert event['pitch_bend_cents'][0]==pytest.approx(100/3)
    assert event['pitch_bend_time_seconds'][0]==pytest.approx(model_frames_to_time(172)[20])
    np.testing.assert_array_equal(output['note'],original)


def test_integrity_and_session_contract():
    with pytest.raises(ValueError):model.verify_bytes(b'not a model')
    session=SimpleNamespace(get_inputs=lambda:[],get_outputs=lambda:[])
    with pytest.raises(ValueError):model.validate_session(session)


def test_installed_model_real_window():
    if model.installed_basic_pitch() is None:pytest.skip('Explicit model installation required')
    session,_=model.load_basic_pitch()
    result=session.run(model.OUTPUTS,{model.INPUT:np.zeros((1,WINDOW,1),np.float32)})
    assert [v.shape for v in result]==[(1,172,88),(1,172,88),(1,172,264)]
    assert all(np.isfinite(v).all() and (v>=0).all() and (v<=1).all() for v in result)


def test_decode_failure_cleans_temporary_and_publishes_no_result(tmp_path,monkeypatch):
    source=tmp_path/'source.wav';source.write_bytes(b'original')
    destination=tmp_path/'output'
    digest=worker.file_hash(source)
    monkeypatch.setattr(worker,'probe',lambda _: {'duration_seconds':2,'channels':1})
    monkeypatch.setattr(worker,'load_basic_pitch',lambda:(None,{}))
    monkeypatch.setattr(worker.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=1,stderr=b'decode error'))
    with pytest.raises(ValueError,match='decode failed'):
        worker.work({'source':str(source),'destination':str(destination),'source_sha256':digest})
    assert list(destination.iterdir())==[]
    assert worker.file_hash(source)==digest


def test_reject_overwrite_and_changed_source(tmp_path):
    source=tmp_path/'source.wav';source.write_bytes(b'original')
    destination=tmp_path/'output';destination.mkdir()
    result=destination/'polyphonic-notes.json';result.write_text('original')
    job={'source':str(source),'destination':str(destination),'source_sha256':worker.file_hash(source)}
    with pytest.raises(ValueError,match='already exists'):worker.work(job)
    assert result.read_text()=='original'
    job['source_sha256']='changed'
    with pytest.raises(ValueError,match='identity changed'):worker.work(job)


def test_real_worker_decode_resample_and_artifacts(tmp_path):
    if model.installed_basic_pitch() is None:pytest.skip('Explicit model installation required')
    import soundfile as sf
    source=tmp_path/'tone.wav'
    phase=np.arange(44101)/44100
    tone=(.1*np.sin(2*np.pi*440*phase)).astype(np.float32)
    sf.write(source,np.column_stack([tone,tone]),44100,subtype='FLOAT')
    digest=worker.file_hash(source)
    destination=tmp_path/'output'
    result=worker.work({'source':str(source),'destination':str(destination),'source_sha256':digest})
    assert result['status']=='complete'
    assert result['canonical_frames'] in (22050,22051)
    assert result['activation_frames']==int(result['canonical_frames']/HOP*142)
    assert worker.file_hash(source)==digest
    assert sorted(p.name for p in destination.iterdir())==['activations.npz','polyphonic-notes.json']
    with np.load(destination/'activations.npz') as data:
        assert data['note'].shape==(result['activation_frames'],88)
        assert np.isfinite(data['contour']).all()
        np.testing.assert_array_equal(data['time_seconds'],model_frames_to_time(result['activation_frames']))


def test_postprocessing_budgets_fail_without_truncation():
    budget=worker.PostprocessBudget(dict(worker.POSTPROCESS_LIMITS,events=1))
    budget('events')
    with pytest.raises(ValueError,match='events budget'):budget('events')
    budget=worker.PostprocessBudget(dict(worker.POSTPROCESS_LIMITS,seconds=-1))
    with pytest.raises(ValueError,match='deadline'):budget('frame_steps')


def test_block_maximum_matches_c_order_ties_and_updates():
    from djai.activation_max import BlockMaximum
    values=np.zeros((37,5));values[2,4]=values[10,0]=1
    index=BlockMaximum(values,block_rows=4)
    for step in range(80):
        value,flat=index.maximum()
        assert flat==int(np.argmax(values))
        assert value==np.max(values)
        row=flat//5
        values[row,:]=0
        values[(step*7)%37,step%5]=.5
        index.update(row,row+1)
        index.update((step*7)%37,(step*7)%37+1)
    assert len(index.heap)<=4*len(index.current)


@pytest.mark.parametrize('seed',range(5))
def test_indexed_decoder_exact_parity_random(seed):
    from djai.basic_pitch_notes import output_to_notes_polyphonic
    rng=np.random.default_rng(seed)
    frames=rng.choice([0.,.2,.5,.8],size=(530,88)).astype(np.float32)
    onsets=rng.choice([0.,.4,.9],size=(530,88)).astype(np.float32)
    kwargs=dict(onset_thresh=.5,frame_thresh=.3,min_note_len=11,infer_onsets=True,
                min_freq=None,max_freq=None,melodia_trick=True)
    old=output_to_notes_polyphonic(frames.copy(),onsets.copy(),indexed_max=False,**kwargs)
    new=output_to_notes_polyphonic(frames.copy(),onsets.copy(),indexed_max=True,**kwargs)
    assert new==old


def test_indexed_decoder_matches_real_saved_activations():
    from djai.basic_pitch_notes import output_to_notes_polyphonic
    candidates=list((model.ROOT/'outputs').glob('job-*/activations.npz'))
    candidates=[p for p in candidates if p.stat().st_size<10*1024*1024
                and (p.parent/'polyphonic-notes.json').exists()]
    if not candidates:pytest.skip('No prior actual inference activations')
    with np.load(candidates[0]) as saved:
        frames=saved['note'];onsets=saved['onset']
    kwargs=dict(onset_thresh=.5,frame_thresh=.3,min_note_len=11,infer_onsets=True,
                min_freq=None,max_freq=None,melodia_trick=True)
    old=output_to_notes_polyphonic(frames.copy(),onsets.copy(),indexed_max=False,**kwargs)
    new=output_to_notes_polyphonic(frames.copy(),onsets.copy(),indexed_max=True,**kwargs)
    assert new==old
