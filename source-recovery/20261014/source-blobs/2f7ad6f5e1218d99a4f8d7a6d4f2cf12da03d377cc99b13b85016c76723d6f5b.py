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
        if len(items)!=2 or len(request['tracks'])!=2:
            raise ValueError('TEST descriptor requires exactly two original sources.')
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
                'phrase_bar_spans':[{'start_bar_index':0,'bar_count':8},{'start_bar_index':2,'bar_count':8}],
                'intro_status':'starts_with_known_vocal','coverage':[{'start_frame':0,'end_frame':source['frames'],'status':'independently_composed'}]}
            original_profile=publish(folder/f'control-{i}.json',value)
            # Preserve every original physical proof value in its JSON wire shape.
            # The saved window and its in-memory event must have one representation.
            profile=json.loads(encoded(original_profile))
            profiles.append({'source_reference':deepcopy(source),'bar_profile_reference':profile,
                'report_semantic_sha256':semantic,'native_bpm':item['bpm'],'beat_unit':'quarter_note','source_beat_frames':deepcopy(item['beats'])})
        return {'outgoing_profile':profiles[0],'incoming_profile':profiles[1],
            'entry_bar_index':2,'separation_reference':deepcopy(items[1]['separation_reference']),
            **{k:deepcopy(self.descriptor[k]) for k in ('qualification_policy_reference','clock_policy_reference','dj_policy_reference')}}


def adapter():
    from djai.automatic_analysis import LocalAdapters
    class Unavailable(LocalAdapters):
        purpose='subprocess_known_composition_TEST_only'
        def discover(self,branch):return None
    return Unavailable()


def validate_descriptor(row,paths):
    value,proof=read(row)
    if value.get('schema')!='intro-subprocess-owned-TEST-control-v1' or value.get('purpose')!='independently_composed_TEST_only':
        raise ValueError('No real observation may activate the TEST controller.')
    if value.get('optional_discovery')!='explicitly_unavailable_TEST_only' or len(value.get('items',[]))!=2:
        raise ValueError('Unsupported TEST observation scope.')
    if [i['source']['path'] for i in value['items']]!=paths:
        raise ValueError('TEST descriptor differs from uploaded order.')
    return value,proof
