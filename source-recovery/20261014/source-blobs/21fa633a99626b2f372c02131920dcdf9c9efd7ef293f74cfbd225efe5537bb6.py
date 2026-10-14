"""One genuine waveform gate with predeclared20ms phase bounds.

Exact prior fixtures/implementation are reused; only both waveform phase bounds
change2205->882frames. No numerical result has been inspected for this threshold.
"""
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
ORIGINAL=ROOT/'development/generated-intro-nonzero-entry-candidate/test_nonzero_entry.py'
ORIGINAL_PIN=(21071,'42c85658b6e06a6dfcf0077e636623e7f18a0d575c8ba6a613621836d7e62814')
_original_bytes=ORIGINAL.read_bytes()
assert (len(_original_bytes),hashlib.sha256(_original_bytes).hexdigest())==ORIGINAL_PIN
_name='_nonzero_entry_original20ms_fixture'
assert _name not in sys.modules
_spec=importlib.util.spec_from_file_location(_name,ORIGINAL)
_original=importlib.util.module_from_spec(_spec)
sys.modules[_name]=_original
exec(compile(_original_bytes,str(ORIGINAL),'exec'),_original.__dict__)
source_epoch=_original.source_epoch
modules=_original.modules
sources=_original.sources
setup=_original.setup
ref=_original.ref
save=_original.save
RATE=_original.RATE


@pytest.fixture(scope='module',autouse=True)
def strict_fixture_epoch(source_epoch):
    before={p:p.read_bytes() for p in HERE.rglob('*') if p.is_file() and p.suffix in ('.py','.json','.txt','.md')}
    try:
        yield
    finally:
        assert ORIGINAL.read_bytes()==_original_bytes
        assert sys.modules[_name] is _original
        assert all(p.read_bytes()==data for p,data in before.items())
        del sys.modules[_name]


def test_actual_pcm_consumes_nonzero_entry_and_shared_lock(modules,sources,tmp_path):
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter,sosfilt
    selected=modules['candidate']; profiles,args=setup(modules,sources['offset'],tmp_path)
    clock=selected['clock_plan'].build_connected_pair_clock(*profiles,**args)
    observation=ROOT/'.runtime/cloud-reports/rubberband-cli-observation.json'
    assert ref(observation)['sha256']=='2e85bfc7522c47131bfd3a9eb98b1aac1f2fc8138770ff6b01ffd3d202a85751'
    observed=json.loads(observation.read_bytes())
    assert observed['path']=='/usr/bin/rubberband'
    backend={**ref(observed['path']),'version':'3.1.2',
        'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
        'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c',
        'capability':'rubberband_offline_timemap','execution_budget_seconds':60.}
    assert backend['sha256']=='b3e2bc683416a46bee11133816ee656c1e8aa18397bfc3611bc64776c4f973bf'
    generated=selected['generated_intro'].prepare_generated_intro(args['intro_bar_window'],
        separation_reference=sources['offset'][1]['separation_reference'],destination=(tmp_path/'copied.wav').resolve())
    manifest=save(tmp_path/'copied.json',generated)
    generated_ref={**{k:generated[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels')},
        'generated_intro_manifest_reference':manifest,'window_sha256':args['intro_bar_window']['window_sha256']}
    components=selected['component_deck'].pack_intro_components(generated_ref,(tmp_path/'six.wav').resolve())
    component_pcm,_=sf.read(components['path'],dtype='float32',always_2d=True)
    separation=json.loads(Path(sources['offset'][1]['separation_reference']['path']).read_bytes())
    lo,hi=args['intro_bar_window']['source_start_frame'],args['intro_bar_window']['source_end_frame']
    for index,stem in enumerate(('drums','bass','other')):
        row=next(r for r in separation['stems'] if r['name']==stem)
        original,_=sf.read(row['path'],dtype='float32',always_2d=True,start=lo,stop=hi)
        assert np.array_equal(component_pcm[:,2*index:2*index+2],original)
    refs=[profiles[0]['source_reference'],components,profiles[1]['source_reference']]
    assets=[selected['component_deck'].prepare_clock_asset(reference,(tmp_path/f'prepared-{i}.wav').resolve(),
        event=event,backend_reference=backend) for i,(event,reference) in enumerate(zip(clock['prepared_events'],refs))]
    assert all(asset['frames']==event['output_end_frame']-event['output_start_frame'] and asset['tail_correction_frames']==0
               for asset,event in zip(assets,clock['prepared_events']))
    incoming=clock['prepared_events'][2]; first=incoming['original_source_start_frame']
    prepared_input,_=sf.read(assets[2]['backend_input_reference']['path'],dtype='float64',always_2d=True)
    source_pcm,_=sf.read(refs[2]['path'],dtype='float64',always_2d=True,start=first,stop=incoming['original_source_end_frame'])
    assert np.allclose(prepared_input*assets[2]['common_reversible_scale']['input_divisor'],source_pcm,rtol=0,atol=2e-8)
    assert first==profiles[1]['source_beat_frames'][8] and first!=0
    literal=Path(assets[2]['timemap_reference']['path']).read_text().splitlines()
    relative=[(k['source_frame']-first,k['output_frame']-incoming['output_start_frame']) for k in incoming['source_to_output_keyframes']]
    assert literal==[f'{s} {o}' for s,o in relative[1:]]
    rendered=selected['render_pair'].render_pair(clock,assets,(tmp_path/'final.wav').resolve())
    assert rendered['schema']=='generated-intro-pair-render-v3' and rendered['frames']==40*RATE
    assert rendered['controls']['incoming_original_after_lock']=={
        'source_start_frame':first,'entry_window_sha256':args['original_entry_window']['entry_window_sha256']}
    final,rate=sf.read(rendered['path'],dtype='float64',always_2d=True)
    pcm=[sf.read(a['path'],dtype='float64',always_2d=True)[0] for a in assets]
    assert rate==RATE and len(final)==40*RATE and np.isfinite(final).all()
    end=clock['transition_end_frame']; gain=rendered['global_constant_attenuation']
    assert np.allclose(final[end:],pcm[2]*gain,rtol=0,atol=2e-8)
    # Independent composed transient centres: same91BPM phase on BOTH real decks.
    outgoing_energy=np.mean(sosfilt(butter(4,2000,fs=RATE,btype='highpass',output='sos'),pcm[0],axis=0)**2,axis=1)
    intro_energy=np.mean(pcm[1][:,:2]**2,axis=1)
    start=clock['transition_start_frame']
    for beat in range(1,32):
        expected=round(Fraction(beat*60*RATE,91))
        centres=[]
        for energy,origin in ((outgoing_energy,start),(intro_energy,0)):
            low=max(0,origin+expected-RATE//6);high=min(len(energy),origin+expected+RATE//6+1)
            measured=low+int(np.argmax(energy[low:high]))-origin
            assert abs(measured-expected)<=882  # predeclared strict20ms phase gate
            centres.append(measured)
        assert abs(centres[0]-centres[1])<=882
    for samples,channel,frequency in ((pcm[0][start:end],0,330),(pcm[1],4,440),(pcm[2],0,440)):
        count=min(2*RATE,len(samples)-RATE//2); first_sample=(len(samples)-count)//2
        wave=samples[first_sample:first_sample+count,channel]
        axis=np.fft.rfftfreq(count,1/RATE);power=np.abs(np.fft.rfft(wave*np.hanning(count)))**2
        candidates=np.flatnonzero((axis>frequency-20)&(axis<frequency+20))
        measured=axis[candidates[int(np.argmax(power[candidates]))]]
        assert abs(measured-frequency)<2  # original strict pitch observation

