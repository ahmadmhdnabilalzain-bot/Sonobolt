"""Actual stereo reconstruction from one jointly stretched component clock.

This is a new private schema, independent of scalar v1/v2 scheduled plans.
It does not assign existing performance-contract acceptance to variable clocks.
"""
from contextlib import ExitStack
from copy import deepcopy
import math
from pathlib import Path

from ..intro_contract import _buffer, _digest, _proof, _source, _verify
from .clock_plan import build_connected_pair_clock
from .component_deck import _new, _ref, _receipt_proof, RATE, COMPONENT_LAYOUT


def render_pair(clock, assets, destination):
    """Keep incoming bass separate; fade the entire outgoing deck by lock end."""
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter, sosfilt
    from djai.scheduled_render import (_scan_true_peak, TRUE_PEAK_GAIN_TARGET_DBFS,
                                     TRUE_PEAK_POST_CEILING_DBFS, CEILING)
    from djai.render import CROSSOVER_HZ
    original = _buffer([clock, assets])
    expected_clock = build_connected_pair_clock(**deepcopy(clock['prepared_events'][0]['clock_inputs']))
    if _buffer(expected_clock) != _buffer(clock) or clock['status'] != 'planned_test_clock':
        raise ValueError('Render clock differs from the immutable original whole-pair decision.')
    if not isinstance(assets, list) or len(assets) != 3:
        raise ValueError('All three original occurrences must be prepared exactly once.')
    proofs = deepcopy(clock['retained_dependencies'])
    code = Path(__file__).resolve(); proofs.append(_proof(_ref(code)))
    for event, asset in zip(clock['prepared_events'], assets):
        channels = 6 if event['role'] == 'incoming_generated_intro' else 2
        if (asset.get('schema') != 'connected-clock-asset-execution-v2' or asset.get('status') != 'complete'
                or _buffer(asset.get('event')) != _buffer(event)
                or asset.get('frames') != event['output_end_frame']-event['output_start_frame']
                or asset.get('sample_rate_hz') != RATE or asset.get('channels') != channels):
            raise ValueError('Actual prepared occurrence differs from the original selected clock.')
        proofs.append(_source(asset))
        for row in asset['retained_dependencies']:
            now = _proof(row) if row['bytes'] else _receipt_proof(Path(row['path']))
            if 'physical' in row and _buffer(now['physical']) != _buffer(row['physical']):
                raise ValueError('Original prepared occurrence dependency changed before mixing.')
            proofs.append(now)
    start, end, target = clock['transition_start_frame'], clock['transition_end_frame'], clock['target_frames']
    if not 0 <= start < end < target:
        raise ValueError('Whole-pair overlap and continuation do not cover the original exact target.')
    output = Path(destination); owned = _new(output)
    raw = output.with_suffix(output.suffix+'.unscaled.wav'); raw_owned = _new(raw)
    try:
        peak = 0.
        # Outgoing low EQ is a causal estimate, NOT an isolated bass stem.
        # Its state runs continuously from original native prefix to lock end.
        sos = butter(2,CROSSOVER_HZ,fs=RATE,output='sos')
        low_state = np.zeros((len(sos),2,2),dtype=np.float64)
        with ExitStack() as stack:
            readers = [stack.enter_context(sf.SoundFile(asset['path'])) for asset in assets]
            with sf.SoundFile(raw, 'w', samplerate=RATE, channels=2, format='WAV', subtype='FLOAT') as writer:
                for first in range(0, target, 16384):
                    last = min(first+16384, target)
                    mixed = np.zeros((last-first,2), dtype=np.float64)
                    for event, reader in zip(clock['prepared_events'], readers):
                        lo, hi = max(first,event['output_start_frame']), min(last,event['output_end_frame'])
                        if lo >= hi:
                            continue
                        reader.seek(lo-event['output_start_frame'])
                        samples = reader.read(hi-lo,dtype='float64',always_2d=True)
                        expected_channels = 6 if event['role'] == 'incoming_generated_intro' else 2
                        if samples.shape != (hi-lo,expected_channels) or not np.isfinite(samples).all():
                            raise ValueError('Prepared occurrence PCM changed during actual reconstruction.')
                        frames = np.arange(lo,hi,dtype=np.float64)
                        progress = np.clip((frames-start)/(end-start-1),0,1)
                        if event['role'] == 'outgoing_original':
                            low,low_state = sosfilt(sos,samples,axis=0,zi=low_state)
                            low_relative = 1-progress*progress*(3-2*progress)
                            stereo = ((samples-low)+low*low_relative[:,None])*(1-progress)[:,None]
                        elif event['role'] == 'incoming_generated_intro':
                            bass = progress*progress*(3-2*progress)
                            stereo = (samples[:,0:2]+samples[:,4:6])*progress[:,None]+samples[:,2:4]*bass[:,None]
                        else:
                            stereo = samples
                        mixed[lo-first:hi-first] += stereo
                    if not np.isfinite(mixed).all() or np.max(np.abs(mixed),initial=0) > 1e6:
                        raise ValueError('Reconstructed stereo exceeds finite amplitude bounds.')
                    peak = max(peak,float(np.max(np.abs(mixed),initial=0)))
                    writer.write(mixed)
        raw_proof = _proof(_ref(raw)); proofs.append(raw_proof)
        if tuple(raw_proof['physical'][:2]) != raw_owned:
            raise ValueError('Owned raw reconstruction identity changed.')
        raw_measurement, raw_sha = _scan_true_peak(raw,target/RATE,peak)
        if raw_sha != raw_proof['sha256']:
            raise ValueError('Raw reconstruction changed during original true-peak scan.')
        gain = min(1.,CEILING/peak) if peak else 1.
        if peak and raw_measurement['true_peak_dbfs'] > TRUE_PEAK_GAIN_TARGET_DBFS:
            gain = min(gain,10**((TRUE_PEAK_GAIN_TARGET_DBFS-raw_measurement['true_peak_dbfs'])/20))
        if not math.isfinite(gain) or not 0 < gain <= 1:
            raise ValueError('Shared final attenuation is not finite positive headroom.')
        with sf.SoundFile(raw) as reader, sf.SoundFile(output,'w',samplerate=RATE,
                channels=2,format='WAV',subtype='FLOAT') as writer:
            for block in reader.blocks(blocksize=16384,dtype='float64',always_2d=True):
                writer.write(block*gain)
        output_proof = _proof(_ref(output)); proofs.append(output_proof)
        if tuple(output_proof['physical'][:2]) != owned:
            raise ValueError('Owned final stereo identity changed.')
        header = sf.info(output)
        if (header.frames,header.samplerate,header.channels,header.subtype) != (target,RATE,2,'FLOAT'):
            raise ValueError('Stereo reconstruction lost the exact original target clock.')
        final_measurement, final_sha = _scan_true_peak(output,target/RATE,peak*gain)
        if (final_sha != output_proof['sha256']
                or (peak and final_measurement['true_peak_dbfs'] > TRUE_PEAK_POST_CEILING_DBFS)):
            raise ValueError('Final true-peak publication or original output bytes changed.')
        controls = {'policy':'joint-components-bass-exchange-v1','channel_layout':COMPONENT_LAYOUT,
            'start_frame':start,'end_frame':end,'outgoing_full_deck_gain':'1-progress',
            'outgoing_low_relative_gain':'1-smoothstep(progress)',
            'outgoing_low_absolute_gain':'(1-progress)*(1-smoothstep(progress))',
            'outgoing_low_eq':{'method':'continuous causal Butterworth lowpass plus additive residual',
                              'order':2,'crossover_hz':CROSSOVER_HZ,'isolated_bass_stem':False},
            'incoming_drums_other_gain':'progress','incoming_bass_gain':'smoothstep(progress)',
            'progress':'clip((absolute_frame-start)/(end-start-1),0,1)',
            'outgoing_last_locked_frame_gain':0,'incoming_last_locked_frame_bass_gain':1,
            'outgoing_after_lock':'absent','incoming_original_after_lock':{
                'source_start_frame': clock['original_entry_window']['source_start_frame'],
                'entry_window_sha256': clock['original_entry_window']['entry_window_sha256']}}
        result = {'schema':'generated-intro-pair-render-v3','status':'complete_test_control',
            **_ref(output),'frames':target,'sample_rate_hz':RATE,'channels':2,
            'clock_sha256':_digest(clock),'assets':deepcopy(assets),'controls':controls,
            'global_constant_attenuation':gain,'true_peak_raw':raw_measurement,'true_peak_published':final_measurement,
            'retained_dependencies':deepcopy(proofs),
            'limitations':['Actual six-channel backend pitch/phase/linearity admission is pending.',
                'Variable source-to-output phoneme placements remain unknown; no word or chorus compliance claim.',
                'Known composition exclusion is not learned vocal leakage qualification.',
                'No claim of click-free musical splice, expert quality or public activation.']}
        if _buffer([clock,assets]) != original:
            raise ValueError('Original render clock or prepared occurrences changed.')
        _buffer(result); _verify(proofs)
        return result
    except BaseException:
        for path,identity in ((output,owned),(raw,raw_owned)):
            try:
                current=path.lstat()
                if (current.st_dev,current.st_ino)==identity and not path.is_symlink():
                    path.unlink()
            except OSError:
                pass
        raise
