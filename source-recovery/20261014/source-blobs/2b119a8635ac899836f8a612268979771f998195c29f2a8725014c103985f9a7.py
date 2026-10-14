"""Explicit owned-composition control; never a qualified real musical producer."""
from copy import deepcopy
from pathlib import Path
from .authority import read,reference,publish,encoded
import hashlib
import json


class Control:
    purpose='independently_composed_TEST_only'
    def __init__(self,descriptor):
        self.descriptor=descriptor
    def resolve(self,request,reports,folder):
        items=self.descriptor['items'];profiles=[]
        if len(items)!=2 or len(items)!=len(request['tracks']):
            raise ValueError('TEST descriptor must bind every original source.')
        for i,(item,track,report) in enumerate(zip(items,request['tracks'],reports)):
            source=item['source']
            if source['path']!=track['source_path'] or source['sha256']!=track['source_sha256'] or source['bytes']!=track['source_bytes']:
                raise ValueError('TEST descriptor source order differs.')
            semantic=hashlib.sha256(encoded(report)).hexdigest()
            value={'schema':'owned-bar-phrase-control-v1','purpose':'control_fixture_only',
                'policy_id':'owned-generated-intro-control-v1','source_sha256':source['sha256'],
                'report_semantic_sha256':semantic,'sample_rate_hz':44100,'source_frames':source['frames'],
                'beat_unit':'quarter_note','native_bpm':item['bpm'],'meter':{'numerator':4,'denominator':4},
                'source_beat_frames':item['beats'],'bar_beat_indices':list(range(0,len(item['beats']),4)),
                'phrase_bar_spans':[{'start_bar_index':k,'bar_count':8} for k in (0,2,4,8)],
                'intro_status':'qualified_existing_clean_TEST' if item.get('entry_kind')=='reuse_existing_clean_TEST' else 'starts_with_known_vocal',
                'clean_intro_evidence':deepcopy(item.get('clean_intro_evidence')),'coverage':[{'start_frame':0,'end_frame':source['frames'],'status':'independently_composed'}]}
            original_profile=publish(folder/f'control-{i}.json',value)
            # Preserve every original physical proof value in its JSON wire shape.
            # The saved window and its in-memory event must have one representation.
            profile=json.loads(encoded(original_profile))
            profiles.append({'source_reference':deepcopy(source),'bar_profile_reference':profile,
                'report_semantic_sha256':semantic,'native_bpm':item['bpm'],'beat_unit':'quarter_note','source_beat_frames':deepcopy(item['beats'])})
        return {'profiles':profiles,'vocal_tail_authority':deepcopy(self.descriptor.get('vocal_tail_authority')),
            'entry_bar_indices':[self.descriptor['mix_bars'] if item.get('entry_kind')=='reuse_existing_clean_TEST' else 2 for item in items],
            'entry_kinds':[item['entry_kind'] for item in items],
            'mix_bars':self.descriptor['mix_bars'],
            'separation_references':[deepcopy(item['separation_reference']) for item in items],
            **{k:deepcopy(self.descriptor[k]) for k in ('qualification_policy_reference','clock_policy_reference','dj_policy_reference')}}



def adapter():
    from djai.automatic_analysis import LocalAdapters
    class Unavailable(LocalAdapters):
        purpose='adjacent_set_TEST_optional_unavailable'
        def discover(self,branch):return None
    return Unavailable()


def validate_descriptor(row,paths):
    value,proof=read(row)
    if value.get('schema')!='adjacent-set-subprocess-owned-TEST-control-v1' or value.get('purpose')!='independently_composed_TEST_only':
        raise ValueError('No real observation may activate the TEST controller.')
    if value.get('optional_discovery')!='explicitly_unavailable_TEST_only' or len(value.get('items',[]))!=2:
        raise ValueError('Unsupported TEST observation scope.')
    if [i['source']['path'] for i in value['items']]!=paths:
        raise ValueError('TEST descriptor differs from uploaded order.')
    if type(value.get('mix_bars')) is not int or value['mix_bars'] not in (4,8):
        raise ValueError('Mixing window must be four or eight full TEST bars.')
    if any(i.get('entry_kind') not in ('generate_from_same_track_TEST','reuse_existing_clean_TEST') for i in value['items']):
        raise ValueError('Every source requires one explicit prepared-entry mode.')
    tail=value.get('vocal_tail_authority')
    if tail is not None:
        expected=[{k:item['source'][k] for k in ('path','bytes','sha256')} for item in value['items']]
        if (type(tail) is not dict or tail.get('schema')!='instrumental-entry-vocal-tail-observation-v1'
                or tail.get('purpose')!='TEST_policy_observation_only'
                or tail.get('status') not in ('known_no_effects_TEST_only','unknown')
                or tail.get('wet_effects_invoked') is not False or tail.get('unknown_must_refuse') is not True
                or tail.get('source_references')!=expected):
            raise ValueError('TEST vocal-tail observation differs from original uploaded sources or dry scope.')
    return value,proof
