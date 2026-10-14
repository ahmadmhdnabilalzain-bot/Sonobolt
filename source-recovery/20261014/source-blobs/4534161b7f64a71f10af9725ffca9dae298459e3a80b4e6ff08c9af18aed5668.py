"""Experimental derivative of142 all-set kernel; explicit own-track pickup handoff.

Production wrappers remain unchanged. The only audio algorithm addition is the
own-track intro/body complementary gain after the outgoing vocal deck is gone.
Original source0 pickup is retained; actual beat/pitch/splice quality is unknown.
"""
from contextlib import ExitStack
from copy import deepcopy
import math
from pathlib import Path
import stat
from djai.prepared_set.render_set import _reserve, C
from djai.prepared_set.component_deck import _ref, RATE, COMPONENT_LAYOUT
from demo_assets import check_deadline

def render_experimental(clock,assets,destination,*,proofs,completion_status,limitations,deadline):
    """Experimental derivative; original all-set physics plus own-track handoff."""
    if completion_status not in ('complete_experimental_estimated_demo','complete_experimental_native_intro_edit'):
        raise ValueError('Experimental kernel cannot publish production or TEST status.')
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter,sosfilt
    from djai.scheduled_render import (_scan_true_peak,TRUE_PEAK_GAIN_TARGET_DBFS,TRUE_PEAK_POST_CEILING_DBFS,CEILING)
    from djai.render import CROSSOVER_HZ
    original=C._buffer([clock,assets]); events=clock["prepared_events"]; target=clock["target_frames"]
    edges={e['outgoing_track_id']:e for e in clock['transitions']}
    handoffs={h['logical_track_id']:h for h in clock['intro_body_handoffs']}
    entering={e['incoming_track_id']:e for e in clock['transitions']}
    output=Path(destination);raw=output.with_suffix('.unscaled.wav');owners={}
    try:
        owned=_reserve(output,owners);raw_owned=_reserve(raw,owners)
        sos=butter(2,CROSSOVER_HZ,fs=RATE,output='sos')
        low_states={e['event_id']:np.zeros((len(sos),2,2),dtype=np.float64) for e in events if e['asset_kind']=='original' and e['logical_track_id'] in edges}
        peak=0.
        with ExitStack() as stack:
            readers=[stack.enter_context(sf.SoundFile(a['path'])) for a in assets]
            with sf.SoundFile(raw,'w',samplerate=RATE,channels=2,format='WAV',subtype='FLOAT') as writer:
                for first in range(0,target,16384):
                    check_deadline(deadline)
                    last=min(first+16384,target);mix=np.zeros((last-first,2),dtype=np.float64)
                    for event,reader in zip(events,readers):
                        lo=max(first,event['output_start_frame']);hi=min(last,event['output_end_frame'])
                        if lo>=hi:continue
                        reader.seek(lo-event['output_start_frame']);samples=reader.read(hi-lo,dtype='float64',always_2d=True)
                        channels=6 if event['asset_kind']=='generated_intro' else 2
                        if samples.shape!=(hi-lo,channels) or not np.isfinite(samples).all():raise ValueError('Actual continuous prepared PCM changed.')
                        frames=np.arange(lo,hi,dtype=np.float64);track=event['logical_track_id']
                        if event['asset_kind']=='generated_intro':
                            edge=entering[track];start,end=edge['output_start_frame'],edge['output_end_frame']
                            p=np.clip((frames-start)/(end-start-1),0,1)
                            if edge.get('edge_kind')=='initial_instrumental_entry_from_silence':p=np.ones_like(p)
                            bass=p*p*(3-2*p)
                            stereo=(samples[:,0:2]+samples[:,4:6])*p[:,None]+samples[:,2:4]*bass[:,None]
                        elif track in edges:
                            edge=edges[track];start,end=edge['output_start_frame'],edge['output_end_frame']
                            p=np.clip((frames-start)/(end-start-1),0,1)
                            low,state=sosfilt(sos,samples,axis=0,zi=low_states[event['event_id']]);low_states[event['event_id']]=state
                            stereo=((samples-low)+low*(1-p*p*(3-2*p))[:,None])*(1-p)[:,None]
                        else:stereo=samples
                        handoff=handoffs[track]
                        hs,he=handoff['own_track_crossfade_start_frame'],handoff['own_track_crossfade_end_frame']
                        if he>hs:
                            hp=np.clip((frames-hs)/(he-hs),0,1)
                            own_gain=hp if event['asset_kind']=='original' else 1-hp
                        else:
                            # Zero pickup uses tiny separate edge fades; no invented overlap.
                            fade_frames=128
                            own_gain=np.clip((frames-he)/fade_frames,0,1) if event['asset_kind']=='original' else np.clip((he-frames)/fade_frames,0,1)
                        stereo*=own_gain[:,None]
                        mix[lo-first:hi-first]+=stereo
                    if not np.isfinite(mix).all() or np.max(np.abs(mix),initial=0)>1e6:raise ValueError('All-set mix exceeds finite amplitude admission.')
                    peak=max(peak,float(np.max(np.abs(mix),initial=0)));writer.write(mix)
        raw_proof=C._proof(_ref(raw));proofs.append(raw_proof)
        if tuple(raw_proof['physical'][:2])!=raw_owned:raise ValueError('Original raw set output was replaced.')
        raw_peak,sha=_scan_true_peak(raw,target/RATE,peak)
        if sha!=raw_proof['sha256']:raise ValueError('Raw set bytes changed during true-peak scan.')
        gain=min(1.,CEILING/peak) if peak else 1.
        if peak and raw_peak['true_peak_dbfs']>TRUE_PEAK_GAIN_TARGET_DBFS:
            gain=min(gain,10**((TRUE_PEAK_GAIN_TARGET_DBFS-raw_peak['true_peak_dbfs'])/20))
        if not math.isfinite(gain) or not 0<gain<=1:raise ValueError('One final set attenuation must be finite positive.')
        with sf.SoundFile(raw) as reader,sf.SoundFile(output,'w',samplerate=RATE,channels=2,format='WAV',subtype='FLOAT') as writer:
            for block in reader.blocks(blocksize=16384,dtype='float64',always_2d=True):
                check_deadline(deadline);writer.write(block*gain)
        proof=C._proof(_ref(output));proofs.append(proof)
        if tuple(proof['physical'][:2])!=owned:raise ValueError('Original final set output was replaced.')
        header=sf.info(output)
        if (header.frames,header.samplerate,header.channels,header.subtype)!=(target,RATE,2,'FLOAT'):raise ValueError('All-set output lost exact target frames.')
        final_peak,sha=_scan_true_peak(output,target/RATE,peak*gain)
        if sha!=proof['sha256'] or (peak and final_peak['true_peak_dbfs']>TRUE_PEAK_POST_CEILING_DBFS):raise ValueError('Final set true-peak or bytes differ.')
        if C._buffer([clock,assets])!=original:raise ValueError('Original all-set clock/assets changed.')
        check_deadline(deadline)
        C._verify(proofs)
        check_deadline(deadline)
        result = {'schema':'adjacent-all-track-render-v1','status':completion_status,**_ref(output),
            'frames':target,'sample_rate_hz':RATE,'channels':2,'clock_sha256':C._digest(clock),'assets':deepcopy(assets),
            'global_constant_attenuation':gain,'true_peak_raw':raw_peak,'true_peak_published':final_peak,
            'controls':{'one_original_occurrence_per_track':True,'one_final_gain':True,'transitions':deepcopy(clock['transitions']),
                'outgoing_full_gain':'1-progress','outgoing_low_relative_gain':'1-smoothstep(progress)',
                'incoming_drums_other_gain':'progress','incoming_bass_gain':'smoothstep(progress)',
                'outgoing_low_eq':'continuous per-original-event Butterworth lowpass and residual; not a bass stem',
                'progress':'clip((absolute_frame-start)/(end-start-1),0,1)','component_layout':COMPONENT_LAYOUT},
            'retained_dependencies':deepcopy(proofs),'production_activation':False,
            'experimental_intro_body_handoffs':deepcopy(clock['intro_body_handoffs']),
            'own_track_handoff_gain':'linear original pickup crossfade; zero pickup uses128frame edge fades',
            'limitations':deepcopy(limitations)}
        result['original_output_owner']={'path':str(output),'identity':owners[str(output)][0],'parents':owners[str(output)][1]}
        return result
    except BaseException:
        for spelling,(identity,parents) in owners.items():
            try:
                path=Path(spelling);s=path.lstat()
                now=tuple((str(q),q.lstat().st_dev,q.lstat().st_ino,q.lstat().st_mode) for q in path.parents)
                if ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink)==identity and now==parents
                        and stat.S_ISREG(s.st_mode) and path.resolve()==path and not path.is_symlink()
                        and all(q.resolve()==q and not q.is_symlink() for q in path.parents)):
                    path.unlink()
            except OSError:pass
        raise
