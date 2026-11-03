"""General saved-stem playlist pilot: measured hypotheses, never listening proof.

Acquisition is a separate caller responsibility. Only already saved source, four
real native-clock stems, a source-bound rhythm report and a licensed sweep enter
this adapter. No API key, URL, provider submission or model download is accepted.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil
import subprocess

import numpy as np
import soundfile as sf

RATE = 44100
ROLES = ('source', 'drums', 'bass', 'other', 'vocals')
OWNED_REASON_CODES = frozenset({
    'decoded_native_clock_changed', 'distinct_real_source_and_stem_paths_required',
    'generated_outro_gain_invalid', 'automatic_outro_raw_measurement_unavailable',
    'automatic_outro_no_passing_tested_gain', 'automatic_outro_saved_handoff_failed',
    'donor_geometry_mismatch', 'downbeat_indices_invalid', 'downbeat_not_observed_on_beat',
    'five_real_local_input_roles_required', 'input_changed_during_render',
    'input_file_identity_mismatch', 'intro_and_outro_edit_regions_overlap',
    'invalid_native_stereo_PCM', 'local_path_and_sha256_only', 'no_active_drum_donor',
    'no_four_bar_sustained_vocal_cue', 'no_stable_active_four_or_eight_bar_donor',
    'no_supported_sustained_vocal_activity', 'original_body_not_preserved_under_single_global_gain',
    'pre_master_reference_handoff_not_accepted', 'reused_source_identity_changed',
    'rhythm_events_invalid', 'rhythm_file_identity_mismatch', 'rhythm_native_event_collision',
    'rhythm_source_binding_invalid', 'rhythm_unavailable',
    'saved_handoff_exceeds_existing_3LU_policy', 'saved_true_peak_ceiling_failed',
    'short_opening_measured_prefix_refused', 'short_opening_saved_handoff_failed',
    'source_and_stem_native_geometry_mismatch_no_crop_or_pad', 'source_duration_outside_pilot_bound',
    'ending_pulse_runtime_PCM_binding_invalid', 'ending_pulse_runtime_input_changed',
    'ending_pulse_runtime_frame_clock_invalid', 'sweep_identity_mismatch', 'unsupported_explicit_review_policy', 'unsupported_explicit_tail_policy',
    'unsupported_native_rate_or_channels_no_resampling', 'unsupported_or_inconsistent_observed_meter',
    'vocal_pickup_does_not_fit_final_intro_bar', 'unsupported_explicit_grid_policy',
    'earlier_sustained_voice_precedes_supported_local_cue', 'terminal_endpoint_policy_not_verified',
})
DIAGNOSTIC_SOURCE_PATHS = (
    'development/playlist24-engine/runner.py',
    'development/playlist24-engine/labelled_entry.py',
    'development/playlist24-engine/labelled_outro.py',
    'development/playlist24-engine/reference_handoff.py',
    'development/playlist24-engine/tail_transition.py',
    'development/mvsep-intro-loop/runner.py', 'development/mvsep-outro-loop/runner.py',
    'src/djai/intro_audio.py', 'src/djai/intro_preparation.py', 'src/djai/quality.py',
    'src/djai/jobs.py', 'src/djai/intro_rhythm_worker.py', 'src/djai/models.py',
    'src/djai/audio.py', 'src/djai/cache.py',
    'development/playlist24-engine/ending_pulse.py',
    'development/playlist24-engine/tail_endpoint_probe.py',
)


def failure_details(error):
    """Project one trusted source location; never copy messages or frame locals."""
    own=Path(__file__).resolve()
    repo=own.parents[2]
    trusted={(repo/relative).resolve():relative for relative in DIAGNOSTIC_SOURCE_PATHS}
    # Tests/importlib may name this source differently. The public label remains
    # fixed to its repository role, never its actual local path.
    trusted[own]='development/playlist24-engine/runner.py'
    tb=error.__traceback__;last=None;location=None;traversed=0
    while tb is not None and traversed<128:
        last=tb;code=tb.tb_frame.f_code
        try:
            relative=trusted.get(Path(code.co_filename).resolve())
        except (OSError,ValueError):
            relative=None
        name=code.co_name
        if relative and type(tb.tb_lineno) is int and tb.tb_lineno>0 and len(name)<=80 and (name.isidentifier() or name=='<module>'):
            location={'file':relative,'function':name,'line':tb.tb_lineno,'is_origin':tb.tb_next is None}
        tb=tb.tb_next;traversed+=1
    reason=None
    if (tb is None and last is not None and type(error) is ValueError
            and len(error.args)==1 and type(error.args[0]) is str
            and error.args[0] in OWNED_REASON_CODES):
        try:
            if Path(last.tb_frame.f_code.co_filename).resolve()==own:
                reason=error.args[0]
        except (OSError,ValueError):
            pass
    return {'reason_code':reason,'location':location}


def identity(path):
    path = Path(path)
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'bytes': path.stat().st_size, 'sha256': digest}


def save_json(path, data):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def validate_pcm(value):
    if (not isinstance(value, np.ndarray) or value.dtype != np.float32
            or value.ndim != 2 or value.shape[1] != 2 or not len(value)
            or not np.isfinite(value).all() or np.max(np.abs(value)) > 1e6):
        raise ValueError('invalid_native_stereo_PCM')
    return value


def grid_from_rhythm(report, source_sha256, frames, rate=RATE, *, grid_policy='global'):
    """Retain observed meter; do not manufacture a uniform BPM clock."""
    if (type(frames) is not int or frames < 2 or type(rate) is not int
            or not 8000 <= rate <= 192000 or not isinstance(report, dict)
            or report.get('status') != 'complete'
            or report.get('source_sha256') != source_sha256):
        raise ValueError('rhythm_source_binding_invalid')
    rhythm = report.get('analysis', {}).get('rhythm', {})
    if rhythm.get('status') != 'estimated':
        raise ValueError('rhythm_unavailable')
    events = []
    for name in ('beats_seconds', 'downbeats_seconds'):
        values = rhythm.get(name)
        if (not isinstance(values, list) or not 2 <= len(values) <= 100000
                or any(type(x) not in (int, float) or not math.isfinite(x)
                       or not 0 <= x <= frames/rate for x in values)
                or any(b <= a for a, b in zip(values, values[1:]))):
            raise ValueError('rhythm_events_invalid')
        native = [round(x*rate) for x in values]
        if any(b <= a for a, b in zip(native, native[1:])):
            raise ValueError('rhythm_native_event_collision')
        events.append(native)
    beats, downbeats = events
    indices = []
    for event in downbeats:
        nearest = int(np.argmin(np.abs(np.asarray(beats, dtype=np.int64)-event)))
        # Upstream publishes downbeats projected onto beats. Reject a new snap.
        if abs(beats[nearest]-event) > 1:
            raise ValueError('downbeat_not_observed_on_beat')
        indices.append(nearest)
    if any(b <= a for a, b in zip(indices, indices[1:])):
        raise ValueError('downbeat_indices_invalid')
    if grid_policy=='local_observed':
        return load_local_grid().build_local_grid(beats,downbeats,indices,rate=rate,
            source_sha256=source_sha256,method=rhythm.get('method'))
    if grid_policy!='global':
        raise ValueError('unsupported_explicit_grid_policy')
    spacings = [b-a for a,b in zip(indices,indices[1:])]
    meter = max(set(spacings),key=spacings.count)
    if len(indices) < 9 or meter not in (3,4,6) or spacings.count(meter)/len(spacings)<.9:
        raise ValueError('unsupported_or_inconsistent_observed_meter')
    return {'status': 'estimated', 'sample_rate_hz': rate, 'time_origin_seconds': 0,
        'beats_per_bar': meter, 'beat_frames': beats, 'downbeat_indices': indices,
        'downbeat_frames': [beats[x] for x in indices],
        'source_sha256': source_sha256, 'method': rhythm.get('method'),
        'meter_authority': 'observed_beat_spacing_model_hypothesis_not_time_signature',
        'professional_qualified': False}


def _rms(value):
    return float(np.sqrt(np.mean(np.square(value, dtype=np.float64)))) if len(value) else 0.


def vocal_guard_refusal_diagnostic(active, grid, *, hop, rate, frames,
        strongest, threshold, candidate_count, proposed, earlier):
    """Project existing decisions and exact activity mask; no new audio judgment."""
    runs=[];start=None
    for index,value in enumerate(active):
        if bool(value) and start is None:
            start=index
        elif not bool(value) and start is not None:
            runs.append([start,index]);start=None
    if start is not None:
        runs.append([start,len(active)])
    return {'schema':'playlist24-vocal-guard-refusal-diagnostics-v1',
        'status':'refused_earlier_sustained_activity',
        'refusal_reason':'earlier_sustained_voice_precedes_supported_local_cue',
        'source_sha256':grid['source_sha256'],'sample_rate_hz':rate,
        'source_frames':frames,'activity_hop_frames':hop,
        'activity_window_count':len(active),
        'active_window_count':sum(end-start for start,end in runs),
        'active_window_runs':runs,
        'run_unit':'zero_based_half_open_activity_window_indices',
        'last_activity_window_frames':frames-(len(active)-1)*hop,
        'threshold_rms':threshold,'strongest_99th_percentile_window_rms':strongest,
        'candidate_count':candidate_count,'proposed_cue':dict(proposed),
        'earlier_voice_guard':dict(earlier),
        'guard_unchanged':True,'word_onset_verified':False,
        'musical_acceptance':False,
        'limitations':['Threshold activity is not verified singing, words or stem purity.',
            'The earlier audit groups are actual beat windows, not asserted bars.',
            'A short effect plus later singing can conservatively trigger this refusal.']}


def select_vocal_cue(vocals, grid, rate=RATE, *, diagnostic_sink=None):
    """Require a four-bar activity run, allowing syllabic/breath gaps.

    This is a separated-stem activity estimate, not ASR, word verification or
    proof of absent leakage. A single short vocal tag is deliberately insufficient.
    """
    validate_pcm(vocals)
    anchors = grid['downbeat_frames']
    hop = max(1, round(.05*rate))
    energies = np.asarray([_rms(vocals[i:i+hop]) for i in range(0,len(vocals),hop)])
    strongest = float(np.quantile(energies, .99))
    threshold = max(10**(-45/20), strongest*10**(-24/20))
    if strongest < threshold:
        raise ValueError('no_supported_sustained_vocal_activity')
    active = energies >= threshold
    candidates = []
    meter=grid['beats_per_bar']
    for index in range(len(anchors)-4):
        if (grid.get('grid_policy')=='local_observed'
                and index not in grid['qualifying_local_four_bar_start_indices']):
            continue
        if grid['downbeat_indices'][index:index+5] != list(range(
                grid['downbeat_indices'][index], grid['downbeat_indices'][index]+4*meter+1,meter)):
            continue
        fractions = []
        for a,b in zip(anchors[index:index+4], anchors[index+1:index+5]):
            segment = active[a//hop:max(a//hop+1, math.ceil(b/hop))]
            fractions.append(float(np.mean(segment)))
        start, end = anchors[index], anchors[index+4]
        segment = active[start//hop:math.ceil(end/hop)]
        active_seconds = float(np.sum(segment))*hop/rate
        if (sum(x >= .25 for x in fractions) < 3 or np.mean(segment) < .35
                or active_seconds < 3.):
            continue
        # Backtrack within this first observed bar to the earliest active 50ms
        # cell. The selected source cue remains an observed bar, with at most
        # one complete preceding-bar pickup preserved in the intro.
        hits = np.flatnonzero(active[start//hop:math.ceil(anchors[index+1]/hop)])
        if not len(hits):
            continue
        onset = max(start, (start//hop+int(hits[0]))*hop)
        beat_width = float(np.median(np.diff(grid['beat_frames'])))
        if onset-start <= beat_width*.5:
            cue_index = index
        else:
            cue_index = index+1
        cue = anchors[cue_index]
        previous = anchors[cue_index-1] if cue_index else None
        if cue < 0 or (previous is not None and onset < previous):
            continue
        candidates.append({'cue_source_frame':cue, 'onset_frame':onset,
            'previous_bar_frame':previous, 'four_bar_activity_fractions':fractions,
            'active_seconds_in_four_bars':active_seconds,
            'threshold_rms':threshold, 'strongest_99th_percentile_window_rms':strongest,
            'status':'estimated', 'word_onset_verified':False,
            'method':'50ms separated-vocals RMS, relative24dB/absolute45dB floor, sustained4bar occupancy',
            'pickup_frames':max(0,cue-onset), 'one_bar_pickup_available':previous is not None})
    if not candidates:
        raise ValueError('no_four_bar_sustained_vocal_cue')
    selected=candidates[0]
    if grid.get('grid_policy')=='local_observed':
        guard=load_local_grid().earlier_sustained_voice(active,grid,hop=hop,rate=rate,
            selected_onset_frame=selected['onset_frame'])
        if guard['status']=='earlier_sustained_activity_estimated':
            # A qualifying four-bar run may start just after an existing vocal
            # pickup. Preserve that activity at its original source positions;
            # never move the qualified cue or invent a preceding downbeat.
            cue_index=anchors.index(selected['cue_source_frame'])
            previous_index=cue_index-1
            previous=selected['previous_bar_frame']
            earlier=guard.get('onset_frame')
            indices=grid.get('downbeat_indices')
            beats=grid.get('beat_frames')
            qualifying=grid.get('qualifying_local_four_bar_start_indices')
            bounded=(type(grid.get('beats_per_bar')) is int and grid['beats_per_bar']==4
                and previous_index>=0
                and type(previous) is int and type(earlier) is int
                and 0<=previous<=earlier<selected['onset_frame']<=selected['cue_source_frame']
                and anchors[previous_index]==previous
                and type(grid.get('invented_or_projected_anchors')) is int
                and grid['invented_or_projected_anchors']==0
                and type(qualifying) is list
                and all(type(x) is int and 0<=x<len(anchors)-4 for x in qualifying)
                and previous_index in qualifying
                and type(indices) is list and len(indices)==len(anchors)
                and type(beats) is list
                and type(indices[previous_index]) is int and type(indices[cue_index]) is int
                and 0<=indices[previous_index]<indices[cue_index]<len(beats)
                and indices[cue_index]-indices[previous_index]==4)
            if bounded:
                span=beats[indices[previous_index]:indices[cue_index]+1]
                bounded=(len(span)==5 and all(type(x) is int and x>=0 for x in span)
                    and all(b>a for a,b in zip(span,span[1:]))
                    and span[0]==previous and span[-1]==selected['cue_source_frame'])
            if bounded:
                rechecked=load_local_grid().earlier_sustained_voice(active,grid,hop=hop,rate=rate,
                    selected_onset_frame=earlier)
                if rechecked['status']=='no_earlier_sustained_activity_found':
                    original_onset=selected['onset_frame']
                    selected=dict(selected,onset_frame=earlier,
                        pickup_frames=selected['cue_source_frame']-earlier)
                    selected['pickup_preservation']={
                        'policy':'adjacent_complete_four_beat_pickup_v1',
                        'source_sha256':grid['source_sha256'],
                        'previous_observed_anchor_frame':previous,
                        'previous_anchor_index':previous_index,
                        'previous_anchor_beat_index':indices[previous_index],
                        'cue_anchor_beat_index':indices[cue_index],
                        'original_onset_frame':original_onset,'retained_activity_onset_frame':earlier,
                        'retained_source_pickup_frames':[earlier,selected['cue_source_frame']],
                        'qualified_cue_unchanged':True,'grid_unchanged':True,
                        'earlier_guard_before_preservation':guard,
                        'unchanged_guard_rechecked':True,'word_onset_verified':False,
                        'final_intro_bar_fit':'required_later_by_existing_renderer'}
                guard=rechecked
        if guard['status']!='no_earlier_sustained_activity_found':
            if diagnostic_sink is not None:
                diagnostic_sink(vocal_guard_refusal_diagnostic(active,grid,
                    hop=hop,rate=rate,frames=len(vocals),strongest=strongest,
                    threshold=threshold,candidate_count=len(candidates),
                    proposed=selected,earlier=guard))
            raise ValueError('earlier_sustained_voice_precedes_supported_local_cue')
        selected['earlier_voice_guard']=guard
    return selected


def _fingerprint(value, bins=64):
    """A phase-independent short energy contour; ranking, not listening score."""
    parts = np.array_split(value, bins)
    vector = np.asarray([_rms(part) for part in parts])
    norm = float(np.linalg.norm(vector))
    return vector/norm if norm > 1e-12 else vector


def _spectral_fingerprint(value):
    """Compare accompaniment pitch/timbre distributions as a bounded heuristic."""
    signal=np.mean(value,axis=1,dtype=np.float64)
    width=4096
    if len(signal)<width:
        signal=np.pad(signal,(0,width-len(signal)))
    positions=np.linspace(0,len(signal)-width,min(64,max(1,len(signal)//width))).astype(int)
    window=np.hanning(width)
    spectrum=np.mean([np.abs(np.fft.rfft(signal[pos:pos+width]*window))
                      for pos in positions],axis=0)
    norm=float(np.linalg.norm(spectrum))
    return spectrum/norm if norm>1e-12 else spectrum


def select_donor(drums, other, grid, rate=RATE, required_outro_bar_frames=None):
    validate_pcm(drums); validate_pcm(other)
    if drums.shape != other.shape:
        raise ValueError('donor_geometry_mismatch')
    if required_outro_bar_frames is not None and (type(required_outro_bar_frames) is not int or required_outro_bar_frames<=0):
        raise ValueError('donor_geometry_mismatch')
    anchors = grid['downbeat_frames']
    energies = [_rms(drums[a:b]) for a,b in zip(anchors,anchors[1:])]
    reference = max(energies, default=0.)
    if reference < 1e-6:
        raise ValueError('no_active_drum_donor')
    candidates = {8:[],4:[]}
    meter=grid['beats_per_bar']
    for count in (8,4):
        for index in range(len(anchors)-count):
            indices = grid['downbeat_indices'][index:index+count+1]
            if indices != list(range(indices[0],indices[0]+count*meter+1,meter)):
                continue
            bounds = anchors[index:index+count+1]
            offsets = [x-bounds[0] for x in bounds]
            widths = np.diff(offsets)
            if np.max(np.abs(widths/np.median(widths)-1)) > .03:
                continue
            if required_outro_bar_frames is not None and abs(required_outro_bar_frames/float(np.median(widths))-1)>.03:
                continue
            rms_bars = energies[index:index+count]
            if min(rms_bars) < reference*.2 or max(rms_bars)/max(min(rms_bars),1e-12)>2.:
                continue
            fingerprints = [_fingerprint(drums[a:b]) for a,b in zip(bounds,bounds[1:])]
            # An eight-bar donor must repeat its first four-bar rhythm in its
            # second half; otherwise the coherent four-bar option is used twice.
            repeat_similarity = (min(float(np.dot(fingerprints[i],fingerprints[i+4]))
                                     for i in range(4)) if count == 8 else None)
            if count == 8 and repeat_similarity < .85:
                continue
            start,end = bounds[0],bounds[-1]
            drum_rms,other_rms = _rms(drums[start:end]),_rms(other[start:end])
            other_similarity=None
            if count==8:
                first,second=other[start:bounds[4]],other[bounds[4]:end]
                first_rms,second_rms=_rms(first),_rms(second)
                other_similarity=float(np.dot(_spectral_fingerprint(first),_spectral_fingerprint(second)))
                # Strongly changing melody is precisely what makes an intro
                # difficult to blend. Prefer one4bar phrase repeated rather than
                # accept different melodic halves on an identical drum pattern.
                if (max(first_rms,second_rms)>drum_rms*.01 and
                        (other_similarity<.95 or max(first_rms,second_rms)>
                         1.5*max(min(first_rms,second_rms),1e-12))):
                    continue
            score = other_rms/max(drum_rms,1e-12)+float(np.std(rms_bars)/np.mean(rms_bars))
            candidates[count].append({'source_start_frame':start,'source_end_frame':end,
                'bar_offsets_frames':offsets,'repeat':1 if count==8 else 2,
                'score':score,'score_kind':'heuristic_lower_accompaniment_and_drum_level_variation',
                'eight_bar_rhythm_repeat_cosine_minimum':repeat_similarity,
                'eight_bar_other_spectrum_repeat_cosine':other_similarity,
                'drum_rms':drum_rms,'other_rms':other_rms,
                'status':'estimated','vocal_absence_established':False})
    chosen = candidates[8] or candidates[4]
    if not chosen:
        raise ValueError('no_stable_active_four_or_eight_bar_donor')
    selected=min(chosen,key=lambda row:(row['score'],row['source_start_frame']))
    if required_outro_bar_frames is not None:
        selected['joint_outro_geometry']={'required_bar_frames':required_outro_bar_frames,
            'maximum_relative_difference':abs(required_outro_bar_frames/float(np.median(np.diff(selected['bar_offsets_frames'])))-1),
            'limit':.03,'filtered_before_eight_or_four_bar_priority':True}
    return selected


def load_adapter(repo, name):
    path = Path(repo)/'development'/name/'runner.py'
    spec = importlib.util.spec_from_file_location(name.replace('-','_'),path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_reused_source(repo):
    spec=json.loads(Path(__file__).with_name('SOURCE.json').read_text(encoding='utf-8'))
    for relative,expected in spec['reused_files'].items():
        if identity(Path(repo)/relative)!=expected:
            raise ValueError('reused_source_identity_changed')
    return spec


def load_local_grid():
    path=Path(__file__).with_name('local_grid.py')
    spec=importlib.util.spec_from_file_location('playlist24_local_grid',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def load_reference(repo):
    path=Path(repo)/'development/playlist24-engine/reference_handoff.py'
    spec=importlib.util.spec_from_file_location('playlist24_reference_handoff',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_tail_transition(repo):
    path=Path(repo)/'development/playlist24-engine/tail_transition.py'
    spec=importlib.util.spec_from_file_location('playlist24_tail_transition',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_ending_component(repo,name):
    if name not in ('ending_pulse','tail_endpoint_probe','labelled_entry','labelled_outro'):
        raise ValueError('unsupported_explicit_tail_policy')
    path=Path(repo)/'development/playlist24-engine'/(name+'.py')
    spec=importlib.util.spec_from_file_location('playlist24_'+name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def runtime_endpoint(repo,paths,identities,arrays,pcm_hash):
    """Measure current owned inputs; independently join streamed and decoded PCM."""
    roles=('source','drums','other','vocals')
    frames=len(arrays['source']);start=max(0,frames-60*RATE)
    if any(len(arrays[role])!=frames for role in roles):
        raise ValueError('ending_pulse_runtime_frame_clock_invalid')
    expected={role:pcm_hash(arrays[role]) for role in roles}
    probe=load_ending_component(repo,'tail_endpoint_probe')
    measured={role:probe.measure(paths[role],frames,start) for role in roles}
    if any(row['full_original_PCM_sha256']!=expected[role] or row['decoded_frames']!=frames
            or row['window_start_frame']!=start or row['window_end_frame']!=frames
            for role,row in measured.items()):
        raise ValueError('ending_pulse_runtime_PCM_binding_invalid')
    if any(identity(paths[role])!=identities[role] for role in roles):
        raise ValueError('ending_pulse_runtime_input_changed')
    return {'schema':'playlist24-native-tail-endpoint-measurements-v1',
        'status':'endpoint_measurements_complete','rate':RATE,'channels':2,
        'full_original_frames':frames,'window_start_frame':start,'window_end_frame':frames,
        'nominal_hop_frames':RATE//10,'maximum_bins_per_role':600,
        'input_identities':{role:identities[role] for role in roles},'roles':measured,
        'full_vocal_PCM_binding_verified':True,'whole_source_EOF_preserved_and_measured':True,
        'PCM_hashes_joined_to_current_decoded_arrays':True,'audio_exports':0,'model_calls':0,
        'provider_requests':0,'selection_or_trim_applied':False,'musical_acceptance':False},expected


def decode(path, destination):
    probe = subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file,pipe',
        '-select_streams','a:0','-show_entries','stream=sample_rate,channels',
        '-of','json',str(path)],capture_output=True,timeout=30,check=True)
    streams = json.loads(probe.stdout)['streams']
    if len(streams)!=1 or (int(streams[0]['sample_rate']),streams[0]['channels'])!=(RATE,2):
        raise ValueError('unsupported_native_rate_or_channels_no_resampling')
    subprocess.run(['ffmpeg','-nostdin','-hide_banner','-v','error','-xerror',
        '-protocol_whitelist','file,pipe','-i',str(path),'-map','0:a:0','-vn',
        '-map_metadata','-1','-c:a','pcm_f32le','-n',str(destination)],
        capture_output=True,timeout=180,check=True)
    value,rate = sf.read(destination,dtype='float32',always_2d=True)
    if rate!=RATE:
        raise ValueError('decoded_native_clock_changed')
    return validate_pcm(value)


def prepare_labelled_outro(spec,entry,grid,inputs,frames):
    """Validate a caller-proposed cut; no claim that the whole chorus ends here."""
    def require(value):
        if not value:raise ValueError('labelled_outro_binding_invalid')
    require(type(frames) is int and frames>0)
    require(isinstance(entry,dict) and isinstance(spec,dict) and set(spec) in (
        {'policy','cut_frame','previous_bar_frame','alignment'},
        {'policy','cut_frame','previous_bar_frame','alignment','vocal_release'}))
    if 'vocal_release' in spec:require(spec['vocal_release']=='measured_next_context_pickup_release_v1')
    require(spec['policy']=='after_third_chorus_candidate_v1' and grid.get('events_inferred_by_decoder') is True)
    require(grid.get('source_sha256')==inputs['source']['sha256'] and grid.get('metric_analysis_identity')==entry['inputs']['metric'])
    row=spec['alignment'];require(isinstance(row,dict) and set(row)=={'path','sha256'})
    path=Path(row['path']);require(not path.is_symlink() and path.is_file() and path.stat().st_size<=16*1024**2)
    before=identity(path);require(before['sha256']==row['sha256'] and before==entry['inputs']['alignment'])
    a=json.loads(path.read_bytes());require(identity(path)==before)
    require(a.get('schema')=='labelled_section_alignment_v1' and a.get('musical_acceptance') is False and a.get('renderer_activation') is False)
    require({k:a['original_source'][k] for k in ('bytes','sha256')}==entry['original_source_identity'])
    require(a['vocal_source']==dict(inputs['vocals'],frames=frames,sample_rate_hz=RATE))
    sections=[(i,s) for i,s in enumerate(a['sections']) if s.get('label')=='chorus' and type(s.get('occurrence')) is int and s['occurrence']==3]
    require(len(sections)==1);index,section=sections[0];selected=section.get('selected_candidate')
    require(section.get('status')=='estimated' and isinstance(selected,dict) and selected in section['candidates'])
    bounds=section.get('unique_neighbor_bounds_frames');interval=selected.get('start_word_interval_frames')
    require(type(bounds) is list and len(bounds)==2 and all(type(v) is int for v in bounds) and 0<=bounds[0]<bounds[1]<=frames)
    require(type(interval) is list and len(interval)==2 and all(type(v) is int for v in interval) and bounds[0]<=interval[0]<interval[1]<=bounds[1])
    start=interval[0];later=[]
    for later_index,s in enumerate(a['sections'][index+1:],index+1):
        chosen=s.get('selected_candidate')
        if chosen is None:continue
        require(s.get('status')=='estimated' and isinstance(chosen,dict) and isinstance(s.get('candidates'),list) and chosen in s['candidates'])
        word=chosen.get('start_word_interval_frames')
        require(type(word) is list and len(word)==2 and all(type(v) is int for v in word) and 0<=word[0]<word[1]<=frames)
        later.append({'section_index':later_index,'section_id':s['section_id'],'start_word_interval_frames':word})
    stop=min([bounds[1],frames,*[s['start_word_interval_frames'][0] for s in later]])
    require(start<stop);hits=[];excluded=[]
    for hit in a['line_matches']:
        if hit['section_index']!=index:continue
        extent=hit['matched_extent_frames']
        require(isinstance(extent,list) and len(extent)==2 and all(type(x) is int for x in extent) and 0<=extent[0]<extent[1]<=frames)
        if not start<=extent[0]<bounds[1]:continue
        proof=hit['proof'];require(isinstance(proof.get('raw_report_identity'),dict) and isinstance(proof.get('source_identity'),dict))
        for pin in (proof['raw_report_identity'],proof['source_identity']):
            require(type(pin.get('bytes')) is int and pin['bytes']>0 and isinstance(pin.get('sha256'),str) and len(pin['sha256'])==64 and all(c in '0123456789abcdef' for c in pin['sha256']))
        if extent[0]<stop:
            require(extent[1]<=stop);hits.append(hit)
        else:excluded.append(hit)
    require(len(hits)>0);last=max(hit['matched_extent_frames'][1] for hit in hits)
    cut=spec['cut_frame'];previous=spec['previous_bar_frame'];anchors=grid['downbeat_frames']
    require(type(cut) is int and type(previous) is int and 0<=previous<last<=cut<=frames)
    require(cut in anchors and anchors.index(cut)>0 and anchors[anchors.index(cut)-1]==previous)
    require(identity(path)==before)
    result={'policy':'after_third_chorus_candidate_v1','entry_frame':cut,'previous_bar_frame':previous,
        'unchanged_source_prefix_end_frame':previous+(cut-previous)//2,'alignment_identity':before,'selected_section_id':section['section_id'],
        'last_matched_word_end_frame':last,'matched_context_hit_count':len(hits),'matched_context_evidence':hits,
        'original_unique_neighbor_bounds_frames':bounds,'selected_context_window_frames':[start,stop],
        'next_selected_contexts':later,'excluded_later_context_evidence':excluded,
        'cut_beyond_selected_context_frames':max(0,cut-stop),'physical_pickup_overlap_unverified':cut>stop,
        'omitted_source_range_frames':[cut,frames],'section_end_verified':False,'physical_vocal_tail_verified':False,
        'musical_acceptance':False,'professional_audio_review_passed':False}
    if 'vocal_release' in spec:
        require(later and min(s['start_word_interval_frames'][0] for s in later)<cut)
        result['vocal_release_policy']=spec['vocal_release']
    return result


def render_saved(job, root, *, review_policy='legacy', tail_policy='legacy', grid_policy='global'):
    """Prepare an intro+outro candidate from five local files; no provider calls."""
    from djai.intro_audio import apply_uniform_output_gain, source_drum_sweep
    from djai.intro_preparation import match_intro_levels, audit_intro_handoff
    from djai.quality import master_peak_copy, loudness
    if review_policy not in ('legacy','reference_engineering'):
        raise ValueError('unsupported_explicit_review_policy')
    if grid_policy not in ('global','local_observed'):
        raise ValueError('unsupported_explicit_grid_policy')
    if tail_policy not in ('legacy','terminal_transition','terminal_candidates','ending_pulse','terminal_endpoint'):
        raise ValueError('unsupported_explicit_tail_policy')
    if 'labelled_outro' in job and 'outro_rhythm' in job:
        raise ValueError('unsupported_explicit_tail_policy')
    automatic_outro_level=None
    automatic_outro_selected=False
    generated_gain=job.get('generated_outro_gain')
    if 'generated_outro_gain' in job:
        if (type(generated_gain) is not dict
                or set(generated_gain)!={'policy','gain_db'}
                or generated_gain['policy']!='generated_outro_copy_gain_v1'
                or type(generated_gain['gain_db']) not in (int,float)
                or not 0<=generated_gain['gain_db']<=12
                or not math.isfinite(generated_gain['gain_db'])
                or 'labelled_outro' in job or review_policy!='reference_engineering'):
            raise ValueError('generated_outro_gain_invalid')
        generated_gain=dict(generated_gain)
    root = Path(root)
    root.mkdir(parents=True,exist_ok=False)
    repo = Path(__file__).resolve().parents[2]
    verify_reused_source(repo)
    intro = load_adapter(repo,'mvsep-intro-loop')
    outro = load_adapter(repo,'mvsep-outro-loop')
    rows = job.get('inputs')
    if not isinstance(rows,dict) or set(rows)!=set(ROLES):
        raise ValueError('five_real_local_input_roles_required')
    paths,identities,arrays = {},{},{}
    for role,row in rows.items():
        if not isinstance(row,dict) or set(row)!={'path','sha256'}:
            raise ValueError('local_path_and_sha256_only')
        path = Path(row['path']).resolve(strict=True)
        if not path.is_file() or identity(path)['sha256']!=row['sha256']:
            raise ValueError('input_file_identity_mismatch')
        paths[role]=path
        identities[role]=identity(path)
    if len(set(paths.values()))!=5:
        raise ValueError('distinct_real_source_and_stem_paths_required')
    for role,path in paths.items():
        arrays[role]=decode(path,root/(role+'-decoded.wav'))
    source,drums,other,vocals = (arrays[x] for x in ('source','drums','other','vocals'))
    if any(value.shape!=source.shape for value in arrays.values()):
        raise ValueError('source_and_stem_native_geometry_mismatch_no_crop_or_pad')
    if not 20*RATE<=len(source)<=1200*RATE:
        raise ValueError('source_duration_outside_pilot_bound')
    labelled=None
    if 'labelled_entry' in job:
        if grid_policy!='local_observed':
            raise ValueError('unsupported_explicit_grid_policy')
        labelled_module=load_ending_component(repo,'labelled_entry')
        grid,cue,labelled=labelled_module.prepare(job['labelled_entry'],identities,len(source),
            grid_builder=load_local_grid().build_local_grid)
        rhythm_row=None
    else:
        rhythm_row=job.get('rhythm')
        if rhythm_row:
            rhythm_path=Path(rhythm_row['path']).resolve(strict=True)
            rhythm_identity_at_read=identity(rhythm_path)
            if rhythm_identity_at_read['sha256']!=rhythm_row['sha256']:
                raise ValueError('rhythm_file_identity_mismatch')
            report=json.loads(rhythm_path.read_text(encoding='utf-8'))
        else:
            from djai.jobs import run_worker
            report=run_worker(paths['source'],root/'rhythm',module='djai.intro_rhythm_worker',
                result_name='intro-rhythm.json',parameters={'backend':'beat_this'},
                timeout_seconds=600,memory_mib=3072)
        grid=(grid_from_rhythm(report,identities['source']['sha256'],len(source)) if grid_policy=='global' else
            grid_from_rhythm(report,identities['source']['sha256'],len(source),grid_policy=grid_policy))
    save_json(root/'GRID.json',grid)
    # Optional separate, complete source-bound clock for the ending only.
    # Intro cue/donor remain exclusively on the original grid above.
    tail_grid=grid
    outro_clock=None
    if 'outro_rhythm' in job:
        row=job['outro_rhythm']
        if (not isinstance(row,dict) or set(row)!={'path','sha256','grid_policy'}
                or row['grid_policy']!='local_observed'):
            raise ValueError('unsupported_explicit_grid_policy')
        outro_rhythm_path=Path(row['path']).resolve(strict=True)
        outro_rhythm_identity=identity(outro_rhythm_path)
        if outro_rhythm_identity['sha256']!=row['sha256']:
            raise ValueError('rhythm_file_identity_mismatch')
        outro_report=json.loads(outro_rhythm_path.read_text(encoding='utf-8'))
        if (type(outro_report.get('source_frames')) is not int or outro_report['source_frames']!=len(source)
                or type(outro_report.get('sample_rate_hz')) is not int or outro_report['sample_rate_hz']!=RATE
                or type(outro_report.get('candidate_analysis')) is not dict
                or outro_report['candidate_analysis'].get('musical_acceptance') is not False
                or outro_report['candidate_analysis'].get('professional_qualified') is not False
                or outro_report['candidate_analysis'].get('events_composited_or_projected') is not False):
            raise ValueError('rhythm_source_binding_invalid')
        native_grid=outro_report.get('native_grid')
        if (not isinstance(native_grid,dict) or type(native_grid.get('sample_rate_hz')) is not int
                or native_grid['sample_rate_hz']!=RATE or type(native_grid.get('beats_per_bar')) is not int):
            raise ValueError('rhythm_source_binding_invalid')
        for name in ('beat_frames','downbeat_frames','downbeat_indices'):
            values=native_grid.get(name)
            bound=len(native_grid['beat_frames']) if name=='downbeat_indices' else len(source)
            if (not isinstance(values,list) or len(values)<2
                    or any(type(x) is not int or not 0<=x<bound for x in values)
                    or any(b<=a for a,b in zip(values,values[1:]))):
                raise ValueError('rhythm_source_binding_invalid')
        if len(native_grid['downbeat_frames'])!=len(native_grid['downbeat_indices']):
            raise ValueError('rhythm_source_binding_invalid')
        tail_grid=grid_from_rhythm(outro_report,identities['source']['sha256'],len(source),grid_policy='local_observed')
        if (tail_grid!=outro_report.get('native_grid') or tail_grid['beats_per_bar']!=grid['beats_per_bar']):
            raise ValueError('unsupported_or_inconsistent_observed_meter')
        intro_rhythm_identity=rhythm_identity_at_read if rhythm_row else None
        if rhythm_row and identity(rhythm_path)!=intro_rhythm_identity:
            raise ValueError('rhythm_file_identity_mismatch')
        outro_clock={'policy':'separate_source_bound_local_outro_clock_v1','policy_version':1,
            'rhythm_identity':outro_rhythm_identity,'grid_identity':None,
            'intro_rhythm_identity':intro_rhythm_identity,
            'provenance':outro_report.get('candidate_analysis'),
            'intro_grid_unchanged':True,'events_composited_or_projected':False,
            'musical_acceptance':False,'professional_qualified':False}
        save_json(root/'OUTRO-GRID.json',tail_grid)
        outro_clock['grid_identity']=identity(root/'OUTRO-GRID.json')
    if labelled is not None:
        save_json(root/'LABELLED-ENTRY.json',labelled)
    else:
        if grid_policy=='local_observed':
            def retain_cue_refusal(diagnostic):
                save_json(root/'CUE-REFUSAL-DIAGNOSTICS.json',dict(diagnostic,
                    input_identities={role:identities[role] for role in ('source','vocals')},
                    grid_publication_identity=identity(root/'GRID.json')))
            cue=select_vocal_cue(vocals,grid,diagnostic_sink=retain_cue_refusal)
        else:
            cue=select_vocal_cue(vocals,grid)
    save_json(root/'CUE.json',cue)
    bound_outro_selection=None
    if 'labelled_outro' in job:
        if review_policy!='reference_engineering':
            raise ValueError('unsupported_explicit_review_policy')
        bound_outro_selection=prepare_labelled_outro(job['labelled_outro'],labelled,grid,identities,len(source))
        save_json(root/'LABELLED-OUTRO-SELECTION.json',bound_outro_selection)
    donor=(select_donor(drums,other,grid,RATE,bound_outro_selection['entry_frame']-bound_outro_selection['previous_bar_frame'])
        if bound_outro_selection is not None else select_donor(drums,other,grid))
    save_json(root/'DONOR.json',donor)
    start,end=donor['source_start_frame'],donor['source_end_frame']
    base,construction=intro.pair_intro(drums[start:end],other[start:end],RATE,donor['bar_offsets_frames'])
    final_bar=construction['final_bar_start_frame']
    sweep_row=job.get('sweep')
    if sweep_row:
        sweep_path=Path(sweep_row['path']).resolve(strict=True)
        if identity(sweep_path)['sha256']!=sweep_row['sha256']:
            raise ValueError('sweep_identity_mismatch')
        sweep,sweep_rate=sf.read(sweep_path,dtype='float32',always_2d=True)
        effect,effect_info=intro.fit_whoosh(sweep,sweep_rate,len(base),final_bar)
    else:
        effect,effect_info=source_drum_sweep(drums[start:end],RATE,len(base),final_bar)
    cue_frame=cue['cue_source_frame']
    base,effect,levels=match_intro_levels(base,effect,source[cue_frame:cue_frame+len(base)],RATE,
        defer_output_headroom=True)
    protected=max(round(.1*RATE),cue['pickup_frames'])
    if protected>len(base)-final_bar:
        raise ValueError('vocal_pickup_does_not_fit_final_intro_bar')
    short_opening=cue_frame<len(base)-final_bar
    if not short_opening:
        raw_intro,junction=intro.join_pair(base,effect,source,other,cue_frame,final_bar,protected)
    else:
        # A song may open immediately with singing. There is no preceding
        # complete source bar to invent; retain only its actual saved pickup.
        from djai.intro_preparation import prepare_prefix_with_level_review
        try:
            prefix,junction=prepare_prefix_with_level_review(base,effect,source[:cue_frame],RATE,
                final_bar,grid['beats_per_bar'],source[cue_frame:cue_frame+len(base)],
                defer_output_headroom=True,refine_short_opening_fades=True)
        except ValueError as error:
            raise ValueError('short_opening_measured_prefix_refused') from error
        raw_intro=np.concatenate((prefix,source[cue_frame:]))
        junction.update(source_cue_frame=cue_frame,source_pickup_available_frames=cue_frame,
            original_body_PCM_identity_before_global_gain=True,
            method='actual_short_opening_pickup_no_fabricated_source_preroll')
    labelled_outro=None
    offsets=donor['bar_offsets_frames']
    if donor['repeat']==2:
        offsets=offsets+[offsets[-1]+x for x in offsets[1:]]
    if 'labelled_outro' in job:
        selection=bound_outro_selection
        tail_width=selection['entry_frame']-selection['previous_bar_frame']
        half_width=tail_width-tail_width//2
        final_width=offsets[-1]-offsets[-2];final_half=final_width-final_width//2
        tail_effect,tail_effect_info=(intro.fit_whoosh(sweep,sweep_rate,half_width,0) if sweep_row else
            source_drum_sweep(drums[start:end],RATE,half_width,0))
        final_effect,final_effect_info=(intro.fit_whoosh(sweep,sweep_rate,final_half,0) if sweep_row else
            source_drum_sweep(drums[start:end],RATE,final_half,0))
        component=load_ending_component(repo,'labelled_outro')
        cut_kwargs=dict(cut_frame=selection['entry_frame'],previous_bar_frame=selection['previous_bar_frame'],
            observed_downbeats_frames=grid['downbeat_frames'],bed_bar_offsets_frames=offsets,
            original_identity=labelled['original_source_identity'])
        release=None
        if selection.get('vocal_release_policy') is not None:
            release=component.plan_pickup_release(vocals,RATE,cut_frame=selection['entry_frame'],previous_bar_frame=selection['previous_bar_frame'],
                protected_word_end_frame=selection['last_matched_word_end_frame'],
                next_context_start_frame=min(s['start_word_interval_frames'][0] for s in selection['next_selected_contexts']),
                diagnostic_sink=lambda q:save_json(root/'VOCAL-RELEASE-MEASUREMENTS.json',q))
            save_json(root/'VOCAL-RELEASE.json',release);cut_kwargs['vocal_release']=release
        raw_source,tail_join=component.assemble(source,vocals,base,tail_effect,final_effect,RATE,**cut_kwargs)
        reference_handoff=component.review(source,vocals,base,raw_source,tail_effect,final_effect,RATE,**cut_kwargs)
        save_json(root/'REFERENCE-HANDOFF.json',reference_handoff)
        if (reference_handoff.get('accepted') is not True or reference_handoff.get('status')!='passed_declared_cut_construction'
                or reference_handoff.get('policy')!='declared_labelled_cut_eight_bar_reference_v1'
                or reference_handoff.get('section_end_verified') is not False
                or reference_handoff.get('musical_acceptance') is not False
                or reference_handoff.get('professional_audio_review_passed') is not False):
            raise ValueError('pre_master_reference_handoff_not_accepted')
        labelled_outro={'selection':selection,'final_effect':final_effect_info,'source_cut_is_explicit_candidate':True,
            'section_end_verified':False,'physical_vocal_tail_verified':False}
        if release is not None:
            labelled_outro.update(vocal_release=release,original_vocals_unity_through_cut=False,
                unchanged_source_prefix_range_frames=tail_join['unchanged_source_prefix_range_frames'],
                body_edited_range_frames=tail_join['body_edited_range_frames'])
        save_json(root/'LABELLED-OUTRO.json',labelled_outro)
    else:
        tail=outro.analyze_tail(source,drums,other,vocals,RATE,
            observed_downbeats_frames=tail_grid['downbeat_frames'][-13:])
        save_json(root/'TAIL-MEASUREMENTS.json',tail)
        offsets=donor['bar_offsets_frames']
        if donor['repeat']==2:
            offsets=offsets+[offsets[-1]+x for x in offsets[1:]]
        if tail_policy=='legacy':
            selection=outro.select_tail_entry(tail,len(base))
        elif tail_policy in ('ending_pulse','terminal_endpoint'):
            endpoint,hashes=runtime_endpoint(repo,paths,identities,arrays,outro.pcm_hash)
            save_json(root/'ENDPOINT-MEASUREMENTS.json',endpoint)
            endpoint_kwargs=({'terminal_event_fallback':True} if tail_policy=='terminal_endpoint' else {})
            selection=load_ending_component(repo,'ending_pulse').select_with_ending_pulse(tail,len(base),
                endpoint_report=endpoint,grid=tail_grid,bed_bar_offsets_frames=offsets,
                maximum_end_fade_frames=round(.1*RATE),expected_source_frames=len(source),expected_rate=RATE,
                expected_source_pcm_sha256=hashes['source'],expected_drums_pcm_sha256=hashes['drums'],
                expected_vocal_pcm_sha256=outro.pcm_hash(vocals),
                expected_observed_downbeats_frames=tail_grid['downbeat_frames'][-13:],**endpoint_kwargs)
            if tail_policy=='terminal_endpoint' and (selection.get('policy')!='ending_pulse_terminal_endpoint_v2'
                    or type(selection.get('policy_version')) is not int or selection['policy_version']!=2):
                raise ValueError('terminal_endpoint_policy_not_verified')
        else:
            module=load_tail_transition(repo)
            selector=(module.select_tail_transition if tail_policy=='terminal_transition' else module.select_tail_candidates)
            selection=selector(tail,len(base),
                bed_bar_offsets_frames=offsets, maximum_end_fade_frames=round(.1*RATE),
                expected_source_frames=len(source),expected_rate=RATE,
                expected_vocal_pcm_sha256=outro.pcm_hash(vocals),
                expected_observed_downbeats_frames=tail_grid['downbeat_frames'][-13:])
        tail_width=selection['entry_frame']-selection['previous_bar_frame']
        tail_effect,tail_effect_info=(intro.fit_whoosh(sweep,sweep_rate,tail_width,0) if sweep_row else
            source_drum_sweep(drums[start:end],RATE,tail_width,0))
        # Same actual selected bed, no original fullmix vocal pickup in this copy.
        remaining=selection['entry_frame']+len(base)-len(source)
        # The optional gain belongs to a separate generated outro copy only.
        # It never changes the shared intro bed, saved voice, source body or FX.
        outro_bed=(base if generated_gain is None else
            (base.astype(np.float64)*10**(generated_gain['gain_db']/20)).astype(np.float32))
        raw_source,tail_join=outro.assemble_outro(source,vocals,outro_bed,tail_effect,RATE,
            entry_frame=selection['entry_frame'],previous_bar_frame=selection['previous_bar_frame'],
            observed_downbeats_frames=tail_grid['downbeat_frames'][-13:],bed_bar_offsets_frames=offsets,
            end_fade_frames=min(round(.1*RATE),remaining))
        reference_handoff=None
        if review_policy=='reference_engineering':
            gain_review_kwargs=({} if generated_gain is None else
                {'original_bed':base,'generated_outro_gain':generated_gain})
            reference_handoff=load_reference(repo).review_outro(source,vocals,outro_bed,raw_source,tail_effect,RATE,
                entry_frame=selection['entry_frame'],previous_bar_frame=selection['previous_bar_frame'],
                observed_downbeats_frames=tail_grid['downbeat_frames'][-13:],bed_bar_offsets_frames=offsets,
                end_fade_frames=min(round(.1*RATE),remaining),**gain_review_kwargs)
            if isinstance(reference_handoff,dict):
                reference_handoff['incoming_grid']={key:tail_grid[key] for key in
                    ('status','source_sha256','beats_per_bar','meter_authority','professional_qualified')}
                if generated_gain is not None or labelled is not None:
                    save_json(root/'REFERENCE-HANDOFF.json',reference_handoff)
            if (not isinstance(reference_handoff,dict) or reference_handoff.get('accepted') is not True
                    or reference_handoff.get('status')!='passed_reference_engineering_contract'
                    or reference_handoff.get('policy')!='source_bound_observed_grid_handoff_v1_candidate'
                    or type(reference_handoff.get('policy_version')) is not int
                    or reference_handoff['policy_version']!=1
                    or reference_handoff.get('musical_acceptance') is not False
                    or reference_handoff.get('professional_qualified') is not False):
                if generated_gain is None and labelled is None:
                    save_json(root/'REFERENCE-HANDOFF.json',reference_handoff)
                raise ValueError('pre_master_reference_handoff_not_accepted')
    if selection['previous_bar_frame']<=cue_frame:
        raise ValueError('intro_and_outro_edit_regions_overlap')
    raw=np.concatenate((raw_intro[:len(base)],raw_source[cue_frame:]))
    # The automatic choice is restricted to an already-resolved raw intro.
    # Reference equality remains a separate required gate from the real meter.
    if (review_policy=='reference_engineering' and labelled is None
            and labelled_outro is None and generated_gain is None):
        import tempfile
        def finite_pass(report):
            return (type(report) is dict and report.get('status')=='passed_engineering_policy'
                and all(type(report.get(key)) in (int,float) and math.isfinite(report[key])
                    and abs(report[key])<=3. for key in ('momentary_delta_lu','short_term_delta_lu')))
        def scalar_measurement(report):
            if type(report) is not dict:
                return {'status':'invalid_report_type','momentary_delta_lu':None,'short_term_delta_lu':None}
            return {key:(value if type(value) is str or type(value) in (int,float)
                and math.isfinite(value) else None) for key in
                ('status','momentary_delta_lu','short_term_delta_lu','method','cue_seconds')
                for value in [report.get(key)]}
        automatic_outro_level={'policy':'automatic_generated_outro_minimum_tested_gain_v1',
            'status':'noteligible_intro_unresolved','selection_authority':'runner_full_raw_meter',
            'gain_grid_db':[step/2 for step in range(13)],'maximum_gain_db':6.,
            'minimum_passing_tested_gain':False,'selected_gain_db':None,'attempts':[],
            'source_body_gain_before_global':1.,'saved_vocal_gain_before_global':1.,
            'intro_bed_and_FX_modified':False,'one_final_uniform_master_required':True,
            'professional_qualified':False,'musical_acceptance':False,
            'limitations':['Minimum means first passing tested half-dB gain, not a continuous optimum.',
                'More generated-bed gain can reduce the entire saved track level under the one uniform master.',
                'M/S continuity and component preservation do not establish musical taste.']}
        with tempfile.TemporaryDirectory(prefix='outro-level-',dir=root) as scratch:
            trial_path=Path(scratch)/'full-raw.wav'
            sf.write(trial_path,raw,RATE,subtype='FLOAT')
            intro_meter=audit_intro_handoff(trial_path,len(base))
            automatic_outro_level['baseline_intro']=scalar_measurement(intro_meter)
            if finite_pass(intro_meter):
                entry_output=len(base)+selection['entry_frame']-cue_frame
                automatic_outro_level['outro_output_frame']=entry_output
                for step in range(13):
                    gain_db=step/2
                    candidate_raw=raw
                    candidate_source=raw_source
                    candidate_join=tail_join
                    candidate_reference=reference_handoff
                    if step:
                        spec={'policy':'generated_outro_copy_gain_v1','gain_db':gain_db}
                        candidate_bed=(base.astype(np.float64)*10**(gain_db/20)).astype(np.float32)
                        candidate_source,candidate_join=outro.assemble_outro(source,vocals,candidate_bed,tail_effect,RATE,
                            entry_frame=selection['entry_frame'],previous_bar_frame=selection['previous_bar_frame'],
                            observed_downbeats_frames=tail_grid['downbeat_frames'][-13:],bed_bar_offsets_frames=offsets,
                            end_fade_frames=min(round(.1*RATE),remaining))
                        candidate_reference=load_reference(repo).review_outro(source,vocals,candidate_bed,candidate_source,tail_effect,RATE,
                            entry_frame=selection['entry_frame'],previous_bar_frame=selection['previous_bar_frame'],
                            observed_downbeats_frames=tail_grid['downbeat_frames'][-13:],bed_bar_offsets_frames=offsets,
                            end_fade_frames=min(round(.1*RATE),remaining),original_bed=base,generated_outro_gain=spec)
                        if (type(candidate_reference) is not dict or candidate_reference.get('accepted') is not True
                                or candidate_reference.get('status')!='passed_reference_engineering_contract'
                                or candidate_reference.get('policy')!='source_bound_observed_grid_handoff_v1_candidate'
                                or type(candidate_reference.get('policy_version')) is not int
                                or candidate_reference['policy_version']!=1
                                or candidate_reference.get('musical_acceptance') is not False
                                or candidate_reference.get('professional_qualified') is not False):
                            automatic_outro_level['status']='failed_candidate_reference'
                            automatic_outro_level['attempts'].append({'gain_db':gain_db,
                                'reference_status':candidate_reference.get('status') if type(candidate_reference) is dict else 'invalid_reference',
                                'measurement':None})
                            save_json(root/'AUTOMATIC-OUTRO-REFERENCE-FAILURE.json',candidate_reference)
                            save_json(root/'AUTOMATIC-OUTRO-LEVEL.json',automatic_outro_level)
                            raise ValueError('pre_master_reference_handoff_not_accepted')
                        candidate_reference['incoming_grid']=reference_handoff['incoming_grid']
                        candidate_raw=np.concatenate((raw_intro[:len(base)],candidate_source[cue_frame:]))
                        unchanged_end=len(base)+selection['previous_bar_frame']-cue_frame
                        if not np.array_equal(candidate_raw[:unchanged_end],raw[:unchanged_end]):
                            raise ValueError('original_body_not_preserved_under_single_global_gain')
                        sf.write(trial_path,candidate_raw,RATE,subtype='FLOAT')
                    measured=audit_intro_handoff(trial_path,entry_output)
                    attempt={'gain_db':gain_db,'reference_status':candidate_reference['status'],
                        'raw_file_identity':identity(trial_path),'raw_PCM_sha256':hashlib.sha256(np.asarray(candidate_raw,dtype='<f4').tobytes()).hexdigest(),
                        'raw_frames':len(candidate_raw),'measurement':scalar_measurement(measured)}
                    automatic_outro_level['attempts'].append(attempt)
                    if (type(measured) is not dict
                            or measured.get('status') not in ('failed','passed_engineering_policy')
                            or any(type(measured.get(key)) not in (int,float)
                            or not math.isfinite(measured[key]) for key in ('momentary_delta_lu','short_term_delta_lu'))):
                        automatic_outro_level['status']='failed_measurement_unavailable'
                        save_json(root/'AUTOMATIC-OUTRO-LEVEL.json',automatic_outro_level)
                        raise ValueError('automatic_outro_raw_measurement_unavailable')
                    if finite_pass(measured):
                        raw=candidate_raw;raw_source=candidate_source;tail_join=candidate_join
                        reference_handoff=candidate_reference
                        automatic_outro_level.update(status='passed_zero_gain' if not step else 'passed_selected_gain',
                            selected_gain_db=gain_db,minimum_passing_tested_gain=True)
                        automatic_outro_selected=True
                        break
                if not automatic_outro_selected:
                    automatic_outro_level['status']='failed_no_passing_tested_gain'
                    save_json(root/'AUTOMATIC-OUTRO-LEVEL.json',automatic_outro_level)
                    raise ValueError('automatic_outro_no_passing_tested_gain')
        save_json(root/'REFERENCE-HANDOFF.json',reference_handoff)
        save_json(root/'AUTOMATIC-OUTRO-LEVEL.json',automatic_outro_level)
    if labelled is not None:
        labelled_module.check_unchanged(job['labelled_entry'],labelled)
    if labelled_outro is not None:
        if identity(Path(job['labelled_outro']['alignment']['path']))!=selection['alignment_identity']:
            raise ValueError('rhythm_file_identity_mismatch')
    sf.write(root/'unmastered.wav',raw,RATE,subtype='FLOAT')
    mastering=master_peak_copy(root/'unmastered.wav',root/'master',ceiling_dbfs=-3.,
        export_mp3=True,normalize_peak=True)
    export=root/'export'; export.mkdir()
    for key,name in (('wav_path','full.wav'),('mp3_path','full.mp3')):
        shutil.copyfile(mastering[key],export/name)
    saved,saved_rate=sf.read(export/'full.wav',dtype='float32',always_2d=True)
    gain=mastering['applied_gain_linear']
    body_end=selection.get('unchanged_source_prefix_end_frame',selection['previous_bar_frame'])
    expected=apply_uniform_output_gain(source[cue_frame:body_end],gain,allow_boost=True)
    actual=saved[len(base):len(base)+body_end-cue_frame]
    if saved_rate!=RATE or not np.array_equal(actual,expected):
        raise ValueError('original_body_not_preserved_under_single_global_gain')
    for role,path in paths.items():
        if identity(path)!=identities[role]:
            raise ValueError('input_changed_during_render')
    if outro_clock is not None:
        if (identity(outro_rhythm_path)!=outro_rhythm_identity
                or (rhythm_row and identity(rhythm_path)!=intro_rhythm_identity)):
            raise ValueError('rhythm_file_identity_mismatch')
    if labelled is not None:
        labelled_module.check_unchanged(job['labelled_entry'],labelled)
    if labelled_outro is not None:
        if identity(Path(job['labelled_outro']['alignment']['path']))!=selection['alignment_identity']:
            raise ValueError('rhythm_file_identity_mismatch')
    verify_reused_source(repo)
    outro_output_frame=len(base)+selection['entry_frame']-cue_frame
    handoffs={name:audit_intro_handoff(export/'full.wav',frame)
        for name,frame in (('intro',len(base)),('outro',outro_output_frame))}
    if short_opening and (handoffs['intro'].get('status')!='passed_engineering_policy'
            or any(type(handoffs['intro'].get(key)) not in (int,float)
                or not math.isfinite(handoffs['intro'][key]) or abs(handoffs['intro'][key])>3.
                for key in ('momentary_delta_lu','short_term_delta_lu'))):
        raise ValueError('short_opening_saved_handoff_failed')
    if review_policy=='legacy' and any(row['status']!='passed_engineering_policy' for row in handoffs.values()):
        raise ValueError('saved_handoff_exceeds_existing_3LU_policy')
    if automatic_outro_selected:
        saved_checks={}
        for name in ('full.wav','full.mp3'):
            saved_checks[name]={kind:audit_intro_handoff(export/name,frame)
                for kind,frame in (('intro',len(base)),('outro',outro_output_frame))}
            if any(not finite_pass(report) for report in saved_checks[name].values()):
                save_json(root/'AUTOMATIC-OUTRO-SAVED-FAILURE.json',
                    {format_name:{kind:scalar_measurement(report) for kind,report in checks.items()}
                        for format_name,checks in saved_checks.items()})
                raise ValueError('automatic_outro_saved_handoff_failed')
        automatic_outro_level['saved_handoffs']={format_name:{kind:scalar_measurement(report)
            for kind,report in checks.items()} for format_name,checks in saved_checks.items()}
        automatic_outro_level['fresh_WAV_MP3_both_joins_passed']=True
        save_json(root/'AUTOMATIC-OUTRO-SAVED.json',automatic_outro_level['saved_handoffs'])
    exports={}
    for name in ('full.wav','full.mp3'):
        path=export/name
        meter=loudness(path,sf.info(path).duration)
        if (type(meter.get('true_peak_dbfs')) not in (int,float)
                or not math.isfinite(meter['true_peak_dbfs']) or meter['true_peak_dbfs']>-3.):
            raise ValueError('saved_true_peak_ceiling_failed')
        exports[name]={**identity(path),'meter':meter}
    result={'schema':'playlist-saved-stems-intro-outro-v1','status':'rendered_engineering_candidate',
        'review_policy':review_policy,'reference_handoff':reference_handoff,
        'tail_policy':tail_policy,
        'handoff_measurement_role':('legacy_required_3LU_gate' if review_policy=='legacy' else
            'advisory_raw_M_S_statuses_reference_construction_required_before_master'),
        'inputs':identities,'source_frames':len(source),'sample_rate_hz':RATE,
        'output_frames':len(saved),'cue':cue,'donor':donor,'construction':construction,
        'effect':effect_info,'levels':levels,'junction':junction,'outro_selection':selection,
        'outro_join':tail_join,'outro_effect':tail_effect_info,'mastering':mastering,
        'handoffs':handoffs,'exports':exports,'original_body_verified_frames':len(expected),
        'single_uniform_gain_no_compression':True,'musical_acceptance':False,
        'professional_audio_review_passed':False,'vocal_absence_established':False,
        'limitations':['Rhythm and sustained-vocal cue are estimates, not calibrated music truth.',
            'Saved MVSEP stems may contain leakage; this adapter cannot certify absence.',
            'Technical gates and donor heuristics do not establish professional listening quality.',
            'Only native44100Hz stereo and consistent observed3,4or6beats/bar are admitted.',
            'Observed6beats/bar does not assert6/8; meter labels require independent verification.']}
    if automatic_outro_level is not None:
        result['automatic_outro_level']=automatic_outro_level
    if grid_policy=='local_observed':
        result['limitations'].append('Local policy qualifies selected observed runs only; whole-track meter consistency and independent musical phase are not established.')
        result['grid_policy']=grid_policy
        result['grid_selection']=grid['local_observed_evidence']
        result['grid_publication_identity']=identity(root/'GRID.json')
    if short_opening:
        result['short_opening_handoff']={'policy':'automatic_measured_short_opening_v1',
            'candidate_method':'bounded_production_prefix_review_with_in_bar_refinement',
            'fresh_saved_WAV_required':True,'saved_M_S_passed':True,
            'maximum_absolute_delta_lu':3.,'source_body_gain_before_global':1.,
            'inserted_gap_frames':0,'professional_qualified':False,
            'limitations':['Measured local loudness continuity does not establish musical taste.',
                'Full saved MP3 continuity needs its separate verification; no source body processing is added.']}
    if generated_gain is not None:
        result['generated_outro_gain']=reference_handoff['generated_outro_gain']
        result['limitations'].append('Optional generated-outro copy gain is explicit engineering control; it does not establish loudness matching, safe headroom before the final master, or musical acceptance.')
    if outro_clock is not None:
        result['outro_clock']=outro_clock
    if labelled_outro is not None:
        result['labelled_outro']=labelled_outro
        if 'vocal_release' in labelled_outro:
            result['original_vocals_unity_through_cut']=False
            result['verified_original_body_source_range_frames']=[cue_frame,body_end]
            result['limitations'].append('Explicit measured next-context vocal release edits only the declared final transition; source unity through the cut, physical tail truth, and stem-remix quality are not established.')
    if labelled is not None:
        result['labelled_entry']=labelled
        result['limitations'].append('Explicit labelled Verse1 entry uses estimated ASR and DBN clocks; the legacy RMS cue guard was not applied or asserted to pass.')
    save_json(export/'RESULT.json',result)
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--job',type=Path,required=True)
    parser.add_argument('--work-root',type=Path,required=True)
    parser.add_argument('--review-policy',choices=('legacy','reference_engineering'),default='legacy')
    parser.add_argument('--tail-policy',choices=('legacy','terminal_transition','terminal_candidates','ending_pulse','terminal_endpoint'),default='legacy')
    parser.add_argument('--grid-policy',choices=('global','local_observed'),default='global')
    args=parser.parse_args()
    try:
        grid_kwargs=({'grid_policy':args.grid_policy} if args.grid_policy!='global' else {})
        render_saved(json.loads(args.job.read_text(encoding='utf-8')),args.work_root,
            review_policy=args.review_policy,tail_policy=args.tail_policy,**grid_kwargs)
        print(json.dumps({'status':'rendered_engineering_candidate'}))
        return 0
    except Exception as error:
        # No exception text, arguments, locals or arbitrary filesystem paths
        # enter a receipt. Reasons additionally require a local literal origin.
        failure={'status':'failed','exception_type':type(error).__name__,
            **failure_details(error),'musical_acceptance':False}
        if args.work_root.is_dir() and not (args.work_root/'FAILED.json').exists():
            save_json(args.work_root/'FAILED.json',failure)
        print(json.dumps(failure))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
