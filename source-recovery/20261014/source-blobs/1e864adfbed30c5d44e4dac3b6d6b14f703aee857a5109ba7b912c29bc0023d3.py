"""Estimated demo clocks only; no TEST catalogue or production decision admission."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
import statistics

RATE = 44100


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def grid(track):
    beats, bars = track['beat_frames'], track['bar_beat_indices']
    if (not isinstance(beats, list) or len(beats) < 41
            or any(type(v) is not int or v < 0 or v > track['source_reference']['frames'] for v in beats)
            or any(a >= b for a, b in zip(beats, beats[1:]))
            or not isinstance(bars, list) or len(bars) < 9
            or any(type(v) is not int or v < 0 or v >= len(beats) for v in bars)
            or any(a >= b for a,b in zip(bars,bars[1:]))):
        raise ValueError('Demo requires actual increasing estimated beat and bar anchors.')
    bpm = track['native_bpm']
    if isinstance(bpm, bool) or not isinstance(bpm, (float, int)) or not math.isfinite(bpm) or not 40 <= bpm <= 240:
        raise ValueError('Invalid estimated native BPM.')
    return beats, bars, Fraction(str(bpm))


def supported_bars(bars,start,count):
    """Every actual local downbeat must agree; retain contrary anchors elsewhere."""
    end=start+4*count
    actual=[b for b in bars if start<=b<=end]
    return actual==list(range(start,end+1,4))


def stable_windows(track):
    beats, bars, _ = grid(track)
    result = []
    for index in bars:
        if index+32 >= len(beats) or not supported_bars(bars,index,8):
            continue
        positions = beats[index:index+33]
        spans = [b-a for a, b in zip(positions, positions[1:])]
        coefficient = statistics.pstdev(spans)/statistics.mean(spans)
        if coefficient <= .10:
            result.append({'first_beat_index': index, 'source_start_frame': positions[0],
                           'source_end_frame': positions[-1], 'source_beat_frames': positions,
                           'bar_beat_indices': list(range(0, 33, 4)), 'interval_cv': coefficient})
    if not result:
        raise ValueError('No estimated stable eight complete bars available.')
    return result


def ramp(beats, ratio0, ratio1, first):
    count = len(beats)-1
    cumulative = Fraction(0)
    result = [first]
    for i, (a, b) in enumerate(zip(beats, beats[1:])):
        ratio = ratio0+(ratio1-ratio0)*Fraction(2*i+1, 2*count)
        cumulative += Fraction(b-a)/ratio
        result.append(first+round(cumulative))
    return result


def build_plan(tracks, windows, *, ramp_function=ramp):
    """Incoming body begins source frame zero, independently of copied window."""
    if len(tracks) != 3 or len(windows) != 3 or len({t['track_id'] for t in tracks}) != 3:
        raise ValueError('This bounded demonstration requires three distinct original tracks.')
    grids = [grid(t) for t in tracks]
    commons = [(grids[i][2]+grids[i+1][2])/2 for i in range(2)]
    for i, common in enumerate(commons):
        if abs(float(grids[i][2]-grids[i+1][2])) > 6 or any(
                not Fraction(92,100) <= common/grids[j][2] <= Fraction(108,100) for j in (i,i+1)):
            raise ValueError('Adjacent estimated native tempos are too far apart for this demo.')
    events, edges, bodies = [], [], []
    first_shared = [round(Fraction(j*60*RATE)/grids[0][2]) for j in range(33)]
    first_pickup = grids[0][0][grids[0][1][0]]
    cursor = first_shared[-1]-first_pickup
    if cursor < 0:raise ValueError('First original pickup exceeds eight-bar intro capacity.')
    initial = {'outgoing_track_id':'__initial_silence__','incoming_track_id':tracks[0]['track_id'],
               'output_start_frame':0,'output_end_frame':first_shared[-1],'bars':8,
               'edge_kind':'initial_instrumental_entry_from_silence',
               'shared_planned_beat_frames':first_shared}
    handoffs=[]
    for i, (track, (beats, bars, bpm)) in enumerate(zip(tracks, grids)):
        points = [(0, cursor)]
        intro_end = first_shared[-1] if i==0 else edges[-1]['intro_output_end_frame']
        if i:
            ratio = commons[i-1]/bpm
            first_downbeat=bars[0]
            options=[b for b in bars if b+8<len(beats) and supported_bars(bars,b,2)]
            if not options:raise ValueError('Actual two complete local bars required for native-tempo return.')
            start_index=options[0]
            if beats[first_downbeat]:
                points.append((beats[first_downbeat],intro_end))
            if start_index!=first_downbeat:
                points.append((beats[start_index],cursor+round(Fraction(beats[start_index])/ratio)))
            return_start = points[-1][1]
            returned = beats[start_index:start_index+9]
            outputs = ramp_function(returned, ratio, Fraction(1), return_start)
            points += list(zip(returned[1:], outputs[1:]))
        if i < 2:
            cue = track['estimated_second_chorus_end_frame']
            if type(cue) is not int or not 0 < cue < track['source_reference']['frames']:
                raise ValueError('Automatic frozen second-chorus estimate unavailable.')
            eligible = [b for b in bars if beats[b] >= cue and b >= 8 and b+16 < len(beats)
                        and supported_bars(bars,b-8,6) and beats[b-8] > points[-1][0]]
            if not eligible:
                raise ValueError('Protected second chorus leaves no complete eight-bar exit and approach.')
            index = eligible[0]
            native_start = beats[index-8]
            points.append((native_start, points[-1][1]+native_start-points[-1][0]))
            approach = beats[index-8:index+1]
            outputs = ramp_function(approach, Fraction(1), commons[i]/bpm, points[-1][1])
            points += list(zip(approach[1:], outputs[1:]))
            transition_start = points[-1][1]
            shared = [transition_start+round(Fraction(j*60*RATE)/commons[i]) for j in range(33)]
            points += list(zip(beats[index+1:index+17], shared[1:17]))
            outgoing_end = shared[16]
            incoming_pickup = grids[i+1][0][grids[i+1][1][0]]
            pickup_duration = round(Fraction(incoming_pickup)/(commons[i]/grids[i+1][2]))
            cursor = shared[-1]-pickup_duration
            if cursor < outgoing_end:
                raise ValueError('Preserved incoming pickup begins before outgoing deck is gone.')
            edge = {'outgoing_track_id': track['track_id'], 'incoming_track_id': tracks[i+1]['track_id'],
                    'output_start_frame': transition_start, 'output_end_frame': outgoing_end,
                    'intro_output_end_frame':shared[-1], 'incoming_original_ingress_frame':cursor,
                    'bars': 4, 'estimated_common_bpm': float(commons[i]),
                    'protected_second_chorus_end_frame': cue,
                    'actual_selected_source_transition_start_frame': beats[index],
                    'cue_to_bar_delay_frames': beats[index]-cue,
                    'shared_planned_beat_frames': shared, 'semantic_status': track['cue_status']}
            edges.append(edge)
        else:
            cue = track['estimated_second_chorus_end_frame']
            eligible = [b for b in bars if beats[b] >= cue and b+16 < len(beats) and b+16 in bars
                        and supported_bars(bars,b,4) and beats[b] > points[-1][0]]
            if not eligible:
                raise ValueError('Protected final second chorus leaves no four-bar musical ending.')
            final_index = eligible[0]
            end = beats[final_index+16]
            ending_start = points[-1][1]+beats[final_index]-points[-1][0]
            points.append((end, points[-1][1]+end-points[-1][0]))
            cursor = points[-1][1]
            ending = {'outgoing_track_id':track['track_id'],'incoming_track_id':'__terminal_silence__',
                      'output_start_frame':ending_start,'output_end_frame':cursor,'bars':4,
                      'edge_kind':'final_four_bar_ending_after_protected_second_chorus',
                      'protected_second_chorus_end_frame':cue,
                      'actual_selected_source_transition_start_frame':beats[final_index],
                      'semantic_status':track['cue_status']}
        event = {'event_id': track['track_id']+'-original', 'logical_track_id': track['track_id'],
                 'role': 'original_body', 'asset_kind': 'original',
                 'asset_reference': deepcopy(track['source_reference']),
                 'original_source_reference': deepcopy(track['source_reference']),
                 'original_source_start_frame': 0, 'original_source_end_frame': points[-1][0],
                 'output_start_frame': points[0][1], 'output_end_frame': points[-1][1],
                 'source_to_output_keyframes': [{'source_frame': s, 'output_frame': o} for s,o in points],
                 'original_body_ingress': 'actual_canonical_source_frame_zero',
                 'tempo_mode': 'estimated_variable_return_native_approach_locked'}
        event['event_sha256'] = digest(event)
        bodies.append(event)
        handoffs.append({'logical_track_id':track['track_id'],'body_output_start_frame':points[0][1],
                         'intro_output_end_frame':intro_end,
                         'first_original_predicted_downbeat_source_frame':beats[bars[0]],
                         'first_original_predicted_downbeat_output_frame':intro_end,
                         'own_track_crossfade_start_frame':points[0][1],
                         'own_track_crossfade_end_frame':intro_end,
                         'status':'predicted_phase_join_preserving_original_pickup',
                         'executed_phase_verified':False})
    for i, (window, edge) in enumerate(zip(windows, [initial]+edges)):
        positions = window['source_beat_frames']
        event = {'event_id': tracks[i]['track_id']+'-instrumental-intro',
                 'logical_track_id': tracks[i]['track_id'], 'role': 'incoming_generated_intro',
                 'asset_kind': 'generated_intro', 'original_source_reference': deepcopy(tracks[i]['source_reference']),
                 'original_source_start_frame': positions[0], 'original_source_end_frame': positions[-1],
                 'output_start_frame': edge['output_start_frame'],
                 'output_end_frame':edge.get('intro_output_end_frame',edge['output_end_frame']),
                 'source_to_output_keyframes': [{'source_frame': s-positions[0], 'output_frame': o}
                    for s,o in zip(positions, edge['shared_planned_beat_frames'])],
                 'tempo_mode': 'estimated_common_locked', 'window_sha256': window['window_sha256']}
        event['event_sha256'] = digest(event)
        events += [event, bodies[i]]
    for event in events:
        points = event['source_to_output_keyframes']
        if any(a['source_frame'] >= b['source_frame'] or a['output_frame'] >= b['output_frame'] for a,b in zip(points,points[1:])):
            raise ValueError('Estimated demo clock does not strictly advance.')
        if any(not .8 <= (b['source_frame']-a['source_frame'])/(b['output_frame']-a['output_frame']) <= 1.25 for a,b in zip(points,points[1:])):
            raise ValueError('Actual estimated beat spacing requires excessive local tempo change.')
    return {'schema':'experimental-three-song-estimated-clock-v1', 'status':'planned_experimental_estimated_demo',
            'target_frames':cursor, 'sample_rate_hz':RATE, 'prepared_events':events,
            'transitions':[initial]+edges+[ending], 'inter_song_transitions':deepcopy(edges),
            'intro_body_handoffs':handoffs,
            'production_activation':False, 'retained_dependencies':[],
            'chorus_instruction_verified':False, 'meter_beat_phase_verified':False,
            'last_track_policy':'protected_estimated_second_chorus_then_four_bar_fade_to_silence',
            'limitations':['Second-chorus candidates, 4/4 meter and phase remain uncalibrated estimates.',
                           'Planned knots are not measured executed transient or phoneme alignment.']}
