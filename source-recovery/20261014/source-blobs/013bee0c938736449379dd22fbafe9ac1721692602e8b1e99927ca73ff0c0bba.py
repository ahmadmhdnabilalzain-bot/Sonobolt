"""One genuine rendered shuffled-order software regression.

Reuses the held fake catalogue/producer and exact original composed sources.
No learned model or independently calibrated musical role is claimed. Genuine
baseline analysis, create_mix, packing, rational clocks and shared PCM run.
"""
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import pytest

_spec=importlib.util.spec_from_file_location('_held_natural_order_support',Path(__file__).with_name('test_natural_execution.py'))
_held=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(_held)
connected=_held.connected


@pytest.fixture(scope='module')
def sources(tmp_path_factory):
    spec=importlib.util.spec_from_file_location('_shuffled_original_carriers',Path(__file__).with_name('controlled_sources.py'))
    f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
    rows=f.make_sources(tmp_path_factory.mktemp('shuffled-natural-originals'))
    # Preserve original full sources/stems/carrier tags; permute rows only.
    return f,[rows[2],rows[0],rows[1]]


def _bass_handoff(f,pcm,asset,edge,index):
    """Inherited quarter-second final-PCM smoothstep bands; no fitted limit."""
    import soundfile as sf
    first,last=edge['output_start_frame'],edge['output_end_frame'];length=44100//4;rows=[]
    with sf.SoundFile(asset['path']) as reader:
        assert reader.channels==6
        for fraction in (Fraction(3,20),Fraction(1,4),Fraction(3,4),Fraction(17,20)):
            center=first+round(fraction*(last-first-1));lo=center-length//2;hi=lo+length
            assert first<=lo<hi<=last
            reader.seek(lo-first);prepared=reader.read(length,dtype='float64',always_2d=True)
            reference=f.carrier(prepared[:,2],f.BASSES[index]);measured=f.carrier(pcm[lo:hi,0],f.BASSES[index])
            low=Fraction(lo-first,last-first-1);high=Fraction(hi-1-first,last-first-1)
            smooth=lambda p:p*p*(3-2*p)
            required=(float(smooth(low))-.015,float(smooth(high))+.015)
            linear=(float(low)-.015,float(high)+.015)
            rows.append({'prepared_bass_amplitude':reference,'observed_ratio':measured/reference if reference>.001 else None,
                'required_smoothstep_bounds':required,'linear_counterfactual_bounds':linear,
                'bands_disjoint':required[1]<linear[0] or linear[1]<required[0]})
    return rows


def test_shuffled_upload_renders_automatic_order_with_original_source_owned_carriers(connected):
    import numpy as np
    import soundfile as sf
    from djai.prepared_set import intro_contract as C
    f,rows,execute,context=connected;result=execute(5)
    f.save(Path(result['output_directory'])/'ORDER-CONNECTED-RESULT.json',
           {'status':result['status'],'error':result.get('error'),'request_path':result.get('request_path'),
            'map_paths':result.get('map_paths'),'render':result.get('render',{}).get('path'),
            'scope':'software fake calibration/producer; not actual natural qualification'})
    assert result['status']=='complete',result.get('error')
    assert result['qualification']=='application_calibrated_natural_estimate' and result['production_activation'] is False
    request=json.loads(Path(result['request_path']).read_bytes())
    reports=[json.loads(Path(path).read_bytes()) for path in result['map_paths']]
    core=result['prepared_entry_policy'];entries=core['planning']['source_entries'];clock=core['planning']['program']
    uploaded_ids=[track['track_id'] for track in request['tracks']]
    assert [row['bpm'] for row in rows]==[94,90,92]
    assert [track['source_sha256'] for track in request['tracks']]==[row['source']['sha256'] for row in rows]
    assert [report['source']['sha256'] for report in reports]==[row['source']['sha256'] for row in rows]
    assert [item['track_id'] for item in result['automatic_analysis']]==uploaded_ids
    assert [item['closure']['source_sha256'] for item in result['automatic_analysis']]==[row['source']['sha256'] for row in rows]
    assert [entry['track_id'] for entry in entries]==uploaded_ids
    for entry,report,row in zip(entries,reports,rows):
        assert entry['report_semantic_sha256']==C._digest(report)
        assert entry['source_reference']=={key:row['source'][key] for key in ('path','bytes','sha256')}
        assert entry['canonical_source_reference']==row['source']
    expected_ids=[uploaded_ids[1],uploaded_ids[2],uploaded_ids[0]]
    assert clock['ordered_track_ids']==expected_ids and clock['ordering_policy']=='ascending_exact_native_tempo_then_track_identity_v1'
    by_id={entry['track_id']:(entry,row,f.TEMPOS.index(row['bpm'])) for entry,row in zip(entries,rows)}
    pcm,rate=sf.read(result['render']['path'],dtype='float64',always_2d=True)
    assert pcm.shape==(75*44100,2) and rate==44100 and np.isfinite(pcm).all()
    assert core['prepared_entry_count']==core['completed_analyses']==3
    gain=core['rendered']['global_constant_attenuation'];assert 0<gain<=1;pcm=pcm/gain
    originals=[event for event in clock['prepared_events'] if event['asset_kind']=='original']
    copies=[event for event in clock['prepared_events'] if event['asset_kind']=='generated_intro']
    assert [event['logical_track_id'] for event in originals]==expected_ids
    assert [event['logical_track_id'] for event in copies]==expected_ids[1:]
    for entry,row,index in by_id.values():
        audio,rate=sf.read(entry['prepared_asset_reference']['path'],always_2d=True)
        assert rate==44100 and audio.shape==(row['beats'][40]-row['beats'][8],6)
        assert f.carrier(audio[:,2],f.BASSES[index])>.01 and f.carrier(audio[:,4],f.OTHERS[index])>.02
        assert f.carrier(audio[:,0]+audio[:,2]+audio[:,4],f.VOICES[index])<1e-6
    for event in clock['prepared_events']:
        entry,_,_=by_id[event['logical_track_id']]
        expected=entry['canonical_source_reference'] if event['asset_kind']=='original' else entry['prepared_asset_reference']
        assert event['source_reference']==expected
    observed_edges=[]
    for edge_index,edge in enumerate(clock['transitions']):
        assert (edge['outgoing_track_id'],edge['incoming_track_id'])==tuple(expected_ids[edge_index:edge_index+2])
        outgoing,outrow,old_index=by_id[edge['outgoing_track_id']]
        incoming,inrow,new_index=by_id[edge['incoming_track_id']]
        common=Fraction(outrow['bpm']+inrow['bpm'],2)
        expected=[edge['output_start_frame']+round(Fraction(k*60*44100)/common) for k in range(21)]
        assert edge['shared_beat_frames']==expected and edge['shared_bar_frames']==expected[::4]
        assert edge['incoming_intro_bars']==5
        copy=next(event for event in copies if event['event_id']==edge['incoming_intro_event_id'])
        original=next(event for event in originals if event['logical_track_id']==edge['incoming_track_id'])
        assert copy['source_reference']['sha256']==incoming['prepared_asset_reference']['sha256']
        assert original['source_reference']['sha256']==inrow['source']['sha256']
        assert original['output_start_frame']==edge['output_end_frame'] and original['phase_regions'][0]['phase']=='return'
        for beat in (5,10,15):
            center=expected[beat];sample=pcm[center-22050:center+22050,0]
            assert f.carrier(sample,f.BASSES[new_index])>.001 and f.carrier(sample,f.OTHERS[new_index])>.002
        center=expected[5];sample=pcm[center-22050:center+22050,0]
        assert f.carrier(sample,f.VOICES[old_index])>.002 and f.carrier(sample,f.VOICES[new_index])<.0005
        asset=next(asset for asset in core['rendered']['assets'] if asset['event']['event_id']==copy['event_id'])
        checks=_bass_handoff(f,pcm,asset,edge,new_index)
        observed_edges.append({'outgoing_track_id':edge['outgoing_track_id'],'incoming_track_id':edge['incoming_track_id'],
                               'incoming_original_sha256':inrow['source']['sha256'],'bass_handoff_records':checks})
    f.save(Path(result['output_directory'])/'ORDER-CONNECTED-PCM-OBSERVATION.json',
           {'status':'observed_before_bass_assertions','upload_tempos':[94,90,92], 'render_tempos':[90,92,94],
            'ordered_track_ids':expected_ids,'frame_count':len(pcm),'sample_rate_hz':rate,'edges':observed_edges,
            'natural_calibration_or_product_acceptance':False})
    for edge in observed_edges:
        for check in edge['bass_handoff_records']:
            assert check['prepared_bass_amplitude']>.001 and check['bands_disjoint']
            low,high=check['required_smoothstep_bounds'];assert low<=check['observed_ratio']<=high
    boundaries=sorted({event[key] for event in originals for key in ('output_start_frame','output_end_frame')})
    for first,last in zip(boundaries,boundaries[1:]):
        active=[event for event in originals if event['output_start_frame']<=first and event['output_end_frame']>=last]
        assert len(active)==1
        expected_voice=f.VOICES[by_id[active[0]['logical_track_id']][2]]
        center=(first+last)//2
        if center-22050>=first and center+22050<=last:
            sample=pcm[center-22050:center+22050,0]
            assert f.carrier(sample,expected_voice)>.002
            assert sum(f.carrier(sample,voice)>.002 for voice in f.VOICES)==1
    assert context.deadline==context.started+600
    context.guard();context.verify_dependencies()
