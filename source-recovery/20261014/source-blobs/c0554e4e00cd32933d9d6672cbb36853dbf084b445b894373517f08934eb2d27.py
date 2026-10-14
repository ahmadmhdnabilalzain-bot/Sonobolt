"""Single all-set PCM reconstruction and final gain; no pair-render concatenation."""
from contextlib import ExitStack
from copy import deepcopy
import math
import os
from pathlib import Path
import stat
from .set_clock import build_set_clock,C
from .decision_authority import require_decision,unique_original_proofs
from .component_deck import _ref,_receipt_proof,RATE,COMPONENT_LAYOUT


def _reserve(path,owners):
    """Register the original descriptor before any later reservation can fail."""
    if not path.is_absolute() or path.resolve()!=path:
        raise ValueError('Set output must have a direct absolute owned path.')
    path.parent.mkdir(parents=True,exist_ok=True)
    parents=[]
    for parent in path.parents:
        item=parent.lstat()
        if not stat.S_ISDIR(item.st_mode) or parent.resolve()!=parent or parent.is_symlink():
            raise ValueError('Set output ancestor is indirect.')
        parents.append((str(parent),item.st_dev,item.st_ino,item.st_mode))
    descriptor=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        item=os.fstat(descriptor)
        identity=(item.st_dev,item.st_ino,item.st_mode,item.st_nlink)
        owners[str(path)]=(identity,tuple(parents))
    finally:
        os.close(descriptor)
    current=path.lstat()
    now=tuple((str(q),q.lstat().st_dev,q.lstat().st_ino,q.lstat().st_mode) for q in path.parents)
    if ((current.st_dev,current.st_ino,current.st_mode,current.st_nlink)!=identity
            or identity[3]!=1 or not stat.S_ISREG(identity[2]) or now!=tuple(parents)
            or path.resolve()!=path or path.is_symlink()):
        raise ValueError('Original set reservation identity changed.')
    return identity[:2]


def render_set(clock,assets,destination,*,decision_authority=None):
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter,sosfilt
    from djai.scheduled_render import (_scan_true_peak,TRUE_PEAK_GAIN_TARGET_DBFS,TRUE_PEAK_POST_CEILING_DBFS,CEILING)
    from djai.render import CROSSOVER_HZ
    original=C._buffer([clock,assets])
    if decision_authority is None:
        expected=build_set_clock(deepcopy(clock['clock_input_reference']))
        if C._buffer(clock)!=C._buffer(expected):
            raise ValueError('All-set render differs from the original decision.')
    else:require_decision(decision_authority).require_clock(clock)
    if clock['status']!='planned_TEST_set':raise ValueError('All-set render differs from the original decision.')
    proofs=_verify_assets(clock,assets)
    return _render_verified(clock,assets,destination,proofs=proofs,completion_status="complete_TEST_set",
        limitations=["TEST composition, not real automatic meter/phrase/stem qualification.",
                    "All-set executed beat/pitch/word alignment needs its own numerical gate.",
                    "No claim of expert selection, splice quality or full-song coverage."])


def _verify_assets(clock,assets):
    """Source/header/original-owner checks shared after distinct decision admission."""
    events=clock['prepared_events'];target=clock['target_frames']
    if not isinstance(assets,list) or len(assets)!=len(events):raise ValueError('Every original and copied occurrence must be prepared once.')
    proofs=deepcopy(clock['retained_dependencies']);code=Path(__file__).resolve();proofs.append(C._proof(_ref(code)))
    for event,asset in zip(events,assets):
        channels=6 if event['asset_kind']=='generated_intro' else 2
        if (asset.get('schema')!='connected-clock-asset-execution-v2' or asset.get('status')!='complete'
                or C._buffer(asset.get('event'))!=C._buffer(event) or asset.get('channels')!=channels
                or asset.get('frames')!=event['output_end_frame']-event['output_start_frame']
                or asset.get('sample_rate_hz')!=RATE):
            raise ValueError('One prepared occurrence differs from the source-bound all-set clock.')
        # Compare all original declarations before hashing any repeated leaf.
        proofs.extend(deepcopy(asset['retained_dependencies']))
    proofs=unique_original_proofs(proofs)
    for row in proofs:
        current=C._proof(row) if row['bytes'] else _receipt_proof(Path(row['path']))
        if C._buffer(current['physical'])!=C._buffer(row['physical']):
            raise ValueError('Original prepared dependency changed.')
    for asset in assets:
        asset_original_proofs=[r for r in proofs if r['path']==asset['path']]
        if len(asset_original_proofs)!=1 or any(asset_original_proofs[0][k]!=asset[k] for k in ('path','bytes','sha256')):
            raise ValueError('Prepared asset lacks its original output proof.')
        checked=C._source(asset)
        if C._buffer(checked['physical'])!=C._buffer(asset_original_proofs[0]['physical']):
            raise ValueError('Original prepared asset identity changed at header.')
    # Header observations finish before the full original union pass. This does
    # not replace any original dependency with a newly captured expectation.
    C._verify(proofs)
    return proofs


def _render_verified(clock,assets,destination,*,proofs,completion_status,limitations):
    """The original all-set PCM kernel, entered only by validated wrapper decisions."""
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter,sosfilt
    from djai.scheduled_render import (_scan_true_peak,TRUE_PEAK_GAIN_TARGET_DBFS,TRUE_PEAK_POST_CEILING_DBFS,CEILING)
    from djai.render import CROSSOVER_HZ
    original=C._buffer([clock,assets]); events=clock["prepared_events"]; target=clock["target_frames"]
    edges={e['outgoing_track_id']:e for e in clock['transitions']}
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
                            p=np.clip((frames-start)/(end-start-1),0,1);bass=p*p*(3-2*p)
                            stereo=(samples[:,0:2]+samples[:,4:6])*p[:,None]+samples[:,2:4]*bass[:,None]
                        elif track in edges:
                            edge=edges[track];start,end=edge['output_start_frame'],edge['output_end_frame']
                            p=np.clip((frames-start)/(end-start-1),0,1)
                            low,state=sosfilt(sos,samples,axis=0,zi=low_states[event['event_id']]);low_states[event['event_id']]=state
                            stereo=((samples-low)+low*(1-p*p*(3-2*p))[:,None])*(1-p)[:,None]
                        else:stereo=samples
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
            for block in reader.blocks(blocksize=16384,dtype='float64',always_2d=True):writer.write(block*gain)
        proof=C._proof(_ref(output));proofs.append(proof)
        if tuple(proof['physical'][:2])!=owned:raise ValueError('Original final set output was replaced.')
        header=sf.info(output)
        if (header.frames,header.samplerate,header.channels,header.subtype)!=(target,RATE,2,'FLOAT'):raise ValueError('All-set output lost exact target frames.')
        final_peak,sha=_scan_true_peak(output,target/RATE,peak*gain)
        if sha!=proof['sha256'] or (peak and final_peak['true_peak_dbfs']>TRUE_PEAK_POST_CEILING_DBFS):raise ValueError('Final set true-peak or bytes differ.')
        if C._buffer([clock,assets])!=original:raise ValueError('Original all-set clock/assets changed.')
        C._verify(proofs)
        result = {'schema':'adjacent-all-track-render-v1','status':completion_status,**_ref(output),
            'frames':target,'sample_rate_hz':RATE,'channels':2,'clock_sha256':C._digest(clock),'assets':deepcopy(assets),
            'global_constant_attenuation':gain,'true_peak_raw':raw_peak,'true_peak_published':final_peak,
            'controls':{'one_original_occurrence_per_track':True,'one_final_gain':True,'transitions':deepcopy(clock['transitions']),
                'outgoing_full_gain':'1-progress','outgoing_low_relative_gain':'1-smoothstep(progress)',
                'incoming_drums_other_gain':'progress','incoming_bass_gain':'smoothstep(progress)',
                'outgoing_low_eq':'continuous per-original-event Butterworth lowpass and residual; not a bass stem',
                'progress':'clip((absolute_frame-start)/(end-start-1),0,1)','component_layout':COMPONENT_LAYOUT},
            'retained_dependencies':deepcopy(proofs),'production_activation':False,
            'limitations':deepcopy(limitations)}
        if completion_status=='complete_natural_set':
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
