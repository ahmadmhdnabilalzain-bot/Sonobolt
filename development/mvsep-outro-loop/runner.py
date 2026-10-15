"""Saved-stem intro plus vocal-preserving outro; no learned inference."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import urllib.error
import urllib.parse

import numpy as np
import soundfile as sf
from djai.intro_audio import apply_uniform_output_gain
from djai.quality import master_peak_copy, loudness
from djai.intro_preparation import audit_intro_handoff

SPEC = Path(__file__).with_name('SOURCE.json')
RATE = 44100


def identity(path):
    with Path(path).open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'bytes': Path(path).stat().st_size, 'sha256': digest}


def pcm_hash(value):
    return hashlib.sha256(np.asarray(value, dtype='<f4').tobytes(order='C')).hexdigest()


def pcm(value):
    if (not isinstance(value, np.ndarray) or value.dtype != np.float32 or value.ndim != 2
            or value.shape[1] != 2 or not len(value) or not np.isfinite(value).all()
            or np.max(np.abs(value)) > 1e6):
        raise ValueError('invalid_native_PCM')
    return value


def observed_anchors(values, frames):
    if (not isinstance(values, (list, tuple)) or len(values) < 2
            or any(type(x) is not int or not 0 <= x <= frames for x in values)
            or any(b <= a for a, b in zip(values, values[1:]))):
        raise ValueError('invalid_observed_downbeats')
    return list(values)


def analyze_tail(source, drums, other, vocals, rate, *, observed_downbeats_frames):
    arrays = dict(source=source, drums=drums, other=other, vocals=vocals)
    for value in arrays.values():
        pcm(value)
    if (any(value.shape != source.shape for value in arrays.values())
            or type(rate) is not int or not 8000 <= rate <= 192000):
        raise ValueError('tail_native_geometry_mismatch')
    anchors = observed_anchors(observed_downbeats_frames, len(source))
    intervals = []
    for start, end in list(zip(anchors, anchors[1:]))+[(anchors[-1],len(source))]:
        row = {'start_frame': start, 'end_frame': end, 'roles': {}}
        for role, value in arrays.items():
            part = value[start:end].astype(np.float64)
            rms = float(np.sqrt(np.mean(part*part))) if len(part) else None
            window = max(1, round(rate*.05))
            levels = [float(np.sqrt(np.mean(part[i:i+window]**2))) for i in range(0,len(part),window)]
            rise = np.diff(levels)
            row['roles'][role] = {'rms': rms, 'sample_peak': float(np.max(np.abs(part))) if len(part) else None,
                'strongest_50ms_RMS_rise_frame': start+(int(np.argmax(rise))+1)*window
                    if len(rise) and float(np.max(rise)) > 0 else None,
                'rise_is_not_phonation_or_phrase_truth': True}
        row['source_rms'] = row['roles']['source']['rms']
        intervals.append(row)
    remaining = len(source)-anchors[-1]
    terminal_partial = {**intervals[-1], 'frames':remaining,'duration_seconds':remaining/rate,
        'is_complete_observed_bar':False,
        'status':'measured' if remaining else 'empty_at_observed_EOF'}
    bars = intervals[:-1]
    return {'schema': 'observed-tail-bar-energy-v1', 'status':'tail_analysis_complete',
        'rate': rate, 'source_frames':len(source),
        'observed_downbeats_frames':anchors, 'bars':bars, 'terminal_partial':terminal_partial,
        'original_vocal_stem_PCM_sha256':pcm_hash(vocals),
        'selection_is_not_phrase_classification':True,
        'limitations':['RMS changes and strongest energy rises do not identify lyrics or exact vocal activity.',
            'Low vocal-stem energy does not establish voice absence; separated vocals can contain leakage.']}


def select_tail_entry(tail_report, bed_frames, *, entry_source_frame=None):
    if type(bed_frames) is not int or bed_frames < 2:
        raise ValueError('invalid_outro_bed_frames')
    frames = tail_report['source_frames']
    if type(frames) is not int or frames < 2:
        raise ValueError('invalid_source_frame_count')
    anchors = observed_anchors(tail_report['observed_downbeats_frames'], frames)
    bars = tail_report['bars']
    if len(bars) != len(anchors)-1:
        raise ValueError('tail_bar_evidence_missing')
    for index, row in enumerate(bars):
        if ((row['start_frame'],row['end_frame']) != (anchors[index],anchors[index+1])
                or type(row['source_rms']) not in (int,float) or not math.isfinite(row['source_rms'])
                or row['source_rms'] < 0):
            raise ValueError('tail_bar_evidence_invalid')
    partial = tail_report.get('terminal_partial')
    rate = tail_report.get('rate')
    partial_frames = frames-anchors[-1]
    if (not isinstance(partial,dict) or type(rate) is not int or not 8000 <= rate <= 192000
            or type(partial.get('start_frame')) is not int or type(partial.get('end_frame')) is not int
            or partial.get('start_frame') != anchors[-1] or partial.get('end_frame') != frames
            or type(partial.get('frames')) is not int or partial['frames'] != partial_frames
            or type(partial.get('duration_seconds')) not in (int,float)
            or not math.isfinite(partial['duration_seconds'])
            or partial['duration_seconds'] != partial_frames/rate
            or partial.get('is_complete_observed_bar') is not False
            or partial.get('status') != ('measured' if partial_frames else 'empty_at_observed_EOF')
            or (partial_frames and (type(partial.get('source_rms')) not in (int,float)
                or not math.isfinite(partial['source_rms']) or partial['source_rms'] < 0))
            or (not partial_frames and partial.get('source_rms') is not None)):
        raise ValueError('terminal_partial_evidence_missing_or_invalid')
    terminal_levels = [partial['source_rms']] if partial_frames else []
    eligible = [i for i in range(1,len(anchors)) if anchors[i] < frames
        and frames-anchors[i] <= bed_frames and 2 <= anchors[i]-anchors[i-1] <= bed_frames]
    override = entry_source_frame is not None
    fade_onset_frame = None
    fade_confirmation = None
    if override:
        if type(entry_source_frame) is not int or entry_source_frame not in [anchors[i] for i in eligible]:
            raise ValueError('diagnostic_entry_not_supported_or_tail_does_not_fit')
        chosen = anchors.index(entry_source_frame)
        reason = 'explicit_diagnostic_observed_anchor_estimate'
    else:
        if len(bars) < 3:
            raise ValueError('two_before_and_complete_forward_terminal_evidence_required')
        levels = [row['source_rms'] for row in bars]
        threshold = 10.**(-3./20.)
        fade = []
        for i in range(2,len(levels)):
            complete = len(levels)-i
            confirmation = ('two_complete_intervals' if complete >= 2 else
                'one_complete_interval_plus_EOF_partial_at_least_400ms'
                if complete == 1 and partial_frames/rate >= .4 else None)
            reference = math.sqrt((levels[i-2]**2+levels[i-1]**2)/2.)
            # A temporary break is not terminal: every remaining measured
            # complete interval AND the separately measured EOF partial must stay low.
            if confirmation and reference > 0 and max(levels[i:]+terminal_levels) <= reference*threshold:
                fade.append((i,confirmation))
        if fade:
            onset,fade_confirmation = fade[0]
            fade_onset_frame = anchors[onset]
            chosen = onset
            if chosen not in eligible:
                raise ValueError('observed_fade_transition_does_not_fit_complete_original_tail')
            reason = 'earliest_terminal_fade_entry_after_preceding_observed_transition'
        else:
            reference = max(math.sqrt((levels[i]**2+levels[i+1]**2)/2.) for i in range(len(levels)-1))
            if reference <= 0 or min(levels+terminal_levels) <= reference*threshold:
                raise ValueError('no_supported_terminal_fade_or_energetic_tail')
            if not eligible:
                raise ValueError('no_observed_tail_entry_fits_complete_original_tail')
            chosen, reason = eligible[-1], 'latest_supported_observed_anchor_energetic_ending_fallback'
    return {'entry_frame':anchors[chosen], 'previous_bar_frame':anchors[chosen-1],
        'fade_onset_frame':fade_onset_frame, 'fade_confirmation':fade_confirmation,
        'selection_reason':reason, 'explicit_diagnostic_override':override,
        'selection_is_not_phrase_classification':True, 'global_constant_BPM_used':False,
        'complete_original_tail_fits_bed':True}


def assemble_outro(source, vocals, bed, effect, rate, *, entry_frame, previous_bar_frame,
                   observed_downbeats_frames, bed_bar_offsets_frames, end_fade_frames=0):
    for value in (source,vocals,bed,effect):
        pcm(value)
    if (source.shape != vocals.shape or type(rate) is not int or not 8000 <= rate <= 192000
            or type(entry_frame) is not int or type(previous_bar_frame) is not int
            or not 0 <= previous_bar_frame < entry_frame < len(source)):
        raise ValueError('outro_native_clock_or_geometry_mismatch')
    anchors = observed_anchors(observed_downbeats_frames,len(source))
    if entry_frame not in anchors or anchors.index(entry_frame) == 0 or anchors[anchors.index(entry_frame)-1] != previous_bar_frame:
        raise ValueError('outro_entry_must_follow_consecutive_observed_bar')
    offsets = bed_bar_offsets_frames
    if (not isinstance(offsets,(list,tuple)) or len(offsets) != 9
            or any(type(x) is not int for x in offsets) or offsets[0] != 0
            or offsets[-1] != len(bed) or any(b <= a for a,b in zip(offsets,offsets[1:]))):
        raise ValueError('exact_eight_bar_bed_offsets_required')
    width = entry_frame-previous_bar_frame
    end = entry_frame+len(bed)
    if len(source) > end or width > len(bed) or effect.shape != (width,2):
        raise ValueError('original_tail_or_effect_does_not_fit_outro_clock')
    if type(end_fade_frames) is not int or not 0 <= end_fade_frames <= end-len(source):
        raise ValueError('ending_fade_must_not_touch_original_vocal_tail')
    outgoing = source[previous_bar_frame:entry_frame].astype(np.float64)-vocals[previous_bar_frame:entry_frame].astype(np.float64)
    incoming = bed[np.arange(-width,0)%len(bed)].astype(np.float64)
    phase = np.linspace(0.,np.pi/2,width)
    outgoing_gain = np.cos(phase)**2
    incoming_gain = np.sin(phase)**2
    outgoing_gain[0],outgoing_gain[-1] = 1.,0.
    incoming_gain[0],incoming_gain[-1] = 0.,1.
    joined = (outgoing*outgoing_gain[:,None]+incoming*incoming_gain[:,None]
        +vocals[previous_bar_frame:entry_frame].astype(np.float64)+effect.astype(np.float64)).astype(np.float32)
    output = np.empty((end,2),dtype=np.float32)
    output[:previous_bar_frame] = source[:previous_bar_frame]
    output[previous_bar_frame:entry_frame] = joined
    output[entry_frame:] = bed
    overlap = len(source)-entry_frame
    output[entry_frame:len(source)] = (bed[:overlap].astype(np.float64)+vocals[entry_frame:].astype(np.float64)).astype(np.float32)
    if end_fade_frames:
        gains = np.cos(np.linspace(0.,np.pi/2,end_fade_frames))**2
        gains[-1] = 0.
        output[-end_fade_frames:] = (output[-end_fade_frames:].astype(np.float64)*gains[:,None]).astype(np.float32)
    pcm(output)
    if not np.array_equal(output[:previous_bar_frame],source[:previous_bar_frame]):
        raise ValueError('outro_changed_original_prefix')
    return output, {'status':'assembled_outro_candidate', 'edit_start_source_frame':previous_bar_frame,
        'outro_entry_source_frame':entry_frame, 'outro_end_source_frame':end,
        'original_prefix_PCM_identity':True, 'vocal_component_gain_before_global':1.0,
        'vocal_component_frames_preserved':len(source)-previous_bar_frame,
        'vocal_overlap_outro_frames':overlap, 'vocal_tail_in_outro':bool(overlap),
        'inserted_gap_frames':0, 'effect_source_span_frames':[previous_bar_frame,entry_frame],
        'outro_contains_intro_pickup':False, 'end_fade_frames':end_fade_frames,
        'source_vocal_contribution_PCM_sha256':pcm_hash(vocals[previous_bar_frame:]),
        'bed_PCM_sha256':pcm_hash(bed), 'observed_preceding_bar_frames':width,
        'bed_bar_widths_frames':np.diff(offsets).tolist(),
        'bed_preroll':'end_aligned_periodic_bed_cycle_no_rhythmic_resampling',
        'vocal_is_separated_estimate_not_ground_truth':True}



def rising_whoosh_fill(whoosh, source_rate, rate, frames, *, peak):
    """Input-only CC0 texture riser; no randomness, foreign hit or music gain."""
    pcm(whoosh)
    if (any(type(x) is not int or not 8000 <= x <= 192000 for x in (source_rate,rate))
            or type(frames) is not int or not 4 <= frames <= rate*30
            or type(peak) not in (int,float) or not math.isfinite(peak) or not 0 < peak <= .4):
        raise ValueError('invalid_rising_fill_geometry_or_peak')
    from scipy.signal import resample_poly
    divisor = math.gcd(source_rate,rate)
    converted = (resample_poly(whoosh.astype(np.float64),rate//divisor,source_rate//divisor,axis=0)
                 if rate != source_rate else whoosh.astype(np.float64)).astype(np.float32)
    if len(converted) < 4 or not np.isfinite(converted).all():
        raise ValueError('rising_fill_source_too_short_or_nonfinite')
    size = min(len(converted),max(4,round(rate*.4)))
    step = max(1,round(rate*.02))
    starts = list(range(0,len(converted)-size+1,step))
    if starts[-1] != len(converted)-size:
        starts.append(len(converted)-size)
    energies = [float(np.sum(converted[i:i+size].astype(np.float64)**2)) for i in starts]
    start = starts[int(np.argmax(energies))]
    grain = converted[start:start+size].astype(np.float64)
    if max(energies) <= 1e-16:
        raise ValueError('rising_fill_source_has_no_active_texture')
    window = np.hanning(size)
    hop = max(1,size//2)
    accumulated = np.zeros((frames,2),np.float64)
    weights = np.zeros(frames,np.float64)
    for offset in range(-hop,frames,hop):
        first,last = max(0,offset),min(frames,offset+size)
        a,b = first-offset,last-offset
        accumulated[first:last] += grain[a:b]*window[a:b,None]
        weights[first:last] += window[a:b]
    if np.any(weights <= 1e-12):
        raise ValueError('rising_fill_overlap_not_supported')
    texture = accumulated/weights[:,None]
    envelope = np.linspace(0.,1.,frames)**2
    taper = min(frames,max(2,round(rate*.005)))
    envelope[-taper:] *= np.cos(np.linspace(0.,np.pi/2,taper))**2
    envelope[0],envelope[-1] = 0.,0.
    shaped = texture*envelope[:,None]
    measured_peak = float(np.max(np.abs(shaped)))
    if not math.isfinite(measured_peak) or measured_peak <= 1e-12:
        raise ValueError('rising_fill_shaped_texture_unavailable')
    # One effect-only constant scale; conservatively account for FLOAT32 rounding.
    target = float(np.nextafter(np.float32(peak),np.float32(0.)))
    gain = target/measured_peak
    effect = (shaped*gain).astype(np.float32)
    effect[0],effect[-1] = 0.,0.
    pcm(effect)
    return effect, {'method':'CC0_active_texture_Hann_overlap_rising_envelope_5ms_release',
        'source_PCM_sha256':pcm_hash(whoosh),'source_rate_hz':source_rate,'source_frames':len(whoosh),
        'converted_rate_hz':rate,'converted_PCM_sha256':pcm_hash(converted),
        'grain_converted_frames':[start,start+size],'grain_PCM_sha256':pcm_hash(grain),
        'grain_duration_seconds':size/rate,'grain_search_step_seconds':.02,
        'grain_selection':'earliest_maximum_400ms_energy_or_complete_shorter_source',
        'overlap_hop_frames':hop,'envelope':'quadratic_rise_then_final_5ms_cosine_squared_release',
        'release_frames':taper,'requested_peak':peak,'applied_texture_gain':gain,
        'actual_sample_peak':float(np.max(np.abs(effect))),
        'output_frames':frames,'output_rate_hz':rate,'endpoints_zero':True,
        'source_BPM':None,'beatlocked_roll_activated':False,'random_or_synthetic_noise':False,
        'limitations':['Repeated rope-whoosh texture is an arrangement effect, not an isolated drum or declared-tempo roll.',
            'Passing loudness does not establish musical taste or an audible sweep without listening.']}


def transition_component_levels(source,vocals,bed,effect,rate,*,entry_frame,previous_bar_frame,end_fade_frames=0):
    """20ms energy observations of the unchanged assembly algebra, not a new meter."""
    for value in (source,vocals,bed,effect):
        pcm(value)
    if (source.shape != vocals.shape or type(rate) is not int or not 8000 <= rate <= 192000
            or type(entry_frame) is not int or type(previous_bar_frame) is not int
            or not 0 <= previous_bar_frame < entry_frame < len(source)):
        raise ValueError('invalid_component_observation_clock')
    width = entry_frame-previous_bar_frame
    if (effect.shape != (width,2) or width > len(bed) or type(end_fade_frames) is not int
            or not 0 <= end_fade_frames < len(bed)):
        raise ValueError('invalid_component_observation_geometry')
    # Observe the transition, without attributing the separate ending fade to it.
    after = min(len(bed)-end_fade_frames,math.ceil(3.12*rate))
    count = width+after
    parts = {name:np.zeros((count,2),np.float64) for name in
        ('outgoing_residual','incoming_bed','preserved_vocal','effect')}
    phase = np.linspace(0.,np.pi/2,width)
    out_gain,in_gain = np.cos(phase)**2,np.sin(phase)**2
    out_gain[0],out_gain[-1],in_gain[0],in_gain[-1] = 1.,0.,0.,1.
    parts['outgoing_residual'][:width] = (source[previous_bar_frame:entry_frame].astype(np.float64)
        -vocals[previous_bar_frame:entry_frame].astype(np.float64))*out_gain[:,None]
    parts['incoming_bed'][:width] = bed[np.arange(-width,0)%len(bed)].astype(np.float64)*in_gain[:,None]
    parts['incoming_bed'][width:] = bed[:after]
    vocal_count = min(count,len(source)-previous_bar_frame)
    parts['preserved_vocal'][:vocal_count] = vocals[previous_bar_frame:previous_bar_frame+vocal_count]
    parts['effect'][:width] = effect
    mixed = sum(parts.values()).astype(np.float32)
    without_effect = (parts['outgoing_residual']+parts['incoming_bed']+parts['preserved_vocal']).astype(np.float32)
    def levels(first,last):
        return {name:{'rms':float(np.sqrt(np.mean(value[first:last]**2))),
                       'sample_peak':float(np.max(np.abs(value[first:last])))}
            for name,value in {**parts,'without_effect_mix':without_effect.astype(np.float64),
                               'mix':mixed.astype(np.float64)}.items()}
    block = max(1,round(rate*.02))
    rows = [{'start_offset_frames':i,'end_offset_frames':min(i+block,count),
        'levels':levels(i,min(i+block,count))} for i in range(0,count,block)]
    previous = max(0,width-round(rate*.4))
    following = min(count,width+round(rate*.4))
    return {'schema':'transition-component-energy-20ms-v1','sample_rate_hz':rate,
        'origin_previous_source_frame':previous_bar_frame,'frames':count,'entry_offset_frames':width,
        'block_frames':block,'blocks':rows,'ending_fade_excluded':True,
        'observed_after_entry_frames':after,'last_400ms_before_entry':levels(previous,width),
        'first_400ms_after_entry':levels(width,following),'mixed_PCM_sha256':pcm_hash(mixed),
        'RMS_is_not_LUFS':True,'vocal_component_gain':1.,
        'after_original_EOF_is_new_bed_not_original_source':True}


def dependencies():
    spec = json.loads(SPEC.read_text(encoding='utf-8'))
    repo = Path(__file__).resolve().parents[2]
    for name,row in spec['reused_files'].items():
        if identity(repo/name) != row:
            raise ValueError('outro_reused_source_identity_changed')
    path = repo/'development/mvsep-intro-loop/runner.py'
    loader = importlib.util.spec_from_file_location('saved_intro_reuse_for_outro',path)
    old = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(old)
    old.source_check()
    return spec,old


def acquire(root,old,spec):
    urls = json.loads(os.environ['DJAI_MVSEP_OUTRO_INPUTS'])
    if not isinstance(urls,dict) or set(urls) != {'source','drums','other','vocals'}:
        raise ValueError('four_private_input_roles_required')
    old.validate_urls({key:urls[key] for key in ('source','drums','other')})
    vocal = urllib.parse.urlsplit(urls['vocals'])
    drum = urllib.parse.urlsplit(urls['drums'])
    if (vocal.scheme,vocal.netloc,vocal.path,vocal.fragment) != (drum.scheme,drum.netloc,
            drum.path.removesuffix('_drums.mp3')+'_vocals.mp3',''):
        raise ValueError('vocal_input_origin_or_job_mismatch')
    query = urllib.parse.parse_qs(vocal.query,strict_parsing=True)
    if set(query)-{'dl'} or any(len(v)!=1 for v in query.values()):
        raise ValueError('vocal_input_query_not_allowed')
    folder = root/'inputs';folder.mkdir()
    arrays,records = {},{}
    for role in ('source','drums','other','vocals'):
        path = folder/(role+'.mp3')
        records[role] = old.download(urls[role],path,cap=20*1024**2,
            expected_sha=spec['source_mp3_sha256'] if role=='source' else None)
        arrays[role] = old.decode_native(path,root/(role+'-decoded.wav'))
    return arrays,records


def run(root,mode,entry_source_frame=None):
    spec,old = dependencies()
    arrays,records = acquire(root,old,spec)
    source,drums,other,vocals = (arrays[key] for key in ('source','drums','other','vocals'))
    tail = analyze_tail(source,drums,other,vocals,RATE,observed_downbeats_frames=spec['tail_downbeat_frames'])
    tail.update(inputs=dict(records), source_sha256=spec['source_mp3_sha256'])
    analysis = root/'analysis';analysis.mkdir()
    old.write_json(analysis/'TAIL-MEASUREMENTS.json',tail)
    selection = select_tail_entry(tail,862596,entry_source_frame=entry_source_frame)
    tail.update(selection=selection)
    old.write_json(analysis/'TAIL-ANALYSIS.json',tail)
    if mode == 'analyze':
        return {'status':'tail_analysis_complete_no_render'}
    sweep_path = root/'inputs/sweep.wav'
    records['sweep'] = old.download(spec['sweep']['url'],sweep_path,cap=1024**2,expected_bytes=299762)
    whoosh,sweep_rate = sf.read(sweep_path,dtype='float32',always_2d=True)
    if sweep_rate!=48000 or sf.info(sweep_path).subtype!='PCM_24':
        raise ValueError('sweep_native_geometry_mismatch')
    start,end = spec['donor_source_frames']
    base,construction = old.pair_intro(drums[start:end],other[start:end],RATE,spec['donor_bar_offsets_frames'])
    intro_effect,intro_effect_info = old.fit_whoosh(whoosh,sweep_rate,len(base),construction['final_bar_start_frame'])
    cue = spec['cue_source_frame']
    base,intro_effect,levels = old.match_intro_levels(base,intro_effect,source[cue:cue+end-start],RATE,
                                                   defer_output_headroom=True)
    raw_intro,intro_junction = old.join_pair(base,intro_effect,source,other,cue,
        construction['final_bar_start_frame'],26901)
    entry,previous = selection['entry_frame'],selection['previous_bar_frame']
    bed_offsets = spec['eight_bar_bed_offsets_frames']
    bar_widths = np.diff(bed_offsets)
    if abs((entry-previous)/float(np.median(bar_widths))-1) > .03:
        raise ValueError('observed_outro_bar_incompatible_with_accepted_bed')
    delta = len(base)-cue
    edit_output,entry_output = previous+delta,entry+delta
    selected = None
    attempts = []
    for ordinal,peak in enumerate((.05,.10,.20,.40),1):
        whoosh_effect,outro_effect_info = rising_whoosh_fill(whoosh,sweep_rate,RATE,entry-previous,peak=peak)
        outro,outro_junction = assemble_outro(source,vocals,base.copy(),whoosh_effect,RATE,
            entry_frame=entry,previous_bar_frame=previous,observed_downbeats_frames=spec['tail_downbeat_frames'],
            bed_bar_offsets_frames=bed_offsets,end_fade_frames=4410)
        raw = np.concatenate((raw_intro[:len(base)],outro[cue:]))
        if not np.array_equal(raw[:edit_output],raw_intro[:edit_output]):
            raise ValueError('intro_or_body_before_authorized_ending_edit_changed')
        components = transition_component_levels(source,vocals,base,whoosh_effect,RATE,
            entry_frame=entry,previous_bar_frame=previous,end_fade_frames=4410)
        if pcm_hash(outro[previous:previous+components['frames']]) != components['mixed_PCM_sha256']:
            raise ValueError('component_observations_do_not_replay_actual_assembly')
        candidate_path = root/('calibration-%02d.wav'%ordinal)
        sf.write(candidate_path,raw,RATE,subtype='FLOAT')
        attempt = {'candidate_index':ordinal,'effect_peak':peak,'effect':outro_effect_info,
            'effect_source_file_identity':records['sweep'],'components':components,
            'raw_full_sample_peak':float(np.max(np.abs(raw))),
            'raw_full_file_identity':identity(candidate_path),'raw_mastering_calls':0,
            'effect_span_source_frames':[previous,entry],'raw_margin_LU':2.5}
        try:
            measured = audit_intro_handoff(candidate_path,entry_output)
            numbers = [measured.get(key) for key in ('momentary_delta_lu','short_term_delta_lu')]
            admitted = (measured.get('status')=='passed_engineering_policy'
                and all(type(value) in (int,float) and math.isfinite(value) and abs(value)<=2.5
                        for value in numbers))
            invalid = [key for key,value in zip(('momentary_delta_lu','short_term_delta_lu'),numbers)
                if type(value) not in (int,float) or not math.isfinite(value)]
            # A malformed delta must remain a refused, serializable observation.
            safe_measured = {**measured,**{key:None for key in invalid}}
            attempt.update(raw_handoff=safe_measured,raw_margin_passed=admitted,
                invalid_delta_fields=invalid)
        except Exception as error:
            attempt.update(raw_handoff=None,raw_margin_passed=False,
                refusal='raw_meter_failed',exception_type=type(error).__name__)
            old.write_json(analysis/('CALIBRATION-%02d.json'%ordinal),attempt)
            old.write_json(analysis/'FILL-SELECTION.json',{'status':'refused_unmeasured',
                'attempted_candidates':ordinal,'maximum_candidates':4,'selected_candidate':None})
            raise ValueError('rising_fill_raw_meter_unavailable') from error
        old.write_json(analysis/('CALIBRATION-%02d.json'%ordinal),attempt)
        attempts.append({'candidate_index':ordinal,'effect_peak':peak,'raw_margin_passed':admitted})
        if admitted:
            selected = ordinal
            break
    fill_selection = {'status':'selected_raw_margin_pending_final_master' if selected else 'refused',
        'selected_candidate':selected,'maximum_candidates':4,'attempts':attempts,
        'fixed_effect_peaks':[.05,.10,.20,.40],'raw_margin_LU':2.5,'final_gate_LU':3.,
        'cue_and_bed_gain_unchanged':True,'professional_quality_established':False}
    old.write_json(analysis/'FILL-SELECTION.json',fill_selection)
    if selected is None:
        raise ValueError('no_fixed_last_bar_fill_passes_raw_margin')
    raw_path = root/'unmastered-complete.wav';sf.write(raw_path,raw,RATE,subtype='FLOAT')
    mastering = master_peak_copy(raw_path,root/'master',ceiling_dbfs=-3.,export_mp3=True,normalize_peak=True)
    # Retain owned numeric/PCM/meter evidence, without local paths or exceptions.
    master_keys = ('status','method','normalize_peak','applied_gain_linear','applied_gain_db',
        'true_peak_ceiling_dbfs','meter_guard_db','output_sha256','pcm_audit',
        'input_levels','wav_levels','mp3_levels','attempts')
    measurements = {'mastering':{key:mastering[key] for key in master_keys if key in mastering},
        'prefix_gain_equivalence':None,'body_gain_equivalence':None,'handoffs':None}
    old.write_json(analysis/'ENGINEERING-MEASUREMENTS-master_saved.json',
        {**measurements,'phase':'master_saved'})
    export = root/'export';export.mkdir()
    shutil.copyfile(mastering['wav_path'],export/'full.wav');shutil.copyfile(mastering['mp3_path'],export/'full.mp3')
    saved,rate = sf.read(export/'full.wav',dtype='float32',always_2d=True)
    gain = mastering['applied_gain_linear']
    expected = apply_uniform_output_gain(raw[:edit_output],gain,allow_boost=True)
    measurements['prefix_gain_equivalence'] = bool(rate==RATE and np.array_equal(saved[:edit_output],expected))
    old.write_json(analysis/'ENGINEERING-MEASUREMENTS-saved_prefix_checked.json',
        {**measurements,'phase':'saved_prefix_checked','saved_sample_rate_hz':rate,
         'expected_sample_rate_hz':RATE,'prefix_frames':edit_output})
    if not measurements['prefix_gain_equivalence']:
        raise ValueError('saved_prefix_uniform_gain_equivalence_failed')
    body_expected = apply_uniform_output_gain(source[cue:previous],gain,allow_boost=True)
    measurements['body_gain_equivalence'] = bool(np.array_equal(saved[len(base):edit_output],body_expected))
    old.write_json(analysis/'ENGINEERING-MEASUREMENTS-saved_body_checked.json',
        {**measurements,'phase':'saved_body_checked','body_frames':previous-cue})
    if not measurements['body_gain_equivalence']:
        raise ValueError('saved_original_body_before_ending_edit_changed')
    handoffs = {'intro':audit_intro_handoff(export/'full.wav',len(base)),
                'outro':audit_intro_handoff(export/'full.wav',entry_output)}
    measurements['handoffs'] = handoffs
    old.write_json(analysis/'ENGINEERING-MEASUREMENTS-handoffs_measured.json',
        {**measurements,'phase':'handoffs_measured'})
    if any(row['status']!='passed_engineering_policy' for row in handoffs.values()):
        raise ValueError('saved_handoff_exceeds_existing_3LU_policy')
    sf.write(export/'outro.wav',saved[entry_output:],RATE,subtype='FLOAT')
    sf.write(export/'tail-preview.wav',saved[max(0,edit_output-10*RATE):],RATE,subtype='FLOAT')
    exports={}
    for name in ('full.wav','full.mp3','outro.wav','tail-preview.wav'):
        path=export/name;header=sf.info(path);meter=loudness(path,header.duration)
        if type(meter.get('true_peak_dbfs')) not in (int,float) or not math.isfinite(meter['true_peak_dbfs']) or meter['true_peak_dbfs']>-3.:
            raise ValueError('saved_derivative_peak_failed')
        exports[name]={**identity(path),'frames':header.frames,'rate':header.samplerate,'channels':header.channels,'meter':meter}
    if (exports['full.wav']['sha256']!=mastering['output_sha256']['mastered.wav']
            or exports['full.mp3']['sha256']!=mastering['output_sha256']['mastered.mp3']):
        raise ValueError('final_master_copy_changed')
    for role in ('source','drums','other','vocals'):
        if identity(root/'inputs'/(role+'.mp3')) != records[role]:
            raise ValueError('input_changed_after_render')
    result={'schema':'saved-stem-intro-outro-case-v1','status':'rendered_engineering_candidate',
        'inputs':records,'selection':selection,'tail_analysis':tail,'intro_construction':construction,
        'intro_junction':intro_junction,'intro_effect':intro_effect_info,'intro_level_match':levels,
        'outro_junction':outro_junction,'outro_effect':outro_effect_info,'outro_fill_selection':fill_selection,
        'mastering':mastering,
        'handoffs':handoffs,'exports':exports,'sample_rate_hz':RATE,'source_frames':len(source),
        'output_frames':len(saved),'intro_cue_output_frame':len(base),'source_to_output_delta_frames':delta,
        'outro_entry_source_frame':entry,'outro_entry_output_frame':entry_output,
        'ending_edit_start_source_frame':previous,'ending_edit_start_output_frame':edit_output,
        'original_prefix_before_edit_gain_equivalence':True,'original_body_before_edit_gain_equivalence':True,
        'source_EOF_fits_outro':True,'one_final_mastering_call':True,
        'prefix_expected_PCM_sha256':pcm_hash(expected),'prefix_saved_PCM_sha256':pcm_hash(saved[:edit_output]),
        'published_musical_quality':False,'vocal_absence_established':False,
        'outro_can_contain_retained_original_vocal_stem_tail':True,
        'limitations':['All original saved vocal-stem samples are kept through EOF; that stem is not pure vocal ground truth.',
            'Only source minus saved vocal stem crossfades; this algebra does not certify isolated accompaniment.',
            'Tail RMS rule selects an arrangement estimate, not an exact last vocal phrase.',
            'Observed tail anchors and reused donor remain estimates; no constant global BPM extension.',
            'The eight-bar bed has no intro pickup, but its early part can overlap the original vocal tail.',
            'All processing uses decoded lossy MP3 stems; no lossless source or taste claim.']}
    old.write_json(export/'RESULT.json',result)
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=('source','analyze','render'),default='render')
    parser.add_argument('--work-root',type=Path)
    parser.add_argument('--entry-source-frame',type=int)
    args=parser.parse_args()
    if args.mode=='source':
        dependencies();print(json.dumps({'status':'source_identity_checked_no_audio'}));return 0
    root=args.work_root.absolute();root.mkdir(parents=True,exist_ok=False)
    try:
        result=run(root,args.mode,args.entry_source_frame)
        print(json.dumps({'status':result['status']}));return 0
    except BaseException as error:
        with (root/'FAILED.json').open('x',encoding='utf-8') as stream:
            json.dump({'status':'failed','exception_type':type(error).__name__,
                'HTTP_status':error.code if isinstance(error,urllib.error.HTTPError) else None},stream)
        print(json.dumps({'status':'failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':
    raise SystemExit(main())
