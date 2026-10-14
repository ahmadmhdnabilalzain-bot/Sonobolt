"""Explicit source-bound composed TEST fixture for two fixed private roots only.

This file is not a production module proposal. It supplies controlled music
evidence in a real worker without replacing controller/process/analysis code.
"""
from copy import deepcopy
import json
import os
from pathlib import Path

from .audio import ROOT
from .prepared_set import authority as a

CANONICAL=Path('/workspaces/djai-engine')
ALLOWED_ROOTS=(Path('/tmp/djai-connected-prepared-red-6b3efb4584e545718a54f1e459381607'),
               Path('/tmp/djai-connected-prepared-green-bec4d7d8c9f24839bf6cb51b622b0991'))
RATE=44100
POLICIES={
    'qualification':('development/generated-intro-audio-tests/qualification-policy.json',538,'1eeaa5c6c9db63fd2715ecd6984abbe5a34aac10dd302ccd991e8e6a1f96c9b3'),
    'clock':('development/generated-intro-audio-tests/clock-policy.json',552,'736d6c3762308fc2445158473aba22063e2126de1f8192c02a8a37583b6462cf'),
    'dj':('development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json',662,'4e74f9343e91cd523a83adc269012c5dabece4ab343f6215e9753b6b62aebe6b')}
_BOUND=None


def capture(paths):
    if ROOT not in ALLOWED_ROOTS:
        raise ValueError('Composed control is confined to the two fixed private roots.')
    descriptor,proof=a.read(a.reference(ROOT/'CONTROL.json'))
    if (descriptor.get('schema')!='private-connected-prepared-control-v1'
            or descriptor.get('purpose')!='independently_composed_TEST_only'
            or descriptor.get('natural_acceptance') is not False
            or descriptor.get('canonical_activation') is not False
            or descriptor.get('mix_bars')!=8 or descriptor.get('duration_seconds')!=75
            or descriptor.get('ordering_policy')!='input_order'
            or descriptor.get('tail')!='known_no_effects_TEST_only'):
        raise ValueError('Only the prospective finite composed TEST descriptor is admitted.')
    rows=descriptor['rows']
    expected=[str(ROOT/'control-inputs'/f'track-{i}.wav') for i in range(3)]
    if paths!=expected or [row['source']['path'] for row in rows]!=expected:
        raise ValueError('The original three controlled uploads changed order or scope.')
    proofs=[proof]
    for row in rows:
        source=row['source'];proofs.append(a.prove(source))
        separation,separation_proof=a.read(row['separation_reference']);proofs.append(separation_proof)
        if (separation['source']!=source['path'] or separation['source_sha256']!=source['sha256']
                or separation['producer']!={'kind':'owned_aligned_test_stems','policy_id':'owned-generated-intro-control-v1'}
                or len(row['beats'])!=65 or row['beats'][-1]!=source['frames']
                or [stem['name'] for stem in separation['stems']]!=['bass','other','vocals','drums']):
            raise ValueError('Controlled composition/source association differs.')
        for stem in separation['stems']:
            if Path(stem['path']).parent!=ROOT/'control-inputs':raise ValueError('Controlled stem escaped its original input directory.')
            proofs.append(a.prove(stem))
    for key,(path,size,digest) in POLICIES.items():
        reference=descriptor['policy_references'][key]
        if reference!={'path':str(CANONICAL/path),'bytes':size,'sha256':digest}:
            raise ValueError('Controlled policy differs from its reviewed original.')
        proofs.append(a.prove(reference))
    backend=descriptor['backend_reference']
    if (backend['path']!='/usr/bin/rubberband' or backend['version']!='3.1.2'
            or backend['capability']!='rubberband_offline_timemap'
            or backend['version_output_sha256']!='905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80'
            or backend['help_output_sha256']!='af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'):
        raise ValueError('Controlled backend identity differs.')
    proofs.append(a.prove(backend));a.verify(proofs)
    return {'schema':'private-prepared-original-control-authority-v1',
        'purpose':'independently_composed_TEST_only','descriptor':descriptor,'originals':proofs,
        'paths':expected,'natural_acceptance':False,'canonical_activation':False}


def verify(original):
    current=capture(original['paths'])
    if a.encoded(current)!=a.encoded(original):
        raise ValueError('Original composed control authority changed; no recapture is admitted.')
    a.verify(original['originals'])


def bind_worker(launch,context):
    global _BOUND
    if _BOUND is not None:raise ValueError('Composed authority was already bound in this worker.')
    original=launch['private_prepared_control'];verify(original)
    if original['paths']!=launch['paths'] or os.getppid()!=launch['execution']['supervisor_pid']:
        raise ValueError('Actual child parent or original control uploads differ.')
    if context._launch[2]!=launch:raise ValueError('Controlled worker did not receive the original typed launch.')
    context.guard();context.verify_dependencies();verify(original)
    _BOUND=(deepcopy(original),a.encoded(original),context)


class _FixtureReferences:
    def __init__(self,descriptor):self.descriptor=descriptor
    def ref(self,path):
        rows=list(self.descriptor['policy_references'].values())+[self.descriptor['backend_reference']]
        selected=[row for row in rows if row['path']==str(path)]
        if len(selected)!=1:raise ValueError('Undeclared controlled policy/backend reference.')
        row=selected[0];a.prove(row)
        return {k:row[k] for k in ('path','bytes','sha256')}


def observe(request,reports,folder):
    from . import prepared_set
    if _BOUND is None:raise ValueError('Private observation requires the actual worker launch authority.')
    original,encoded,context=_BOUND
    if a.encoded(original)!=encoded:raise ValueError('Worker control buffer changed.')
    verify(original);context.guard();context.verify_dependencies()
    descriptor=original['descriptor']
    if ([t['source_path'] for t in request['tracks']]!=original['paths']
            or request['target_frames']!=3307500 or request['instructions']['text']):
        raise ValueError('Controlled observer request differs from its original source grant.')
    result=controlled_observation(prepared_set,_FixtureReferences(descriptor),descriptor['rows'],request,reports,folder,
        bars=descriptor['mix_bars'],ordering=descriptor['ordering_policy'],tail=descriptor['tail'])
    verify(original);context.verify_dependencies()
    return result

def controlled_observation(prepared,f,items,request,reports,folder,*,bars,ordering,tail):
    profiles=[]
    for i,(item,track,report) in enumerate(zip(items,request['tracks'],reports)):
        source=item['source'];assert source['sha256']==track['source_sha256']
        semantic=prepared.C._digest(report)
        value={'schema':'owned-bar-phrase-control-v1','purpose':'control_fixture_only',
            'policy_id':'owned-generated-intro-control-v1','source_sha256':source['sha256'],
            'report_semantic_sha256':semantic,'sample_rate_hz':RATE,'source_frames':source['frames'],
            'beat_unit':'quarter_note','native_bpm':item['bpm'],'meter':{'numerator':4,'denominator':4},
            'source_beat_frames':item['beats'],'bar_beat_indices':list(range(0,len(item['beats']),4)),
            'phrase_bar_spans':[{'start_bar_index':0,'bar_count':8},{'start_bar_index':2,'bar_count':8}],
            'intro_status':'starts_with_known_vocal','coverage':[{'start_frame':0,'end_frame':source['frames'],'status':'independently_composed'}]}
        proof=prepared.a.publish(folder/f'control-{i}.json',value)
        profiles.append({'source_reference':deepcopy(source),'bar_profile_reference':json.loads(prepared.C._buffer(proof)),
            'report_semantic_sha256':semantic,'native_bpm':item['bpm'],'beat_unit':'quarter_note','source_beat_frames':deepcopy(item['beats'])})
    return {'purpose':'independently_composed_TEST_only','profiles':profiles,'entry_bar_indices':[2]*3,
        'entry_kinds':['generate_from_same_track_TEST']*3,'separation_references':[deepcopy(x['separation_reference']) for x in items],
        'mix_bars':bars,'ordering_policy':ordering,
        'vocal_tail_authority':{'schema':'instrumental-entry-vocal-tail-observation-v1','purpose':'TEST_policy_observation_only',
            'status':tail,'source_references':[{k:r['source'][k] for k in ('path','bytes','sha256')} for r in items],
            'wet_effects_invoked':False,'unknown_must_refuse':True},
        'qualification_policy_reference':f.ref(CANONICAL/'development/generated-intro-audio-tests/qualification-policy.json'),
        'clock_policy_reference':f.ref(CANONICAL/'development/generated-intro-audio-tests/clock-policy.json'),
        'dj_policy_reference':f.ref(CANONICAL/'development/generated-intro-tempo-candidate/next-policy/DJ-ADJACENCY-POLICY.json'),
        'backend_reference':{**f.ref('/usr/bin/rubberband'),'version':'3.1.2','capability':'rubberband_offline_timemap',
            'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
            'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'}}


def require_test_result_scope(result, original):
    """Only a launch-bound composed TEST may use the private success status."""
    if (ROOT not in ALLOWED_ROOTS or not isinstance(original,dict)
            or original.get('schema')!='private-prepared-original-control-authority-v1'
            or original.get('purpose')!='independently_composed_TEST_only'
            or original.get('natural_acceptance') is not False
            or original.get('canonical_activation') is not False
            or result.get('status')!='complete_TEST_set'
            or result.get('qualification')!='independently_composed_TEST_only'
            or result.get('production_activation') is not False):
        raise ValueError('Unqualified private TEST result cannot be successful.')


def verify_test_receipt(receipt, original):
    """Reprove the same parent-admitted owners; never replace them with new ones."""
    from .prepared_set import intro_contract as C
    from .prepared_set.component_deck import _receipt_proof
    verify(original)
    a.verify(receipt['proofs'])
    for row in receipt['component_proofs']:
        current=_receipt_proof(Path(row['path'])) if row['bytes']==0 else C._proof(row)
        if C._buffer(current['physical'])!=C._buffer(row['physical']):
            raise ValueError('Original TEST renderer dependency owner changed.')


def completed_test_receipt(result, original, folder, paths, duration, instructions, context_authorities, previous=None):
    """Validate the private prepared contract without relaxing ordinary complete."""
    import hashlib
    import soundfile as sf
    from .prepared_set import intro_contract as C, set_clock, word_clock
    from .prepared_set.decision_authority import unique_original_proofs
    require_test_result_scope(result,original);verify(original)
    semantic=a.encoded(result)
    if previous is not None:
        if previous['semantic']!=semantic:raise ValueError('Original TEST core receipt changed.')
        verify_test_receipt(previous,original)
        return previous
    folder=Path(folder);prepared_folder=folder/'prepared-entry';proofs=[];components=[]
    permitted={row['path'] for row in original['originals']}|{str(path) for path in context_authorities}
    def allowed(path):
        path=Path(path)
        if not (path.is_relative_to(folder) or path.is_relative_to(ROOT/'src/djai') or str(path) in permitted):
            raise ValueError('Private TEST dependency escaped its source grant.')
    def bind(row,*,expected=None):
        allowed(row['path'])
        if expected is not None and Path(row['path'])!=expected:raise ValueError('Private TEST publication path differs.')
        value,proof=a.read(row);proofs.append(proof);return value
    request=bind(a.reference(Path(result['request_path'])),expected=folder/'request.json')
    digest=request['request_sha256'];payload={k:v for k,v in request.items() if k!='request_sha256'}
    target=round(duration*44100)
    if (hashlib.sha256(a.encoded(payload)).hexdigest()!=digest or request.get('request_schema_version')!='1.0'
            or request.get('sample_rate_hz')!=44100 or request.get('target_frames')!=target
            or request.get('requested_duration_seconds')!=duration or request.get('render_duration_seconds')!=target/44100
            or request.get('all_uploaded_tracks_required') is not True
            or [t['source_path'] for t in request['tracks']]!=paths
            or paths!=original['paths'] or request['instructions']['text']!=(instructions or '')):
        raise ValueError('Private TEST result changed the original customer request.')
    from .mix_instructions import parse_mix_instructions
    if result.get('instructions')!=parse_mix_instructions(instructions or '') or instructions:
        raise ValueError('Private TEST result cannot resolve caller instructions.')
    rows=original['descriptor']['rows']
    for i,(track,row) in enumerate(zip(request['tracks'],rows)):
        if (track['upload_index']!=i or track['source_sha256']!=row['source']['sha256']
                or track['source_bytes']!=row['source']['bytes']):raise ValueError('Private TEST source/order differs.')
    if len(request['tracks'])!=len(rows):raise ValueError('Private TEST omitted an upload.')
    prepared=result['prepared_entry_policy']
    expected=deepcopy(prepared);reference=expected.pop('manifest_reference')
    if bind(reference,expected=prepared_folder/'result.json')!=expected:
        raise ValueError('Private TEST prepared manifest differs from the core receipt.')
    count=len(paths)
    if (prepared.get('status')!='complete_TEST_set' or prepared.get('qualification')!='independently_composed_TEST_only'
            or prepared.get('production_activation') is not False or prepared.get('accepted_instrumental_entry_policy') is not False
            or prepared.get('all_uploaded_tracks_required') is not True
            or prepared.get('completed_analyses')!=count or result.get('completed_analyses')!=count
            or len(result['automatic_analysis'])!=count or len(prepared['map_references'])!=count
            or prepared['automatic_closures']!=[r['closure'] for r in result['automatic_analysis']]
            or [r['path'] for r in prepared['map_references']]!=result['map_paths']):
        raise ValueError('Private TEST all-source analysis/qualification association differs.')
    reports=[bind(row,expected=folder/'maps'/(request['tracks'][i]['track_id']+'.json'))
             for i,row in enumerate(prepared['map_references'])]
    clock=bind(prepared['planning_reference'],expected=prepared_folder/'clock.json')
    inputs=bind(clock['clock_input_reference'],expected=prepared_folder/'clock-inputs.json')
    def confined(value):
        if isinstance(value,dict):
            if {'path','bytes','sha256'}<=value.keys():allowed(value['path'])
            for child in value.values():confined(child)
        elif isinstance(value,list):
            for child in value:confined(child)
    confined(inputs)
    decision=set_clock.build_set_clock(deepcopy(clock['clock_input_reference']))
    if C._buffer(decision)!=C._buffer(clock) or clock.get('status')!='planned_TEST_set':
        raise ValueError('Private TEST clock differs from the original source decision.')
    components.extend(clock['retained_dependencies'])
    entries=prepared['prepared_entry_references']
    if len(entries)!=count or {e['track_id'] for e in entries}!={t['track_id'] for t in request['tracks']}:
        raise ValueError('Private TEST prepared entry membership differs.')
    for entry in entries:
        if entry['prepared_bar_count']!=original['descriptor']['mix_bars'] or entry['audible_occurrence_added'] is not False:
            raise ValueError('Private TEST prepared bars or occurrence count differs.')
        rows=entry['preparation_authorities'];components.extend(rows)
        packed=bind(entry['component_manifest_reference'])
        if packed['retained_dependencies']!=rows[:-1]:raise ValueError('Private TEST prepared component association differs.')
    words=bind(prepared['word_observation_reference'],expected=prepared_folder/'word-clock.json')
    protected=words['test_protected_intervals']
    if protected!={}:raise ValueError('Private TEST cannot invent protected intervals.')
    observed=word_clock.observe(request,reports,clock,protected)
    if C._buffer(words)!=C._buffer(observed):raise ValueError('Private TEST word observation differs.')
    word_clock.require_safe(observed)
    tail=bind(prepared['vocal_tail_decision_reference'],expected=prepared_folder/'vocal-tail-decision.json')
    if (tail.get('schema')!='prepared-entry-vocal-tail-decision-v1' or tail.get('status')!='known_dry_TEST_only'
            or tail.get('natural_vocal_quality')!='unknown' or tail.get('request_sha256')!=digest
            or tail.get('observation',{}).get('status')!='known_no_effects_TEST_only'
            or tail['observation'].get('wet_effects_invoked') is not False):
        raise ValueError('Private TEST tail cannot imply measured natural safety.')
    rendered=prepared['rendered'];output=prepared_folder/'mix.wav'
    if (result['render']!=rendered or rendered['path']!=str(output) or rendered['frames']!=target
            or rendered['sample_rate_hz']!=44100 or rendered['channels']!=2):
        raise ValueError('Private TEST render differs from the exact customer timeline.')
    detail=bind(rendered['manifest_reference'],expected=prepared_folder/'render.json')
    keys=('path','bytes','sha256','frames','sample_rate_hz','channels','global_constant_attenuation')
    if (detail.get('schema')!='adjacent-all-track-render-v1' or detail.get('status')!='complete_TEST_set'
            or detail.get('production_activation') is not False or detail['asset_references']!=rendered['asset_references']
            or detail['clock_sha256']!=C._digest(clock) or any(detail[k]!=rendered[k] for k in keys)):
        raise ValueError('Private TEST render manifest/clock association differs.')
    assets=[bind(row) for row in rendered['asset_references']]
    if len(assets)!=2*count-1 or len(assets)!=len(clock['prepared_events']):raise ValueError('Private TEST clock assets are incomplete.')
    if any(C._buffer(asset['event'])!=C._buffer(event) for asset,event in zip(assets,clock['prepared_events'])):
        raise ValueError('Private TEST rendered event changed its original clock.')
    components.extend(detail['retained_dependencies']);components=unique_original_proofs(components)
    for row in components:allowed(row['path'])
    output_rows=[row for row in components if row['path']==str(output)]
    if len(output_rows)!=1 or output_rows[0]['sha256']!=rendered['sha256']:raise ValueError('Private TEST original output proof differs.')
    info=sf.info(output)
    if (info.frames,info.samplerate,info.channels,info.subtype)!=(target,44100,2,'FLOAT'):
        raise ValueError('Private TEST original PCM header differs.')
    receipt={'semantic':semantic,'proofs':proofs,'component_proofs':components}
    verify_test_receipt(receipt,original)
    if a.encoded(result)!=semantic:raise ValueError('Private TEST receipt changed during proof.')
    return receipt
