"""Pure software ordering/allocator controls; no musical quality admission.

Tempo and admitted endpoints here are constructed arithmetic inputs, not model
predictions or independent calibration. No file decode/model/render occurs.
"""
from copy import deepcopy
from fractions import Fraction
from itertools import permutations
import pytest


def inputs(tmp_path,tempos):
    request={'tracks':[],'target_frames':150*44100};entries=[]
    for track_id,tempo in tempos:
        ref={'path':str(tmp_path/(track_id+'.wav')),'bytes':1,'sha256':('a' if track_id=='a' else 'b' if track_id=='b' else 'c')*64}
        pulses=[round(Fraction(i*60*44100,tempo)) for i in range(481)]
        native=pulses[-1]+44100
        request['tracks'].append({'track_id':track_id,**{'source_'+k:v for k,v in ref.items()}})
        entries.append({'track_id':track_id,'source_reference':ref,
            'canonical_source_reference':dict(ref,frames=native,sample_rate_hz=44100,channels=2),
            'native_source_frames':native,'native_bpm_rational':[tempo,1],
            'original_pulse_frames':pulses,'original_bar_pulse_indices':list(range(0,481,4)),
            'selected_bar_pulse_indices':list(range(0,33,4)), 'canonical_boundary_frames':pulses[0:33:4],
            'prepared_asset_reference':dict(ref,path=str(tmp_path/(track_id+'-entry.wav')),frames=pulses[32],sample_rate_hz=44100,channels=6),
            'estimated_beat_unit':'quarter_note','estimated_meter':[4,4]})
    return request,entries,{'path':str(tmp_path/'not-executed-backend'),'bytes':1,'sha256':'f'*64}


def test_shuffled_input_uses_every_original_once_with_same_source_incoming_intros(tmp_path):
    from djai.prepared_set.natural_program import build_natural_program
    for permutation in permutations([('a',90),('b',108),('c',99)]):
        request,entries,backend=inputs(tmp_path,permutation);before=deepcopy((request,entries))
        program=build_natural_program(request,entries,mix_bars=5,backend_reference=backend)
        assert program['status']=='planned_natural_program' and program['ordered_track_ids']==['a','c','b']
        assert (request,entries)==before
        by_id={e['track_id']:e for e in entries}
        originals=[e for e in program['prepared_events'] if e['asset_kind']=='original']
        copies=[e for e in program['prepared_events'] if e['asset_kind']=='generated_intro']
        assert [e['logical_track_id'] for e in originals]==['a','c','b']
        assert [e['logical_track_id'] for e in copies]==['c','b']
        for event in program['prepared_events']:
            entry=by_id[event['logical_track_id']]
            expected=entry['canonical_source_reference'] if event['asset_kind']=='original' else entry['prepared_asset_reference']
            assert event['source_reference']==expected
        for edge in program['transitions']:
            common=Fraction(*edge['common_bpm_rational'])
            for identity in ('outgoing_track_id','incoming_track_id'):
                assert abs(common/Fraction(*by_id[edge[identity]]['native_bpm_rational'])-1)<=Fraction(1,20)
            assert edge['incoming_intro_bars']==5 and len(edge['shared_bar_frames'])==6


def test_distant_gap_keeps_all_track_refusal_instead_of_omitting_one_source(tmp_path):
    from djai.prepared_set.natural_program import build_natural_program
    request,entries,backend=inputs(tmp_path,[('a',90),('b',130),('c',92)])
    result=build_natural_program(request,entries,mix_bars=5,backend_reference=backend)
    assert result['status']=='unsupported' and result['refuse_playable_output'] is True
    assert 'five-percent' in result['reason'] and 'prepared_events' not in result


def test_order_cannot_rebind_request_identity_to_other_selected_source(tmp_path):
    from djai.prepared_set.natural_order import tempo_order
    request,entries,_=inputs(tmp_path,[('a',90),('b',92)])
    entries[0]['source_reference']['sha256']='d'*64
    with pytest.raises(ValueError,match='substitute'):tempo_order(request,entries)


def test_equal_rational_tempos_have_stable_track_identity_tie_break(tmp_path):
    from djai.prepared_set.natural_order import tempo_order
    request,entries,_=inputs(tmp_path,[('c',90),('b',90),('a',90)])
    entries[0]['native_bpm_rational']=[270,3];entries[1]['native_bpm_rational']=[180,2]
    assert [row['track_id'] for row in tempo_order(request,entries)]==['a','b','c']


@pytest.mark.parametrize('ratio',[[True,1],[90,0]])
def test_nonexact_or_invalid_tempo_ratio_is_refused(tmp_path,ratio):
    from djai.prepared_set.natural_order import tempo_order
    request,entries,_=inputs(tmp_path,[('a',90),('b',92)]);entries[0]['native_bpm_rational']=ratio
    with pytest.raises(ValueError,match='Exact finite'):tempo_order(request,entries)
