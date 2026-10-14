"""Finite natural full-set allocator using the existing rational ramp integral.

Inputs are source-owned selected method observations after application admission;
this arithmetic does not qualify their meter, unit, words or accompaniment.
"""
from copy import deepcopy
from fractions import Fraction
from . import intro_contract as C
from .tempo_clock import _ramp

RATE=44100


def _event(track,source,kind,ss,oo,regions):
    value={'event_id':('original-' if kind=='original' else 'intro-')+track,
        'logical_track_id':track,'asset_kind':kind,'source_reference':deepcopy(source),
        'asset_reference':deepcopy(source),'output_start_frame':oo[0],'output_end_frame':oo[-1],
        'source_to_output_keyframes':[{'source_frame':s,'output_frame':o} for s,o in zip(ss,oo)],
        'full_output_support_frames':[oo[0],oo[-1]],'wet_effect_nodes':[],
        'phase_regions':regions}
    value['event_sha256']=C._digest(value)
    return value


def build_natural_program(request,entries,*,mix_bars,backend_reference):
    original=C._buffer([request,entries,backend_reference]); original_entries=entries; n=len(entries)
    if type(mix_bars) is not int or not 4<=mix_bars<=8 or not 2<=n<=20:
        raise ValueError('Complete four-through-eight bars and all uploaded tracks required.')
    from .natural_order import tempo_order
    entries=tempo_order(request,entries)
    ids=[entry['track_id'] for entry in entries]
    target=C._integer(request['target_frames'],'target frames',1,1200*RATE)
    beats=[]; bars=[]; bpm=[]; windows=[]; returns=[]
    for entry in entries:
        pulses=entry['original_pulse_frames']; bar_indices=entry['original_bar_pulse_indices']
        if (type(pulses) is not list or len(pulses)<9 or len(pulses)>16000
                or any(type(v) is not int or v<0 or v>entry['native_source_frames'] for v in pulses)
                or any(a>=b for a,b in zip(pulses,pulses[1:]))
                or type(bar_indices) is not list or len(bar_indices)<9
                or any(type(v) is not int or not 0<=v<len(pulses) for v in bar_indices)
                or any(a>=b for a,b in zip(bar_indices,bar_indices[1:]))):
            raise ValueError('Natural pulse/bar observations are incomplete or nonmonotonic.')
        prepared=entry['selected_bar_pulse_indices']
        if (len(prepared)!=9 or any(v not in bar_indices for v in prepared)
                or [pulses[v] for v in prepared]!=entry['canonical_boundary_frames']):
            raise ValueError('Prepared eight bars do not retain the original method endpoints.')
        if (entry.get('estimated_meter')!=[4,4] or any(b-a!=4 for a,b in zip(prepared,prepared[1:]))):
            raise ValueError('This incremental natural program needs calibrated quarter-note four-four bars.')
        unit=entry['estimated_beat_unit']
        if unit!='quarter_note': raise ValueError('This incremental clock supports calibrated quarter-note units only.')
        ratio=entry['native_bpm_rational']
        if type(ratio) is not list or len(ratio)!=2 or any(type(v) is not int or v<=0 for v in ratio):
            raise ValueError('Exact estimated native tempo rational required.')
        native=Fraction(*ratio)
        if not 30<=native<=400: raise ValueError('Natural tempo outside existing backend range.')
        start=prepared[0]; count=prepared[mix_bars]-start
        windows.append(pulses[start:start+count+1]); bpm.append(native);beats.append(pulses);bars.append(bar_indices)
        # Return ends at the first complete predicted bar containing >=8 pulses.
        end=next((v for v in bar_indices if v-start>=8),None)
        if end is None: raise ValueError('Natural original lacks a complete return window.')
        returns.append((start,end))
    common=[(a+b)/2 for a,b in zip(bpm,bpm[1:])]
    if any(abs(c/bpm[k]-1)>Fraction(1,20) for i,c in enumerate(common) for k in (i,i+1)):
        return {'status':'unsupported','refuse_playable_output':True,'reason':'Adjacent estimated native tempos exceed the existing five-percent clock policy.'}
    options=[]
    for i in range(n-1):
        count=len(windows[i+1])-1
        after=0 if i==0 else next((v for v in bars[i] if v>returns[i][1]),len(beats[i]))
        cues=[v for v in bars[i] if v-4>=after and v+count<len(beats[i]) and all(v+4*k in bars[i] for k in range(mix_bars+1))]
        if not cues: return {'status':'unsupported','refuse_playable_output':True,'reason':'Original return/body/approach/full adjacent bars cannot fit.'}
        options.append(cues)
    cursors=[0]*(n-1)
    def geometry():
        originals=[]; intros=[]; transitions=[]; begin=0; durations=[]
        for i,entry in enumerate(entries):
            if i==0: ss=[0];oo=[0];end_return=0;source_return=0;regions=[]
            else:
                start,end=returns[i];ss=beats[i][start:end+1]
                oo=_ramp(ss,common[i-1]/bpm[i],Fraction(1),output_start=begin)
                end_return=oo[-1];source_return=ss[-1]
                regions=[{'phase':'return','source_start_frame':ss[0],'source_end_frame':ss[-1],
                          'output_start_frame':oo[0],'output_end_frame':oo[-1]}]
            if i<n-1:
                cue=options[i][cursors[i]];count=len(windows[i+1])-1
                approach_source=beats[i][cue-4:cue+1]
                approach_begin=end_return+approach_source[0]-source_return
                if approach_begin>oo[-1]:ss.append(approach_source[0]);oo.append(approach_begin)
                elif approach_source[0]!=ss[-1]:raise ValueError('Natural continuous source clock has a gap.')
                approach=_ramp(approach_source,Fraction(1),common[i]/bpm[i],output_start=approach_begin)
                ss+=approach_source[1:];oo+=approach[1:]
                shared=[oo[-1]+round(Fraction(k*60*RATE)/common[i]) for k in range(count+1)]
                ss+=beats[i][cue+1:cue+count+1];oo+=shared[1:]
                incoming=entries[i+1];win=windows[i+1]
                intro=_event(ids[i+1],incoming['prepared_asset_reference'],'generated_intro',
                    [v-win[0] for v in win],shared,[])
                intros.append(intro)
                bar_offsets=[v-incoming['selected_bar_pulse_indices'][0] for v in incoming['selected_bar_pulse_indices'][:mix_bars+1]]
                transitions.append({'outgoing_track_id':ids[i],'incoming_track_id':ids[i+1],
                    'outgoing_event_id':'original-'+ids[i],'incoming_intro_event_id':intro['event_id'],
                    'output_start_frame':shared[0],'output_end_frame':shared[-1],
                    'incoming_intro_bars':mix_bars,'outgoing_source_bar_frames':[beats[i][cue+4*k] for k in range(mix_bars+1)],'shared_bar_frames':[shared[v] for v in bar_offsets],
                    'shared_beat_frames':shared,'common_bpm_rational':[common[i].numerator,common[i].denominator]})
                begin=shared[-1]
            else:
                tail=target-end_return;last_source=source_return+max(0,tail)
                if tail>0:ss.append(last_source);oo.append(target)
                begin=target
            original_event=_event(ids[i],entry['canonical_source_reference'],'original',ss,oo,regions)
            originals.append(original_event);durations.append(oo[-1]-oo[0])
        tail=target-end_return;capacity=entries[-1]['native_source_frames']-source_return
        return originals,intros,transitions,durations,tail,capacity
    while True:
        originals,intros,transitions,durations,tail,capacity=geometry()
        if tail<0:return {'status':'unsupported','refuse_playable_output':True,'reason':'Exact duration cannot fit every full intro and original return.'}
        if tail<=capacity:break
        eligible=[]
        for i in range(n-1):
            if cursors[i]+1>=len(options[i]):continue
            cursors[i]+=1;trial=geometry()[4];cursors[i]-=1
            if trial>=0:eligible.append((durations[i],i))
        if not eligible:return {'status':'unsupported','refuse_playable_output':True,'reason':'Finite original-bar capacity cannot cover requested duration.'}
        cursors[min(eligible)[1]]+=1
    events=[]
    for i,event in enumerate(originals):
        if i:events.append(intros[i-1])
        events.append(event)
    if C._buffer([request,original_entries,backend_reference])!=original:raise ValueError('Original natural program inputs changed.')
    return {'schema':'natural-exact-set-program-v1','status':'planned_natural_program',
        'sample_rate_hz':RATE,'target_frames':target,'ordered_track_ids':ids,'wet_effect_nodes':[],
        'prepared_events':events,'transitions':transitions,'backend_reference':deepcopy(backend_reference),
        'allocation_policy':'earliest_original_bar_then_shortest_occurrence_bar_advance_v1',
        'ordering_policy':'ascending_exact_native_tempo_then_track_identity_v1',
        'estimated_quality_not_guaranteed_truth':True}
