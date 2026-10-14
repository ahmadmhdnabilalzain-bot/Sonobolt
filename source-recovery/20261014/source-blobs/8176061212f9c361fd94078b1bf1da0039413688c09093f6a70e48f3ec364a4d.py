"""One bounded actual intro QA stage, root-dispatched after successful render.

No download, installer, API, manual cue, or asserted vocal absence. Existing
supervised CNN6/Turbo workers consume an exact stereo sum of the real pack.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import sys
import statistics
import time


LIMITATIONS = ['Classifier scores and ASR are uncalibrated estimates; instruments can cause false vocal evidence.',
               'Empty accepted ASR and low classifier scores do not establish absent vocals.',
               'Native drum transient offsets are observations relative to estimated anchors, not beat-phase truth.',
               'The clip covers the complete selected native eight-bar pack, bounded to30seconds; stretched mix quality is separate.']


def sha(path):
    digest=hashlib.sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            digest.update(block)
    return digest.hexdigest()


def reference(path):
    return {'path':str(path),'bytes':path.stat().st_size,'sha256':sha(path)}


def physical_model_asset(logical_root, name):
    """Resolve only a disclosed selected model registry, never media authority."""
    logical_root=Path(logical_root)
    if not logical_root.is_absolute() or Path(name).name!=name:
        raise ValueError('Selected model asset must be one registry filename.')
    physical_root=logical_root.resolve(strict=True)
    logical=logical_root/name
    physical=logical.resolve(strict=True)
    if physical.parent!=physical_root:
        raise ValueError('Selected model asset escapes its physical registry.')
    return physical, {'logical_registry':str(logical_root),'physical_registry':str(physical_root),'logical_path':str(logical),'physical_path':str(physical),'scope':'selected_existing_model_registry_only'}


def classify(vocal_report, lyric_report, original_lyrics, *, original_start_seconds=0, original_end_seconds=None):
    """Only positive evidence can create a suspected-leak blocker."""
    intervals=vocal_report['analysis']['intervals']
    policy=vocal_report['analysis']['decision_policy']
    positives=[deepcopy(row) for row in intervals if row['vocal_score']>=policy['presence']]
    accepted=[deepcopy(phrase) for window in lyric_report['windows'] for phrase in window['segments'] if len(str(phrase.get('text','')).split())>=3]
    def tokens(text):
        return re.sub(r'[^\w\s]','',text.casefold(),flags=re.UNICODE).split()
    original=[]
    source_observations=[]
    for window in original_lyrics.get('windows',[]):
        for phrase in window.get('segments',[]):
            if isinstance(phrase.get('words'),list) and phrase['words']:
                for word in phrase['words']:
                    if word['start_seconds']>=original_start_seconds and (original_end_seconds is None or word['end_seconds']<=original_end_seconds):
                        original.extend(tokens(str(word.get('text',''))));source_observations.append(deepcopy(word))
            elif phrase.get('start_seconds',-1)>=original_start_seconds and (original_end_seconds is None or phrase.get('end_seconds',math.inf)<=original_end_seconds):
                original.extend(tokens(str(phrase.get('text',''))));source_observations.append(deepcopy(phrase))
    original_grams={tuple(original[i:i+4]) for i in range(max(0,len(original)-3))}
    matches=[]
    for phrase in accepted:
        text=tokens(str(phrase['text']))
        shared=sorted({tuple(text[i:i+4]) for i in range(max(0,len(text)-3))}&original_grams)
        if shared:
            matches.append({'clip_start_seconds':phrase['start_seconds'],'clip_end_seconds':phrase['end_seconds'],'shared_four_token_sequences':[list(value) for value in shared],'estimated':True})
    blockers=[]
    if positives:
        blockers.append('possible_vocal_residual_positive_CNN6_evidence')
    if matches:
        blockers.append('possible_recognizable_vocal_residual_ASR_matches_original_copy_window')
    return {'vocal_residual_status':'possible_positive_evidence' if blockers else 'unknown',
            'voice_clean_verified':False,'blockers':blockers,'classifier_positive_intervals':positives,
            'accepted_ASR_candidates':accepted,'original_lyric_recurrence_matches':matches,
            'original_copy_window_lyric_observations':source_observations,'original_copy_window_seconds':[original_start_seconds,original_end_seconds],
            'unmatched_ASR_is_not_vocal_proof':True,'empty_ASR_is_not_absence':True,'classifier_presence_policy':deepcopy(policy),'limitations':LIMITATIONS}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render-result',type=Path,required=True)
    parser.add_argument('--render-result-sha256',required=True)
    parser.add_argument('--track-id',choices=('rebound','already-there','the-vagabond'),required=True)
    parser.add_argument('--engine-root',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args()
    started=time.monotonic();deadline=started+565
    def remaining():
        value=deadline-time.monotonic()
        if value<=1:raise TimeoutError('Original565second QA deadline expired.')
        return value
    for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
        if os.environ.get(key)!='2':raise ValueError('Enclosing guard must set '+key+'=2.')
    for key in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_DATASETS_OFFLINE'):
        os.environ[key]='1'
    root=args.engine_root.resolve(strict=True)
    source_files=sorted((root/'src/djai').rglob('*.py'))
    source_inventory=[reference(path) for path in source_files]
    sys.path.insert(0,str(root/'src'));os.environ['PYTHONPATH']=str(root/'src')
    C=importlib.import_module('djai.prepared_set.intro_contract')
    proofs=[]
    def bind(ref,decode=False,original=None):
        proof=C._proof(ref)
        if original is not None and C._buffer(proof['physical'])!=C._buffer(original['physical']):
            raise ValueError('Original render-held physical dependency changed.')
        proofs.append(proof);remaining()
        if decode:
            if proof['bytes']>16*1024**2:raise ValueError('QA JSON exceeds16MiB.')
            value=json.loads(Path(proof['path']).read_text(encoding='utf-8'))
            C._verify([proof]);return value
        return proof
    result_ref=reference(args.render_result)
    if result_ref['sha256']!=args.render_result_sha256:raise ValueError('Original selected render-result hash changed.')
    render=bind(result_ref,decode=True)
    if render.get('status')!='complete_experimental_estimated_demo' or render.get('chorus_instruction_verified') is not False:
        raise ValueError('QA requires the completed experimental three-song render.')
    held=render['retained_dependencies']
    folder=args.output_dir
    if not folder.is_absolute() or folder.resolve()!=folder:raise ValueError('Fresh direct absolute QA output required.')
    folder.mkdir(exist_ok=False)
    for path in source_files:
        bind(reference(path))
    bind(reference(Path(__file__).resolve()))
    def original(path):
        rows=[row for row in held if row['path']==str(path)]
        if len(rows)!=1:raise ValueError('Expected one original render-held reference.')
        return rows[0]
    pack_path=args.render_result.parent/(args.track_id+'-components.wav')
    pack_original=original(pack_path);bind(pack_original,original=pack_original)
    pack_manifest_path=pack_path.with_suffix('.wav.components.json')
    manifest_original=original(pack_manifest_path)
    manifest=bind(manifest_original,decode=True,original=manifest_original)
    if manifest['path']!=str(pack_path) or manifest['sha256']!=pack_original['sha256'] or manifest['channels']!=6 or manifest['sample_rate_hz']!=44100:
        raise ValueError('Actual component manifest does not own the native six-channel pack.')
    if [row['name'] for row in manifest['component_references']]!=['drums','bass','other']:
        raise ValueError('Vocal-excluded real component lineage differs.')
    window=manifest['window']
    selected=[row for row in render['copied_eight_bar_windows'] if row['window_sha256']==window['window_sha256']]
    if len(selected)!=1:raise ValueError('QA copy window is not the actual rendered selection.')
    cue=bind(manifest['lineage_reference'],decode=True,original=original(Path(manifest['lineage_reference']['path'])))
    original_lyrics=cue['raw_predictions'].get('lyrics',{})
    tag=importlib.import_module('djai.tag_model')
    turbo=importlib.import_module('djai.turbo_int8_model')
    tag_manifest=tag.installed_tag_model();turbo_manifest=turbo.installed_turbo_int8_model()
    if tag_manifest is None or turbo_manifest is None:raise ValueError('Existing CNN6/Turbo installation required; no acquisition.')
    model_aliases=[]
    for module,manifest_value,names in ((tag,tag_manifest,tag.ASSETS),(turbo,turbo_manifest,turbo_manifest['assets'])):
        selected_model_manifest_path,alias=physical_model_asset(module.MODEL_ROOT,'manifest.json')
        manifest_ref=reference(selected_model_manifest_path)
        if bind(manifest_ref,decode=True)!=manifest_value:raise ValueError('Selected physical model manifest differs from the registry observation.')
        model_aliases.append(dict(alias,reference=manifest_ref))
        for name in names:
            row=manifest_value['assets'][name]
            asset_path,alias=physical_model_asset(module.MODEL_ROOT,name)
            asset_ref={'path':str(asset_path),'bytes':row['bytes'],'sha256':row['sha256']}
            bind(asset_ref);model_aliases.append(dict(alias,reference=asset_ref))
    import numpy as np
    import soundfile as sf
    clip=folder/'native-selected-instrumental-intro.wav'
    count=manifest['frames']
    if type(count)is not int or not 0<count<=30*44100 or count!=window['source_end_frame']-window['source_start_frame']:
        raise ValueError('Complete actual native eight-bar pack exceeds30second QA bound or source map differs.')
    with sf.SoundFile(pack_path) as reader:
        if (reader.frames,reader.samplerate,reader.channels)!=(manifest['frames'],44100,6):raise ValueError('Actual native packed PCM header differs.')
        data=reader.read(count,dtype='float64',always_2d=True)
    if data.shape!=(count,6) or not np.isfinite(data).all():raise ValueError('Actual instrumental pack incomplete/nonfinite.')
    summed=data[:,:2]+data[:,2:4]+data[:,4:6]
    with sf.SoundFile(clip,mode='x',samplerate=44100,channels=2,subtype='FLOAT') as writer:
        writer.write(summed)
    clip_ref=reference(clip);bind(clip_ref)
    C._verify(proofs);remaining()
    # Existing supervised boundary owns each process tree; sequential stages
    # share this original remaining allowance and unchanged memory/thread caps.
    jobs=importlib.import_module('djai.jobs')
    vocal=jobs.run_worker(clip,folder/'jobs',module='djai.vocal_worker',result_name='sound-evidence.json',parameters={'model':'cnn6','window_seconds':2},timeout_seconds=remaining(),memory_mib=3072)
    if bind(reference(Path(vocal['result_path'])),decode=True)!=vocal:raise ValueError('Actual CNN6 returned report differs from saved worker publication.')
    lyrics_module=importlib.import_module('djai.lyrics')
    lyric=lyrics_module.transcribe(clip,folder/'jobs',backend='turbo-int8',vocal_evidence_path=vocal['result_path'],timeout_seconds=remaining(),memory_mib=3072)
    if bind(reference(Path(lyric['result_path'])),decode=True)!=lyric:raise ValueError('Actual ASR returned report differs from saved pipeline publication.')
    authority=lyric['supervised_worker_artifact']
    raw_path=Path(authority['path']);raw_ref=reference(raw_path)
    if raw_ref['sha256']!=authority['sha256']:raise ValueError('Original ASR raw worker hash changed.')
    raw=bind(raw_ref,decode=True)
    journal_path=Path(authority['status_path']);journal_ref=reference(journal_path)
    if journal_ref['sha256']!=authority['status_sha256']:raise ValueError('Original ASR worker journal changed.')
    journal=bind(journal_ref,decode=True)
    if any(lyric.get(key)!=value for key,value in raw.items() if key!='result_path') or journal.get('status')!='complete' or journal.get('cleanup_complete') is not True or journal.get('result_sha256')!=raw_ref['sha256']:
        raise ValueError('Actual ASR pipeline and original completed worker disagree.')
    if vocal['source_sha256']!=clip_ref['sha256'] or lyric['source_sha256']!=clip_ref['sha256']:raise ValueError('QA worker reports belong to a different actual derived clip.')
    observation=classify(vocal,lyric,original_lyrics,original_start_seconds=window['source_start_frame']/44100,original_end_seconds=window['source_end_frame']/44100)
    # Independent small transient observation on the native drums. No new BPM
    # model, fitted anchors, or silence-based phase acceptance is introduced.
    hop=441
    energy=np.array([float(np.mean(data[i:i+hop,:2]**2)) for i in range(0,count,hop)])
    attacks=np.maximum(0,np.diff(energy,prepend=energy[0]))
    offsets=[]
    for anchor in window['source_beat_frames']:
        relative=anchor-window['source_start_frame']
        center=round(relative/hop)
        if 12<=center<len(attacks)-12:
            local=attacks[center-12:center+13]
            peak=int(np.argmax(local))+center-12
            offsets.append({'predicted_native_beat_frame':relative,'strongest_nearby_drum_attack_frame':peak*hop,'offset_ms':(peak*hop-relative)/44.1,'positive_attack_energy':float(attacks[peak]),'status':'estimated_transient_observation'})
    measured=[row['offset_ms'] for row in offsets if row['positive_attack_energy']>0]
    half=len(measured)//2
    drift={'status':'estimated_drum_transient_observation' if measured else 'unavailable','positive_observation_count':len(measured),'median_absolute_offset_ms':statistics.median(abs(value) for value in measured) if measured else None,'late_minus_early_median_offset_ms':statistics.median(measured[half:])-statistics.median(measured[:half]) if half else None,'resolution_ms':10,'search_radius_ms':120,'phase_quality_verified':False}
    output={'schema':'experimental-native-intro-signal-qa-v1','status':'complete_experimental_intro_signal_qa','track_id':args.track_id,
            'render_result_reference':result_ref,'component_manifest_reference':reference(pack_manifest_path),'original_pack_reference':deepcopy(pack_original),'clip_reference':clip_ref,
            'clip_to_original_canonical_mapping':{'canonical_source_reference':window['source_reference'],'original_start_frame':window['source_start_frame'],'original_end_frame':window['source_start_frame']+count,'clip_start_frame':0,'frames':count,'sample_rate_hz':44100,'channels':2,'normalization_applied':False},
            'exact_component_sum_peak':float(np.max(np.abs(summed))),'classifier_report':vocal,'ASR_report':lyric,'voice_observation':observation,
            'selected_existing_model_logical_to_physical_mapping':model_aliases,
            'native_drum_transient_offsets':offsets,'native_drum_transient_drift_observation':drift,'phase_quality_verified':False,'production_quality_verified':False,'limits':{'outer_seconds':575,'inner_deadline_seconds':565,'memory_mib':3072,'threads':2},'limitations':LIMITATIONS}
    C._verify(proofs)
    if [reference(path) for path in source_files]!=source_inventory or sorted((root/'src/djai').rglob('*.py'))!=source_files:
        raise ValueError('Recursive original QA engine source changed.')
    output['original_dependency_proofs']=proofs;output['elapsed_seconds']=time.monotonic()-started
    remaining()
    with (folder/'result.json').open('x',encoding='utf-8') as stream:
        json.dump(output,stream,indent=2,ensure_ascii=False,allow_nan=False);stream.write('\n')
    remaining()
    print(json.dumps({'status':output['status'],'result':str(folder/'result.json'),'blockers':observation['blockers'],'voice_clean_verified':False}))


if __name__=='__main__':main()
