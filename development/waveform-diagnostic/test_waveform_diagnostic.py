"""Generated tiny PCM fixtures only; these controls do not certify music or UI quality."""
import base64
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


def component():
    spec = importlib.util.spec_from_file_location('waveform_diagnostic', Path(__file__).with_name('waveform_diagnostic.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def fixture(tmp_path):
    c = component(); common = tmp_path/'common'; render = tmp_path/'render'; export = render/'export'
    common.mkdir(parents=True); export.mkdir(parents=True)
    frames = 4615; t = np.arange(frames)/c.RATE
    source = np.c_[.2*np.sin(2*np.pi*1000*t), .15*np.cos(2*np.pi*120*t)].astype('float32')
    for i, role in enumerate(sorted(c.ROLES)):
        sf.write(common/(role+'.wav'), source if role == 'source' else source*(i+1)/10, c.RATE, subtype='FLOAT')
    n = {'files': {role: {'output_identity': c.identity(common/(role+'.wav')),
        'input_identity': {'bytes':123, 'sha256':'a'*64}, 'native_geometry': {'frames':5023,'sample_rate_hz':48000,'channels':2}}
        for role in c.ROLES}, 'common_frames':frames,'sample_rate_hz':c.RATE,'channels':2}
    start, dest, count, gain = 256, 512, frames-256, .358921934645
    final = np.zeros((dest+count,2),dtype='float32')
    final[dest:] = (source[start:].astype('float64')*gain).astype('float32')
    sf.write(export/'full.wav',final,c.RATE,subtype='FLOAT');(export/'full.mp3').write_bytes(b'fake compressed bytes; no codec claim')
    q = {'status':'rendered_engineering_candidate','musical_acceptance':False,'professional_audio_review_passed':False,
        'inputs':{role:n['files'][role]['output_identity'] for role in ('source','drums','bass','other','vocals')},
        'source_frames':frames,'output_frames':len(final),'sample_rate_hz':c.RATE,'original_body_verified_frames':count,
        'single_uniform_gain_no_compression':True,'mastering':{'applied_gain_linear':gain},
        'junction':{'source_cue_frame':start,'cue_output_frame':dest,'post_cue_PCM_identity_before_uniform_gain':True,'inserted_gap_frames':0},
        'construction':{'intro_frames':dest,'final_bar_start_frame':256},
        'cue':{'cue_source_frame':start,'onset_frame':128},'outro_selection':{'previous_bar_frame':4000,'entry_frame':4352},
        'exports':{name:c.identity(export/name) for name in ('full.wav','full.mp3')}}
    grid = {'source_sha256':q['inputs']['source']['sha256'],'beat_frames':[0,1024,2048,3072,4096],'downbeat_frames':[0,4096]}
    (render/'GRID.json').write_text(json.dumps(grid));q['grid_publication_identity']=c.identity(render/'GRID.json')
    (common/'NORMALIZATION-RESULT.json').write_text(json.dumps(n));(export/'RESULT.json').write_text(json.dumps(q))
    return c, common, render, export, n, q


def build(x, **kwargs):
    c, common, render, export, _, _ = x
    return c.build_view(common/'source.wav', common/'NORMALIZATION-RESULT.json', export/'RESULT.json',render,export/'viewer',
        normalization_sha256=c.identity(common/'NORMALIZATION-RESULT.json')['sha256'],
        result_sha256=c.identity(export/'RESULT.json')['sha256'], **kwargs)


def test_multiresolution_preserves_transient_extrema_energy_and_partial_bins(tmp_path):
    c=component();a=np.zeros((c.BASE*5+7,2),dtype='float32');a[255,0]=.9;a[256,1]=-.8;a[-1,0]=.7
    rows=c.stats(a);merged=c.merge(rows)
    assert merged[0,3]==0 and merged[0,2]==a[255,0] and merged[0,1]==a[256,1]
    assert merged[-1,6]==c.BASE+7 and rows[-1,6]==7
    np.testing.assert_allclose(c.merge(merged)[0,4:6],(a.astype('float64')**2).sum(axis=0),rtol=0,atol=1e-12)
    levels=c.pyramid(rows);last=levels[-1];values=np.frombuffer(base64.b64decode(last['values']['base64']),dtype='<f4')
    np.testing.assert_allclose(values[4:6],np.sqrt((a.astype('float64')**2).mean(axis=0)),rtol=1e-6)
    assert last['last_bin_frames']==len(a)
    signal=np.zeros((65536+4113,2),dtype='float32');signal[65535,0]=.8;signal[65536,1]=-.9;signal[-1,0]=.4
    path=tmp_path/'stream.wav';sf.write(path,signal,c.RATE,subtype='FLOAT');measured=c.measure(path,spectrum=True)
    spec=measured['spectrum'];assert spec['first_center_frame']==2048 and spec['hop_frames']==1024
    starts=list(range(0,len(signal)-c.FFT+1,c.HOP));starts.append(starts[-1]+c.HOP)
    actual=np.frombuffer(base64.b64decode(spec['band_mean_square']['base64']),dtype='<f4').reshape(-1,3)
    assert len(actual)==len(starts) and measured['frames']==len(signal)
    for index in [61,62,len(starts)-1]:
        part=signal[starts[index]:starts[index]+c.FFT]
        expected,_=c.spectral(np.pad(part,((0,c.FFT-len(part)),(0,0))))
        np.testing.assert_allclose(actual[index],expected,rtol=1e-6,atol=1e-12)


def test_silence_finite_spectrum_and_known_frequency_bands():
    c=component();band,image=c.spectral(np.zeros((c.FFT,2)))
    assert np.all(np.asarray(band)==0) and np.all(image==0)
    for expected,freq in enumerate((100,1000,6000)):
        wave=.1*np.sin(2*np.pi*freq*np.arange(c.FFT)/c.RATE)
        bands,pixels=c.spectral(np.c_[wave,-wave])
        assert np.argmax(bands)==expected and bands[expected]>.99*sum(bands)
        assert pixels.shape==(128,) and np.isfinite(pixels).all()  # anti-phase stereo must retain power


def test_connected_export_two_clocks_non_dyadic_gain_and_unchanged_audio(tmp_path):
    x=fixture(tmp_path);c,common,render,export,n,q=x
    before={name:c.identity(export/name) for name in ('full.wav','full.mp3')}
    manifest=build(x)
    assert manifest['inputs']['result']==c.identity(export/'RESULT.json') and manifest['exports_unchanged'] is True
    assert manifest['source_geometry']['frames']!=manifest['output_geometry']['frames']
    assert manifest['body_map']['source_start_frame']==256 and manifest['body_map']['output_start_frame']==512
    assert manifest['body_map']['single_gain']==q['mastering']['applied_gain_linear']
    assert manifest['inputs']['export_audio']==before=={name:c.identity(export/name) for name in before}
    d=json.loads((export/'viewer/DATA.json').read_text());assert len(d['source_roles'])==6
    assert d['original_source']==n['files']['source']['input_identity'] and d['musical_acceptance'] is False
    assert all(row['clock'] in ('source','output') for row in d['markers'])
    with pytest.raises(ValueError,match='fresh_owned'):build(x)


def test_wrong_stem_identity_and_unowned_or_existing_output_refuse(tmp_path):
    x=fixture(tmp_path);c,common,render,export,n,q=x
    (common/'guitar.wav').write_bytes(b'changed')
    with pytest.raises(ValueError,match='stem_identity'):build(x)
    sf.write(common/'guitar.wav',np.zeros((n['common_frames'],2)),c.RATE,subtype='FLOAT')
    with pytest.raises(ValueError):c.build_view(common/'source.wav',common/'NORMALIZATION-RESULT.json',export/'RESULT.json',render,tmp_path/'viewer',normalization_sha256='0'*64,result_sha256='0'*64)
    assert not (export/'viewer').exists()


def test_geometry_nonfinite_and_saved_body_tamper_refuse(tmp_path):
    c=component()
    for name,array,rate in [('mono',np.zeros(5000),c.RATE),('rate',np.zeros((5000,2)),48000),('nan',np.full((5000,2),np.nan),c.RATE)]:
        path=tmp_path/(name+'.wav');sf.write(path,array,rate,subtype='FLOAT')
        with pytest.raises(ValueError):c.measure(path,spectrum=True)
    x=fixture(tmp_path/'case');c,common,render,export,n,q=x
    audio,rate=sf.read(export/'full.wav',dtype='float32',always_2d=True);audio[600,0]+=.01
    sf.write(export/'full.wav',audio,rate,subtype='FLOAT');q['exports']['full.wav']=c.identity(export/'full.wav');(export/'RESULT.json').write_text(json.dumps(q))
    with pytest.raises(ValueError,match='body_PCM'):build(x)


def test_late_input_mutation_refuses_publication(tmp_path,monkeypatch):
    x=fixture(tmp_path);c,common,render,export,n,q=x;real=c.measure
    def changed(path,**kwargs):
        result=real(path,**kwargs)
        if Path(path).name=='vocals.wav':
            with (common/'vocals.wav').open('ab') as stream:stream.write(b'changed after read')
        return result
    monkeypatch.setattr(c,'measure',changed)
    with pytest.raises(ValueError,match='input_changed'):build(x)
    assert not (export/'viewer').exists()


def test_offline_html_escaping_asset_and_machine_data(tmp_path):
    x=fixture(tmp_path);c,common,render,export,n,q=x
    title='</script><script>alert(1)</script>\u2028& title'
    build(x,title=title);page=(export/'viewer/index.html').read_text(encoding='utf8')
    assert '<script>alert(1)' not in page and '\\u003c/script>' in page and '\\u2028' in page
    assert 'src="../full.mp3"' in page and 'src="viewer.js"' in page and 'id="waveform-data"' in page
    assert json.loads((export/'viewer/DATA.json').read_text(encoding='utf8'))['title']==title
    js=(export/'viewer/viewer.js').read_text();assert 'fetch(' not in js and 'innerHTML' not in js
    assert "id=role+'-'+kind" in js and 'data-start-frame' not in page  # observed runtime bounds live on Canvas


def test_grid_identity_and_source_clock_cannot_be_relabelled(tmp_path):
    x=fixture(tmp_path);c,common,render,export,n,q=x
    grid=json.loads((render/'GRID.json').read_text());grid['source_sha256']='f'*64
    (render/'GRID.json').write_text(json.dumps(grid));q['grid_publication_identity']=c.identity(render/'GRID.json');(export/'RESULT.json').write_text(json.dumps(q))
    with pytest.raises(ValueError,match='grid_source'):build(x)
    grid['source_sha256']=q['inputs']['source']['sha256'];grid['beat_frames']=[0,True,4096]
    (render/'GRID.json').write_text(json.dumps(grid));q['grid_publication_identity']=c.identity(render/'GRID.json');(export/'RESULT.json').write_text(json.dumps(q))
    with pytest.raises(ValueError,match='grid_frames'):build(x)


def test_genuine_short_opening_retains_independent_body_PCM_and_rejects_spoofed_method(tmp_path):
    x=fixture(tmp_path);c,common,render,export,n,q=x
    source,rate=sf.read(common/'source.wav',dtype='float32',always_2d=True)
    start,destination=128,512;gain=q['mastering']['applied_gain_linear']
    saved=np.zeros((destination+len(source)-start,2),dtype='float32')
    saved[destination:]=(source[start:].astype('float64')*gain).astype('float32')
    sf.write(export/'full.wav',saved,rate,subtype='FLOAT')
    q.update(output_frames=len(saved),original_body_verified_frames=len(source)-start)
    q['cue']['cue_source_frame']=start
    q['junction']={'method':'actual_short_opening_pickup_no_fabricated_source_preroll','source_cue_frame':start,
        'cue_output_frame':destination,'inserted_gap_frames':0,'intro_frames':destination,'final_bar_start_frame':256,
        'source_pickup_available_frames':start,'preroll_frames':start,'trimmed_preroll_frames':0,
        'preroll_start_output_frame':destination-start,'base_before_final_bar_sample_identity':True,
        'original_body_PCM_identity_before_global_gain':True}
    q['exports']['full.wav']=c.identity(export/'full.wav')
    (export/'RESULT.json').write_text(json.dumps(q),encoding='utf8')
    manifest=build(x)  # real build admission; no borrowed long-preroll flag
    assert manifest['body_map']['source_start_frame']==start and manifest['body_map']['saved_PCM_equivalence_rechecked'] is True
    for field,value in [('method','unreviewed_short_alias'),('original_body_PCM_identity_before_global_gain',False),
                        ('preroll_frames',start+1),('source_cue_frame',300),('inserted_gap_frames',1)]:
        prior=q['junction'][field];q['junction'][field]=value
        with pytest.raises(ValueError):c.body_map(common/'source.wav',export/'full.wav',q)
        q['junction'][field]=prior
    saved[destination+10,0]+=.01;sf.write(export/'full.wav',saved,rate,subtype='FLOAT')
    with pytest.raises(ValueError,match='body_PCM'):c.body_map(common/'source.wav',export/'full.wav',q)
