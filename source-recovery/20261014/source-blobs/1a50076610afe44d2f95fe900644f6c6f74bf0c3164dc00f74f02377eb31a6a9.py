"""One continuous original occurrence per source, pair-local locked intro edges."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from ..reuse import load

BASE=load()
C=BASE['intro_contract'];T=BASE['tempo_clock'];V3=BASE['base_clock']
RATE=44100


def _ref(path):
    return {'path':str(path),'bytes':path.stat().st_size,'sha256':C._file_hash(path)}


def _unsupported(reason,inputs,proofs):
    C._verify(proofs)
    return {'schema':'adjacent-all-track-clock-v1','status':'unsupported','reason':reason,
        'all_uploaded_tracks_required':True,'input_track_ids':[r['track_id'] for r in inputs['tracks']],
        'production_activation':False,'retained_dependencies':deepcopy(proofs)}


def overlap_window(prepared,mix_bars):
    """Use a full-bar prefix of the retained eight-bar prepared entry.

    This smaller window is reconstructed from the original full window by the
    clock builder; it never mints an independent musical bar qualification.
    """
    C._window(prepared)
    if type(mix_bars) is not int or mix_bars not in (4,8) or prepared['bar_count']!=8:
        raise ValueError('Prepared8/mixing4or8 bar policy differs.')
    indices=prepared['bar_beat_indices'];count=indices[mix_bars]
    if count!=mix_bars*prepared['meter']['numerator']:
        raise ValueError('Mix window is not a complete original bar prefix.')
    value=deepcopy(prepared);value.pop('window_sha256')
    value.update(schema='prepared-entry-overlap-window-v1',prepared_entry_window_sha256=prepared['window_sha256'],
        bar_count=mix_bars,beat_count=count,source_end_frame=prepared['source_beat_frames'][count],
        source_beat_frames=prepared['source_beat_frames'][:count+1],bar_beat_indices=indices[:mix_bars+1])
    value['window_sha256']=C._digest(value)
    return value


def build_set_clock(input_reference):
    """Finite original-bar allocation; not an exhaustive artistic optimizer.

    Each source appears once as an original event. Its copied instrumental intro
    is a separately traced occurrence on the preceding transition's shared grid.
    """
    inputs,proof=C._read(input_reference);original=C._buffer(inputs)
    code=Path(__file__).resolve();proofs=[proof,C._proof(_ref(code))]
    if inputs.get('schema')!='adjacent-set-clock-inputs-v1' or inputs.get('purpose')!='independently_composed_TEST_only':
        raise ValueError('Only explicit composed TEST profiles can plan this inactive set.')
    rows=inputs.get('tracks');n=len(rows) if isinstance(rows,list) else 0
    if n!=2 or len({r['track_id'] for r in rows})!=n:
        raise ValueError('Every uploaded track ID must occur exactly once.')
    request,p=C._read(inputs['request_reference']);proofs.append(p)
    if (C._digest({k:v for k,v in request.items() if k!='request_sha256'})!=request['request_sha256']
            or [r['track_id'] for r in rows]!=[r['track_id'] for r in request['tracks']]
            or request['target_frames']!=inputs['target_frames']):
        raise ValueError('All-set normalized request/track membership changed.')
    from djai.contracts import validate_report
    from djai.automatic_analysis import verify_dependency_closure
    for row,track in zip(rows,request['tracks']):
        report,p=C._read(row['report_reference']);proofs.append(p);validate_report(report)
        profile=row['profile'];source=profile['source_reference']
        if (source['path']!=track['source_path'] or source['sha256']!=track['source_sha256']
                or source['bytes']!=track['source_bytes'] or report['source']['sha256']!=source['sha256']
                or C._digest(report)!=profile['report_semantic_sha256']):
            raise ValueError('Original full report/profile/source binding changed.')
        closure=row.get('automatic_closure')
        if closure is not None:
            verify_dependency_closure(closure)
            if closure['source_sha256']!=source['sha256']:raise ValueError('Original automatic closure source differs.')
            proofs.extend(C._proof(r) for r in closure['dependencies'])
    mix_bars=inputs.get('mix_bars')
    if type(mix_bars) is not int or mix_bars not in (4,8):raise ValueError('Mix requires four or eight original full bars.')
    target=C._integer(inputs['target_frames'],'original exact set target',1,1200*RATE)
    clock_policy,p=C._read(inputs['clock_policy_reference']);proofs.append(p)
    dj,p=C._read(inputs['dj_policy_reference']);proofs.append(p)
    if (p['sha256']!=V3.DJ_POLICY_SHA256 or inputs['clock_policy_reference']['sha256']!=T.CLOCK_POLICY_SHA256
            or clock_policy.get('purpose')!='control_fixture_only'
            or dj.get('maximum_common_adjustment_fraction')!={'numerator':1,'denominator':20}):
        raise ValueError('Original technical and nearby DJ policies changed.')
    bpms=[];beats=[];bars=[];profiles=[]
    for row in rows:
        profile=row['profile'];bpm,pulses,pp=T._clock_profile(profile);proofs+=pp
        value,p=C._read(profile['bar_profile_reference']);proofs.append(p)
        profiles.append(profile);bpms.append(bpm);beats.append(pulses)
        bars.append(V3._qualified_outgoing(value,pulses,0,0))
    if len({p['source_reference']['sha256'] for p in profiles})!=n:
        raise ValueError('Set requires distinct original source bytes, not repeated middle decks.')
    policy=inputs.get('ordering_policy')
    if policy=='input_order':order=list(range(n))
    elif policy=='ascending_native_bpm':order=sorted(range(n),key=lambda i:(bpms[i],i))
    else:raise ValueError('Unknown explicit set ordering policy.')
    windows=[];entries=[];return_counts=[];commons=[];options=[]
    for position,i in enumerate(order):
        row=rows[i]
        if position:
            window=row['intro_window']
            if window.get('status')!='test_only_eligible':return _unsupported('One original incoming eight-bar window is unqualified.',inputs,proofs)
            proofs+=C._window(window)
            if (window['status']!='test_only_eligible' or window['source_reference']!=profiles[i]['source_reference']
                    or window['report_semantic_sha256']!=profiles[i]['report_semantic_sha256']):
                raise ValueError('Full generated intro differs from the original incoming report/source.')
            entry,pp=V3._entry_window(profiles[i],row['entry_window'].get('start_bar_index'),minimum_return_beats=8)
            proofs+=pp
            if C._buffer(entry)!=C._buffer(row['entry_window']):raise ValueError('Original entry decision changed.')
            if entry['status']!='test_only_supported_entry':return _unsupported(entry['reason'],inputs,proofs)
            rc=next((j for j in entry['bar_beat_indices'] if j>=8),None)
            if rc is None:raise ValueError('Entry has no complete return bars.')
            windows.append(overlap_window(window,mix_bars));entries.append(entry);return_counts.append(rc)
        else:windows.append(None);entries.append(None);return_counts.append(0)
    for p,(i,j) in enumerate(zip(order,order[1:])):
        common=(bpms[i]+bpms[j])/2;commons.append(common)
        if any(abs(common/bpms[k]-1)>Fraction(1,20) for k in (i,j)):
            return _unsupported('Adjacent native tempos are too distant; all required intermediates must be supplied.',inputs,proofs)
        count=windows[p+1]['beat_count']
        # Middle tracks have at least one complete observed native bar after
        # their return. A zero-duration "body" is not presented as playback.
        end_return=0 if p==0 else entries[p]['source_start_beat_index']+return_counts[p]+entries[p]['meter']['numerator']
        eligible=[cue for cue in bars[i] if cue-4>=end_return and cue+count<len(beats[i]) and cue+count in bars[i]]
        if not eligible:return _unsupported('A middle original source cannot contain return, later approach and the complete incoming eight bars.',inputs,proofs)
        options.append(eligible)
    cursors=[0]*(n-1)

    def geometry():
        original_events=[];intro_events=[];transitions=[];output_begin=0;previous_common=None
        durations=[]
        for p,i in enumerate(order):
            source=profiles[i]['source_reference'];entry=entries[p]
            if p==0:
                ss=[0];oo=[0];return_end=0;source_return_end=0;first_source=0
                regions=[]
            else:
                rc=return_counts[p];rr=entry['source_beat_frames'][:rc+1]
                oo=T._ramp(rr,previous_common/bpms[i],Fraction(1),output_start=output_begin)
                ss=list(rr);return_end=oo[-1];source_return_end=ss[-1];first_source=ss[0]
                regions=[{'phase':'return','source_start_frame':first_source,'source_end_frame':source_return_end,
                    'output_start_frame':output_begin,'output_end_frame':return_end}]
            if p<n-1:
                cue=options[p][cursors[p]];count=windows[p+1]['beat_count'];approach_source=beats[i][cue-4:cue+1]
                approach_begin=return_end+approach_source[0]-source_return_end
                if approach_begin>oo[-1]:ss.append(approach_source[0]);oo.append(approach_begin)
                elif approach_source[0]!=ss[-1]:raise ValueError('Middle continuous source clock has a gap.')
                regions.append({'phase':'native_body','source_start_frame':source_return_end,'source_end_frame':approach_source[0],
                    'output_start_frame':return_end,'output_end_frame':approach_begin})
                approach=T._ramp(approach_source,Fraction(1),commons[p]/bpms[i],output_start=approach_begin)
                ss+=approach_source[1:];oo+=approach[1:]
                start=oo[-1];shared=[start+round(Fraction(k*60*RATE)/commons[p]) for k in range(count+1)]
                ss+=beats[i][cue+1:cue+count+1];oo+=shared[1:]
                regions.extend([{'phase':'approach','source_start_frame':approach_source[0],'source_end_frame':approach_source[-1],
                    'output_start_frame':approach_begin,'output_end_frame':start},
                    {'phase':'locked_exit','source_start_frame':approach_source[-1],'source_end_frame':ss[-1],
                    'output_start_frame':start,'output_end_frame':shared[-1]}])
                incoming=order[p+1];window=windows[p+1]
                copied=T._event('incoming_generated_intro','constant_locked',profiles[incoming],
                    [b-window['source_start_frame'] for b in window['source_beat_frames']],shared,window=window)
                copied.update(event_id=f'intro-{rows[incoming]["track_id"]}',logical_track_id=rows[incoming]['track_id'],
                    set_position=p+1,clock_inputs={'intro_bar_window':deepcopy(window),'prepared_entry_bar_window':deepcopy(rows[incoming]['intro_window'])})
                intro_events.append(copied)
                transitions.append({'index':p,'outgoing_track_id':rows[i]['track_id'],'incoming_track_id':rows[incoming]['track_id'],
                    'common_bpm':float(commons[p]),'output_start_frame':start,'output_end_frame':shared[-1],
                    'shared_beat_frames':shared,'incoming_intro_bars':mix_bars,'incoming_intro_beat_count':count,
                    'outgoing_source_bar_beat_index':cue,'outgoing_event_id':f'original-{rows[i]["track_id"]}',
                    'incoming_intro_event_id':copied['event_id']})
                output_end=shared[-1];next_begin=output_end
                previous_common=commons[p]
            else:
                # The actual requested final target determines only native tail;
                # it cannot shorten any copied intro, return or previous source.
                tail=target-return_end;last_source=source_return_end+max(0,tail)
                if tail>0:ss.append(last_source);oo.append(target)
                regions.append({'phase':'native_tail','source_start_frame':source_return_end,'source_end_frame':last_source,
                    'output_start_frame':return_end,'output_end_frame':target})
                output_end=target;next_begin=target
            event=T._event('original_track','continuous_return_native_approach_exit',profiles[i],ss,oo)
            event.update(event_id=f'original-{rows[i]["track_id"]}',logical_track_id=rows[i]['track_id'],
                set_position=p,phase_regions=regions,original_entry_window=deepcopy(entry),
                original_first_observed_beat_frame=beats[i][0],
                omitted_original_prefix={'source_start_frame':0,'source_end_frame':first_source,
                    'reason':'original native pickup preserved' if p==0 else 'explicit TEST phrase entry'},
                omitted_original_tail={'source_start_frame':ss[-1],'source_end_frame':source['frames']})
            original_events.append(event);durations.append(output_end-output_begin);output_begin=next_begin
        final=original_events[-1];last=order[-1]
        tail=target-final['phase_regions'][0]['output_end_frame']
        capacity=profiles[last]['source_reference']['frames']-final['phase_regions'][0]['source_end_frame']
        return original_events,intro_events,transitions,durations,tail,capacity

    while True:
        originals,intros,edges,durations,tail,capacity=geometry()
        if tail<0:return _unsupported('Exact duration cannot fit all complete eight-bar intros and original returns.',inputs,proofs)
        if tail<=capacity:break
        candidates=[]
        for p in range(n-1):
            if cursors[p]+1>=len(options[p]):continue
            # Re-evaluate quantized ramps rather than assume a nominal bar
            # increment has exactly the same integer duration at every cue.
            cursors[p]+=1
            trial_tail=geometry()[4]
            cursors[p]-=1
            if trial_tail>=0:candidates.append((durations[p],p))
        if not candidates:return _unsupported('All source capacities under the finite original-bar allocator cannot cover this exact duration.',inputs,proofs)
        cursors[min(candidates)[1]]+=1
    events=[]
    for p,event in enumerate(originals):
        if p:events.append(intros[p-1])
        events.append(event)
    for event in events:
        knots=event['source_to_output_keyframes']
        if (len(knots)<2 or any(a['source_frame']>=b['source_frame'] or a['output_frame']>=b['output_frame'] for a,b in zip(knots,knots[1:]))
                or any(not Fraction(4,5)<=Fraction(b['source_frame']-a['source_frame'],b['output_frame']-a['output_frame'])<=Fraction(5,4) for a,b in zip(knots,knots[1:]))):
            raise ValueError('Actual all-set quantized continuous clock exceeds the backend contract.')
        event['set_clock_input_reference']=deepcopy(input_reference);event['event_sha256']=C._digest(event)
    boundaries=sorted({0,target,*[r[k] for r in events for k in ('output_start_frame','output_end_frame')]})
    for lo,hi in zip(boundaries,boundaries[1:]):
        active=[r for r in events if r['output_start_frame']<=lo and r['output_end_frame']>=hi]
        if not 1<=len(active)<=2 or len({r['logical_track_id'] for r in active})!=len(active):
            raise ValueError('All-set clock has a gap, duplicate middle deck or three simultaneous tracks.')
    for p,i in enumerate(order):
        value,proof=C._read(profiles[i]['bar_profile_reference']);proofs.append(proof)
        ev=originals[p];V3._qualified_outgoing(value,beats[i],ev['original_source_start_frame'],ev['original_source_end_frame'])
    if C._buffer(inputs)!=original:raise ValueError('Original all-set inputs changed.')
    C._verify(proofs)
    return {'schema':'adjacent-all-track-clock-v1','status':'planned_TEST_set','qualification':'independently_composed_TEST_only',
        'target_frames':target,'sample_rate_hz':RATE,'input_track_ids':[r['track_id'] for r in rows],
        'ordered_track_ids':[rows[i]['track_id'] for i in order],'ordering_policy':policy,
        'transitions':edges,'prepared_events':events,'clock_input_reference':deepcopy(input_reference),
        'allocation_policy':'earliest_original_bar_then_shortest_original_occurrence_bar_advance_v1',
        'all_uploaded_tracks_required':True,'maximum_simultaneous_tracks':2,'production_activation':False,
        'retained_dependencies':deepcopy(proofs),
        'limitations':['No automatic meter/phrase/entry or natural stem qualification.',
            'Finite declared allocator can refuse a set that another arrangement might admit.',
            'Planned beat and word maps do not establish executed phoneme accuracy.']}


def event_authority(event):
    if C._digest({k:v for k,v in event.items() if k!='event_sha256'})!=event.get('event_sha256'):
        raise ValueError('All-set event seal changed.')
    clock=build_set_clock(deepcopy(event['set_clock_input_reference']))
    matches=[e for e in clock.get('prepared_events',[]) if e['event_id']==event.get('event_id')]
    if len(matches)!=1 or C._buffer(matches[0])!=C._buffer(event):
        raise ValueError('Prepared occurrence is not the original all-required-track decision.')
    return deepcopy(clock['retained_dependencies'])
