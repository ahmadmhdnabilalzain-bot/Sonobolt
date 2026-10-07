"""Known pulse timing after actual deck preparation and simultaneous EQ render."""
from pathlib import Path
import json,time,uuid
import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from djai.audio import ROOT
from djai.cache import atomic_json,file_hash
from djai.transition import transition
from djai.render import CEILING

DEST=ROOT/'benchmarks/rendered-pulse-pilot'
RATE=44100
POLICY={'cases':[{'id':'equal-tempo','second_tempo':1.},{'id':'incoming-tempo-1p2','second_tempo':1.2}],
    'rate_hz':RATE,'first_cue_seconds':.5,'second_cue_seconds':.75,
    'prepared_duration_seconds':8.,'overlap_seconds':4.,'pulse_period_seconds':.5,
    'prepared_pulse_times_seconds':np.arange(.5,8,.5).tolist(),
    'source_signal':'Gaussian amplitude carrier bursts, sigma 3ms, truncate +/-18ms, amplitude .2; A left 1000Hz, B right 1500Hz.',
    'measurement':'Local maximum of centered 221-sample mean-square envelope within +/-80ms of expected peak.',
    'search_radius_seconds':.08,'timing_tolerance_seconds':.02,
    'detection_peak_rms_minimum':.0001,'frozen_before_rendering':True,
    'limits':['20ms is a declared operational timing gate, not a perceptual quality threshold.',
        'Known Gaussian pulses test this renderer/tempo configuration, not musical or phrase alignment accuracy.',
        'Separate stereo channels identify concurrent decks; fixtures do not use mono cancellation.',
        'Peak time of a smoothed energy envelope is not a general musical onset detector.']}


def fixture(path,centers,channel,frequency,duration):
    if path.exists():raise FileExistsError(path)
    signal=np.zeros((round(duration*RATE),2),np.float32)
    half=round(.018*RATE)
    offsets=np.arange(-half,half+1)/RATE
    burst=.2*np.exp(-.5*(offsets/.003)**2)*np.cos(2*np.pi*frequency*offsets)
    for center in centers:
        index=round(center*RATE)
        signal[index-half:index+half+1,channel]+=burst.astype(np.float32)
    sf.write(path,signal,RATE,subtype='FLOAT')


def peaks(audio,channel,expected):
    energy=uniform_filter1d(audio[:,channel]**2,size=221,mode='constant')
    rows=[]
    for time_expected in expected:
        lo=max(0,round((time_expected-.08)*RATE));hi=min(len(audio),round((time_expected+.08)*RATE)+1)
        index=lo+int(np.argmax(energy[lo:hi]))
        amplitude=float(np.sqrt(energy[index]))
        detected=amplitude>=POLICY['detection_peak_rms_minimum']
        rows.append({'expected_seconds':float(time_expected),'measured_seconds':index/RATE if detected else None,
            'detected':detected,'error_seconds':index/RATE-float(time_expected) if detected else None,
            'peak_rms':amplitude})
    return rows


def stats(audio):
    return {'frames':len(audio),'finite':bool(np.isfinite(audio).all()),
        'sample_peak':float(np.max(abs(audio))),
        'samples_at_or_above_full_scale':int(np.count_nonzero(abs(audio)>=1))}


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    policy_path=DEST/'selection.json'
    if policy_path.exists():
        if json.loads(policy_path.read_text(encoding='utf-8'))!=POLICY:raise ValueError('Frozen pulse policy changed')
    else:atomic_json(policy_path,POLICY)
    folder=DEST/('evaluation-'+uuid.uuid4().hex);folder.mkdir()
    result={'status':'running','policy_sha256':file_hash(policy_path),'script_sha256':file_hash(Path(__file__)),
            'cases':[],'limits':POLICY['limits']}
    atomic_json(folder/'results.json',result)
    base=np.asarray(POLICY['prepared_pulse_times_seconds'])
    for case in POLICY['cases']:
        started=time.monotonic();row=dict(case)
        try:
            tempo=case['second_tempo'];a=folder/(case['id']+'-a.wav');b=folder/(case['id']+'-b.wav')
            fixture(a,.5+base,0,1000,9)
            fixture(b,.75+base*tempo,1,1500,1.25+8*tempo)
            hashes=[file_hash(a),file_hash(b)]
            performance=transition(a,b,folder,first_start=.5,second_start=.75,first_duration=8,
                second_duration=8*tempo,second_tempo=tempo,overlap=4,expected_source_sha256=hashes)
            rendered_folder=Path(performance['folder'])
            prepared_a,rate=sf.read(rendered_folder/'deck-a.wav');prepared_b,rate_b=sf.read(rendered_folder/'deck-b.wav')
            mixed,rate_mix=sf.read(rendered_folder/'transition.wav')
            if (rate,rate_b,rate_mix)!=(RATE,RATE,RATE):raise ValueError('Unexpected rendered sample rate')
            a_peaks=peaks(prepared_a,0,base);b_peaks=peaks(prepared_b,1,base)
            expected_overlap=base[(base>4)&(base<8)]
            outgoing=peaks(mixed,0,expected_overlap);incoming=peaks(mixed,1,expected_overlap)
            aligned=[]
            for left,right in zip(outgoing,incoming):
                aligned.append({'expected_seconds':left['expected_seconds'],
                    'outgoing_peak':left,'incoming_peak':right,
                    'incoming_minus_outgoing_seconds':right['measured_seconds']-left['measured_seconds']
                        if left['detected'] and right['detected'] else None})
            measurements=a_peaks+b_peaks+outgoing+incoming
            detected=all(p['detected'] for p in measurements)
            worst=max(abs(p['error_seconds']) for p in measurements if p['detected'])
            alignment_worst=max(abs(v['incoming_minus_outgoing_seconds']) for v in aligned
                                if v['incoming_minus_outgoing_seconds'] is not None)
            actual_stats=stats(mixed)
            duration_valid=len(prepared_a)==len(prepared_b)==8*RATE and len(mixed)==12*RATE
            source_unchanged=hashes==[file_hash(a),file_hash(b)]
            passed=(detected and worst<=.02 and alignment_worst<=.02 and duration_valid and source_unchanged
                    and actual_stats['finite'] and actual_stats['sample_peak']<=CEILING+1e-7)
            row.update(status='complete',operational_gate_passed=passed,
                sources=[{'path':str(p),'sha256':h} for p,h in zip([a,b],hashes)],source_unchanged=source_unchanged,
                performance_path=str(rendered_folder/'performance.json'),performance_sha256=file_hash(rendered_folder/'performance.json'),
                prepared_decks=[{'path':str(rendered_folder/name),'sha256':file_hash(rendered_folder/name),
                    'stats':stats(audio)} for name,audio in [('deck-a.wav',prepared_a),('deck-b.wav',prepared_b)]],
                output_sha256=file_hash(rendered_folder/'transition.wav'),output_stats=actual_stats,
                deck_a_measurements=a_peaks,deck_b_measurements=b_peaks,overlap_alignment=aligned,
                max_absolute_timing_error_seconds=worst,max_absolute_alignment_error_seconds=alignment_worst,
                all_expected_pulses_detected=detected,exact_duration_passed=duration_valid,
                expected_output_frames=12*RATE,expected_deck_frames=8*RATE,
                rubberband_tail_correction=performance['decks'][1],loudness=performance['loudness'],
                elapsed_seconds=time.monotonic()-started)
        except (ValueError,RuntimeError,OSError,KeyError) as error:
            row.update(status='failed',error=f'{type(error).__name__}: {error}',elapsed_seconds=time.monotonic()-started)
        result['cases'].append(row);atomic_json(folder/'results.json',result)
        print(case['id'],row['status'],row.get('operational_gate_passed'),row.get('max_absolute_timing_error_seconds'),flush=True)
    result['status']='complete' if all(r['status']=='complete' for r in result['cases']) else 'partial'
    result['all_operational_gates_passed']=all(r.get('operational_gate_passed',False) for r in result['cases'])
    atomic_json(folder/'results.json',result);print(folder/'results.json',flush=True)


if __name__=='__main__':main()
