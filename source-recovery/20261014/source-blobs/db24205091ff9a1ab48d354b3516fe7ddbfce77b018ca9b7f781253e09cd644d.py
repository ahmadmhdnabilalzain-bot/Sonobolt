"""Guard-invoked experimental three-song demo; genuine estimated artifact input only."""
import argparse
from copy import deepcopy
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time

from demo_plan import build_plan, digest
from demo_assets import check_deadline, load_track, select_window, pack, admit_backend, execute


LIMITATIONS = ['Experimental model-estimated three-song demo; production activation is false.',
    'Chorus ordinal, bar meter/phase and stem isolation are not independently qualified.',
    'Excluded vocal stem can leave audible voice leakage in drums/bass/other.',
    'Incoming full original begins actual frame zero only after outgoing original ends.',
    'No simultaneous full-original vocal ownership; actual residual voice overlap remains unverified.',
    'Native output lengths are measured; planned timemap anchors are not measured transient/pitch truth.']


def write_owned(path,value,C):
    body = C._buffer(value)+b'\n'
    fd = os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        original = os.fstat(fd)
        with os.fdopen(fd,'wb',closefd=False) as handle:handle.write(body)
    finally:os.close(fd)
    current = path.lstat()
    if (original.st_dev,original.st_ino)!=(current.st_dev,current.st_ino):
        raise ValueError('Owned demo publication was replaced.')
    return C._proof({'path':str(path),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()})


def actual_checks(output,plan,folder,deadline,C):
    import numpy as np
    import soundfile as sf
    rows=[];joins=[];peak=0.;energy=0.;frames=0
    with sf.SoundFile(output) as reader:
        if (reader.frames,reader.samplerate,reader.channels)!=(plan['target_frames'],44100,2):
            raise ValueError('Actual final output does not match exact planned duration/header.')
        while reader.tell()<reader.frames:
            check_deadline(deadline)
            block=reader.read(16384,dtype='float64',always_2d=True)
            if not len(block) or not np.isfinite(block).all():raise ValueError('Published output is incomplete/nonfinite.')
            peak=max(peak,float(np.max(np.abs(block))));energy+=float(np.sum(block*block));frames+=len(block)
        for index,edge in enumerate(plan['transitions']):
            samples=[]
            for name,anchor in (('entry',edge['output_start_frame']),('handoff',edge['output_end_frame'])):
                if not 0<anchor<reader.frames:
                    samples.append({'edge':name,'frame':anchor,'status':'file_boundary_no_two_adjacent_frames'})
                    continue
                reader.seek(anchor-1); pair=reader.read(2,dtype='float64',always_2d=True)
                samples.append({'edge':name,'frame':anchor,'actual_adjacent_sample_delta_peak':float(np.max(np.abs(pair[1]-pair[0]))),
                    'interpretation':'measured discontinuity diagnostic; no perceptual acceptance threshold'})
            lo=max(0,edge['output_start_frame']-4*44100);hi=min(reader.frames,edge['output_end_frame']+4*44100)
            clip=folder/('transition-'+str(index+1)+'.wav')
            descriptor=os.open(clip,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            original=os.fstat(descriptor);os.close(descriptor)
            reader.seek(lo)
            with sf.SoundFile(clip,'w',samplerate=44100,channels=2,format='WAV',subtype='FLOAT') as writer:
                left=hi-lo
                while left:
                    check_deadline(deadline);block=reader.read(min(16384,left),dtype='float64',always_2d=True)
                    if not len(block):raise ValueError('Transition clip source incomplete.')
                    writer.write(block);left-=len(block)
            proof=C._proof({'path':str(clip),'bytes':clip.stat().st_size,'sha256':C._file_hash(clip)})
            if tuple(proof['physical'][:2])!=(original.st_dev,original.st_ino):raise ValueError('Owned transition clip replaced.')
            rows.append({'transition_index':index+1,'output_start_frame':lo,'output_end_frame':hi,
                         'clip_reference':proof,'splice_samples':samples})
        for handoff in plan['intro_body_handoffs']:
            values=[]
            for name,anchor in (('source_zero_ingress',handoff['body_output_start_frame']),
                                ('predicted_first_downbeat_join',handoff['intro_output_end_frame'])):
                if not 0<anchor<reader.frames:continue
                reader.seek(anchor-1);pair=reader.read(2,dtype='float64',always_2d=True)
                values.append({'edge':name,'frame':anchor,
                               'actual_adjacent_sample_delta_peak':float(np.max(np.abs(pair[1]-pair[0])))})
            joins.append({'logical_track_id':handoff['logical_track_id'],'actual_boundary_sample_diagnostics':values,
                          'executed_phase_verified':False})
    if frames!=plan['target_frames'] or peak>=1:raise ValueError('Actual output count or sample peak failed.')
    return {'actual_frames':frames,'actual_sample_peak':peak,'actual_stereo_rms':(energy/(frames*2))**.5,
            'finite_full_output':True,'transition_clips':rows,'own_track_joins':joins,'production_quality_verified':False,
            'executed_beat_phase_pitch_and_residual_voice':'requires independent actual-audio assessment'}


def modified_track(track,window,packed,folder,proofs,deadline,C,renderer,authority):
    """Native-clock eight-bar edit with source0 body preserved; no invented transform."""
    source=track['source_reference'];length=packed['frames']
    pickup=track['beat_frames'][track['bar_beat_indices'][0]]
    if pickup>=length:raise ValueError('Original pickup cannot fit native eight-bar prefix.')
    ingress=length-pickup
    positions=window['source_beat_frames'];first=positions[0]
    intro={'event_id':track['track_id']+'-native-intro','logical_track_id':track['track_id'],
           'asset_kind':'generated_intro','output_start_frame':0,'output_end_frame':length,
           'original_source_reference':deepcopy(source),'original_source_start_frame':first,
           'original_source_end_frame':positions[-1],
           'source_to_output_keyframes':[{'source_frame':p-first,'output_frame':p-first} for p in positions],
           'window_sha256':window['window_sha256'],'tempo_mode':'identity_native_window'}
    body={'event_id':track['track_id']+'-native-original','logical_track_id':track['track_id'],
          'asset_kind':'original','output_start_frame':ingress,'output_end_frame':ingress+source['frames'],
          'original_source_reference':deepcopy(source),'asset_reference':deepcopy(source),
          'original_source_start_frame':0,'original_source_end_frame':source['frames'],
          'source_to_output_keyframes':[{'source_frame':0,'output_frame':ingress},
                                      {'source_frame':source['frames'],'output_frame':ingress+source['frames']}],
          'tempo_mode':'identity_native_original'}
    for event in (intro,body):event['event_sha256']=digest(event)
    clock={'schema':'experimental-native-eight-bar-edit-clock-v1','status':'planned_experimental_native_edit',
           'target_frames':body['output_end_frame'],'sample_rate_hz':44100,'prepared_events':[intro,body],
           'transitions':[{'outgoing_track_id':'__initial_silence__','incoming_track_id':track['track_id'],
                          'output_start_frame':0,'output_end_frame':length,'bars':8,
                          'edge_kind':'initial_instrumental_entry_from_silence'}],
           'intro_body_handoffs':[{'logical_track_id':track['track_id'],
                  'body_output_start_frame':ingress,'intro_output_end_frame':length,
                  'first_original_predicted_downbeat_source_frame':pickup,
                  'first_original_predicted_downbeat_output_frame':length,
                  'own_track_crossfade_start_frame':ingress,'own_track_crossfade_end_frame':length,
                  'status':'predicted_native_join_preserving_original_pickup','executed_phase_verified':False}],
           'retained_dependencies':authority.unique_original_proofs(proofs),'production_activation':False,
           'original_body_coverage':'all actual source frames, with declared pickup gain envelope'}
    assets=[]
    for event,reference in ((intro,packed),(body,source)):
        checked=C._source(reference)
        originals=authority.unique_original_proofs(proofs)
        matches=[r for r in originals if r['path']==reference['path']]
        if len(matches)!=1 or C._buffer(matches[0]['physical'])!=C._buffer(checked['physical']):
            raise ValueError('Identity occurrence lacks original retained source/header owner.')
        assets.append({'schema':'connected-clock-asset-execution-v2','status':'complete',
                       **deepcopy(reference),'event':deepcopy(event),'source_reference':deepcopy(reference),
                       'transform_method':'verified_identity_source_view_no_backend_transform',
                       'retained_dependencies':originals,'no_time_stretch_or_resampling':True,
                       'executed_anchor_evidence':{'status':'identity_source_samples_only_no_musical_phase_claim'}})
    verified=renderer._verify_assets(clock,assets)
    from demo_pcm import render_experimental
    result=render_experimental(clock,assets,str(folder/(track['track_id']+'-8bar-intro-edit.wav')),
        proofs=verified,completion_status='complete_experimental_native_intro_edit',limitations=LIMITATIONS,deadline=deadline)
    result['actual_render_checks']=actual_checks(result['path'],clock,folder,deadline,C)
    result['full_original_source_reference']=deepcopy(source)
    result['copied_eight_bar_window']=deepcopy(window)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--engine-source-directory',type=Path,required=True)
    parser.add_argument('--deadline-monotonic',type=float,required=True,
                        help='Original enclosing supervisor monotonic deadline; never reset by driver.')
    args=parser.parse_args();deadline=args.deadline_monotonic
    check_deadline(deadline)
    for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
        if os.environ.get(name)!='2':raise ValueError('Existing enclosing CPU2 guard required.')
    source=args.engine_source_directory
    if not source.is_absolute() or source.resolve()!=source:raise ValueError('Explicit direct engine source directory required.')
    sys.path.insert(0,str(source))
    C=importlib.import_module('djai.prepared_set.intro_contract')
    component=importlib.import_module('djai.prepared_set.component_deck')
    renderer=importlib.import_module('djai.prepared_set.render_set')
    tempo=importlib.import_module('djai.prepared_set.tempo_clock')
    authority=importlib.import_module('djai.prepared_set.decision_authority')
    scheduled=importlib.import_module('djai.scheduled_render')
    render_base=importlib.import_module('djai.render')
    set_clock=importlib.import_module('djai.prepared_set.set_clock')
    input_path=args.input
    reference={'path':str(input_path),'bytes':input_path.stat().st_size,'sha256':C._file_hash(input_path)}
    value,input_proof=C._read(reference);original=C._buffer(value);proofs=[input_proof]
    if value.get('schema')!='experimental-three-song-demo-input-v1':raise ValueError('Explicit experimental demo input required.')
    kernel_rows=value['kernel_references']
    for module in (C,component,renderer,tempo,authority,scheduled,render_base,set_clock):
        path=Path(module.__file__).resolve()
        if not path.is_relative_to(source):raise ValueError('Loaded physical kernel differs from explicit source tree.')
        expected=[row for row in kernel_rows if row['path']==str(path)]
        if len(expected)!=1:raise ValueError('Every reused kernel needs frozen original code reference.')
        proofs.append(C._proof(expected[0]))
    for name in ('demo_plan.py','demo_assets.py','demo_render.py','demo_pcm.py'):
        path=Path(__file__).resolve().parent/name
        proofs.append(C._proof({'path':str(path),'bytes':path.stat().st_size,'sha256':C._file_hash(path)}))
    folder=args.output_dir
    if not folder.is_absolute() or folder.resolve()!=folder:raise ValueError('Direct owned fresh output folder required.')
    folder.mkdir(parents=True,exist_ok=False)
    tracks=[load_track(row,C,component,proofs,deadline) for row in value['tracks']]
    windows=[select_window(t,deadline) for t in tracks]
    plan=build_plan(tracks,windows,ramp_function=lambda b,r0,r1,o:tempo._ramp(b,r0,r1,output_start=o))
    for track,edge in zip(tracks[:2],plan['inter_song_transitions']):
        frozen=track['frozen_cue']['transition']
        beats=track['beat_frames'];start=edge['actual_selected_source_transition_start_frame']
        index=beats.index(start)
        if (frozen['bars']!=4 or frozen['start_frame']!=start or frozen['end_frame']!=beats[index+16]):
            raise ValueError('Renderer selection contradicts the frozen automatic four-bar resolver.')
    backend=deepcopy(value['backend_reference']);backend_observation=admit_backend(backend,C,proofs,deadline)
    packs={}
    for track,window in zip(tracks,windows):packs[track['track_id']]=pack(track,window,folder/(track['track_id']+'-components.wav'),C,component,proofs,deadline)
    plan['retained_dependencies']=authority.unique_original_proofs(proofs)
    plan_proof=write_owned(folder/'plan.json',plan,C);proofs.append(plan_proof)
    assets=execute(plan,tracks,packs,folder,backend,proofs,deadline,C,component)
    asset_proofs=renderer._verify_assets(plan,assets)
    check_deadline(deadline)
    from demo_pcm import render_experimental
    result=render_experimental(plan,assets,str(folder/'demo.wav'),proofs=asset_proofs,
        completion_status='complete_experimental_estimated_demo',limitations=LIMITATIONS,deadline=deadline)
    check_deadline(deadline)
    matches=[p for p in result['retained_dependencies'] if p['path']==result['path']]
    if len(matches)!=1:raise ValueError('Rendered output lacks retained original kernel owner.')
    result['original_output_proof']=deepcopy(matches[0])
    result['actual_render_checks']=actual_checks(result['path'],plan,folder,deadline,C)
    result['frozen_cue_references']=[t['cue_reference'] for t in tracks]
    result['copied_eight_bar_windows']=windows;result['backend_capability_observation']=backend_observation
    edits=[]
    for track,window in zip(tracks,windows):
        edit_folder=folder/(track['track_id']+'-native-edit');edit_folder.mkdir(exist_ok=False)
        edit=modified_track(track,window,packs[track['track_id']],edit_folder,
            result['retained_dependencies']+proofs,deadline,C,renderer,authority)
        edits.append(edit)
    result['modified_tracks']=edits
    result['chorus_instruction_verified']=False;result['phase_pitch_quality_verified']=False
    if C._buffer(value)!=original:raise ValueError('Original experimental request changed.')
    # Observe original grant before final full proof pass; charge its elapsed cost.
    before=time.monotonic();check_deadline(deadline)
    originals=authority.unique_original_proofs(result['retained_dependencies']+proofs+
        [r['clip_reference'] for r in result['actual_render_checks']['transition_clips']]+
        [p for edit in edits for p in edit['retained_dependencies']]+
        [r['clip_reference'] for edit in edits for r in edit['actual_render_checks']['transition_clips']])
    C._verify(originals)
    after=time.monotonic()
    if after>=deadline or after<before:raise TimeoutError('Final original proof cost crossed inherited deadline.')
    result['retained_dependencies']=originals
    write_owned(folder/'result.json',result,C)
    check_deadline(deadline)
    print(json.dumps({'status':result['status'],'output':result['path'],'frames':result['frames'],
                      'chorus_instruction_verified':False,'production_activation':False}))


if __name__=='__main__':main()
