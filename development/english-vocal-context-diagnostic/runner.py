"""One known English decoder-context diagnostic, not a production cue repair.

Fresh original singing activity selects one original-source window. No source
separation, grid, rendering, cue adoption, hints, retries or threshold tuning.
All audio/model execution belongs to the explicitly approved Ubicloud job.
"""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

PARENT='ba6c8dd3e13ee9153d719fe876646cdd2c43a99a'
CORE='ad74d0bf79f8a67b1bd856d23cb47a7afba8059f'
CATALOG='development/jamendolyrics-first-cue/catalog.json'
CATALOG_SHA='71998455d390f39bbd778b37781efbe9882cb3a29eb083cfa272f8251c894116'
PATHS={'.github/workflows/english-vocal-context-diagnostic.yml',
       'development/english-vocal-context-diagnostic/runner.py'}
REUSED={'development/natural-intro-corpus-current/driver.py':'cf960efa99237f845f91fe378eaecdb588e62cc2caab4f59509e77439ef52fdf',
 'development/natural-intro-corpus-current/provenance.json':'f6f193e09f51807f86664f0223d528ef41014c01e3c937aec3a0d01b2034864e',
 'development/natural-intro-corpus-current/veracity-historical-witnesses.zip':'5624a553963cf781230bc2f614f1500528ed020ecc05ca96386587c1d6eb3859',
 'development/jamendolyrics-first-cue/runner.py':'7b9a91e8796afc197a8c4782c02572fd5af446cd3b5f5c77a96f15ccdb6b858f',
 'development/acoustic-phrase-anchor-natural-regression/runner.py':'50113df788cae12f6159c724a6302a428cbe74a26f9f65f9f58a207920e370ef',
 'scripts/run_guarded_check.py':'065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e'}
RATE=16000
MAX_LEAF=4*1024**2
MAX_METADATA=64*1024**2
BASELINE={'run':38608373173,'head':'a16bdcddc4664adcb7c44dd17f9563158e6f492c',
 'artifact':11918873515,'bytes':9428062,'sha256':'3234d25a0d1dcc29987e6d70deeb9de3ce345c542de643e1bd4219d16b375562'}
BASELINE_MEMBERS={
 '_temp/jamendolyrics-signal-asr/export/cases/case01/A_original-0-OBSERVED.json':'628c7b1088852d3b0b26022140d6bc39886f03e4b7a974d9047f08b11aaa5241',
 '_temp/jamendolyrics-signal-asr/export/cases/case01/CASE-SUMMARY.json':'71b3d215418fdab2d3d8e7b7842b341ee2de9b43929af1559c5ee6d7b3eb9215'}
DECODING={'language':None,'task':'transcribe','word_timestamps':True,'temperature':0,
 'beam_size':3,'condition_on_previous_text':False,'vad_filter':False}
VERSIONS={'numpy':'2.2.6','scipy':'1.15.3','soundfile':'0.13.1','psutil':'7.2.2',
 'torch':'2.8.0+cpu','torchaudio':'2.8.0+cpu','faster-whisper':'1.2.1','ctranslate2':'4.8.2'}

def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def api(endpoint):
    result=subprocess.run(['gh','api','repos/ahmadmhdnabilalzain-bot/djai-engine/'+endpoint],capture_output=True,timeout=120)
    if result.returncode:raise ValueError('Official artifact identity request failed; raw response excluded')
    return json.loads(result.stdout)

def source_check(root):
    if len(PARENT)!=40 or any(c not in '0123456789abcdef' for c in PARENT):
        raise ValueError('Unsealed source parent cannot run')
    git=lambda *a:subprocess.check_output(['git','-C',str(root),*a])
    head=git('rev-parse','HEAD').decode().strip()
    if git('rev-parse','HEAD^').decode().strip()!=PARENT:raise ValueError('Direct reviewed source parent differs')
    changed=set(git('diff','--name-only',PARENT,head).decode().splitlines())
    if changed!=PATHS:raise ValueError('Exactly two diagnostic auxiliary paths required')
    for tree,authority in (('src',CORE),('tests',PARENT)):
        if git('rev-parse',head+':'+tree)!=git('rev-parse',authority+':'+tree):raise ValueError('Whole reviewed source/test tree changed')
    rows={}
    for base in ('src/djai','tests'):
        for name in git('ls-tree','-r','--name-only',head,'--',base).decode().splitlines():
            if name.endswith('.py'):rows[name]=hashlib.sha256(git('show',head+':'+name)).hexdigest()
    if sum(x.startswith('src/djai/') for x in rows)!=121 or sum(x.startswith('tests/') for x in rows)!=134:
        raise ValueError('Whole121source/134reviewedtest population required')
    for name,h in {**REUSED,CATALOG:CATALOG_SHA}.items():
        if sha(root/name)!=h:raise ValueError('Pinned reused source differs: '+name)
        rows[name]=h
    for name in PATHS:rows[name]=hashlib.sha256(git('show',head+':'+name)).hexdigest()
    for name,h in rows.items():
        if sha(root/name)!=h:raise ValueError('Active source differs from committed bytes: '+name)
    git('diff','--check',PARENT,head)
    return {'head':head,'parent':PARENT,'core_lineage':CORE,'sha256':rows,
      'source_parent_full_CI_qualification':'pending','merge_clearance':False,'historical_receipts_rewritten':False,
      'application_tree_authority':CORE,'complete_test_tree_authority':PARENT,
      'source_population':121,'permanent_test_population':134}

def versions():
    actual={k:importlib.metadata.version(k) for k in VERSIONS}
    if actual!=VERSIONS:raise ValueError('Same approved model runtime versions required')
    return actual

def subset_setup(root):
    """Existing Turbo installer plus exact published Veracity acquisition pins."""
    source_check(root);versions()
    models=root/'models'
    if models.exists():raise FileExistsError('Fresh checkout model destination required')
    models.mkdir();started=time.monotonic();receipt={'status':'preparing','model_types':['TurboINT8','Veracity'],
      'historical_witness_reused':True,'new_model_types':False,'inference_or_audio_processing':False}
    target=root/'.runtime/english-context-model-setup.json'
    def guard():
        if time.monotonic()-started>580:raise TimeoutError('Bounded subset acquisition expired')
    write(target,receipt)
    try:
        from djai.turbo_int8_model import install_turbo_int8_model,installed_turbo_int8_model
        install_turbo_int8_model();guard()
        provenance=json.loads((root/'development/natural-intro-corpus-current/provenance.json').read_bytes())
        pin=provenance['model_setup']['checkpoint_pins']['whisper-large-v3-turbo-int8']
        checkpoint=models/'whisper-large-v3-turbo-int8/model.bin'
        if checkpoint.stat().st_size!=pin['bytes'] or sha(checkpoint)!=pin['sha256']:raise ValueError('Original Turbo checkpoint pin differs')
        receipt['words']=installed_turbo_int8_model();receipt['checkpoint']=pin;write(target,receipt)
        historical=root/'development/natural-intro-corpus-current/veracity-historical-witnesses.zip'
        folder=models/'veracity-svd-audit';folder.mkdir()
        with zipfile.ZipFile(historical) as z:
            names=['acquisition-manifest.json','metadata/git-commit.json','metadata/acquisition-attempt-1.json','metadata/git-tree.json']
            if z.namelist()!=names or z.testzip() is not None:raise ValueError('Historical witness membership/CRC differs')
            raw=z.read(names[0])
            if hashlib.sha256(raw).hexdigest()!='e3f1c95d85b8524a574240c2f86862f5587dbdf3f604cc8e144e78074952220f':raise ValueError('Original witness differs')
            audited=json.loads(raw)
            if len(audited['files'])!=18:raise ValueError('Veracity18 original assets required')
            for name in names:
                path=folder/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(z.read(name))
        acquired=[]
        for row in audited['files']:
            guard();relative=Path(row['path']);url=row['source_url']
            prefix='https://raw.githubusercontent.com/CPJKU/veracity/0983900f136173015f3c5d0b116be014edd33905/'
            if relative.is_absolute() or '..' in relative.parts or url!=prefix+relative.as_posix() or row['bytes']>8*1024**2:
                raise ValueError('Original Veracity acquisition identity differs')
            path=folder/relative;path.parent.mkdir(parents=True,exist_ok=True)
            with urllib.request.urlopen(url,timeout=30) as response,path.open('xb') as stream:
                count=0
                while block:=response.read(65536):
                    guard();count+=len(block)
                    if count>row['bytes']:raise ValueError('Asset byte budget exceeded')
                    stream.write(block)
            if count!=row['bytes'] or sha(path)!=row['sha256']:raise ValueError('Original asset checksum differs')
            acquired.append({'path':relative.as_posix(),'bytes':count,'sha256':sha(path)})
        from djai.veracity_model import installed_veracity_model
        receipt['voice']=installed_veracity_model()
        if receipt['voice'] is None:raise ValueError('Fresh Veracity admission failed')
        guard();receipt.update(status='complete',new_downloads=acquired,elapsed_seconds=time.monotonic()-started)
    except BaseException as error:
        receipt.update(status='failed',error_type=type(error).__name__,elapsed_seconds=time.monotonic()-started)
        raise
    finally:write(target,receipt)

def window_geometry(onset_native,native_rate,decoded_frames):
    if any(type(v) is not int or v<0 for v in (onset_native,native_rate,decoded_frames)) or native_rate<=0 or decoded_frames<=0:
        raise ValueError('Native onset and decoded frame geometry required')
    first=round(max(0,onset_native/native_rate-5)*RATE)
    if first>=decoded_frames:raise ValueError('Context origin is outside original audio')
    last=min(decoded_frames,first+30*RATE)
    return {'start_frame_16k':first,'end_frame_16k':last,'start_seconds':first/RATE,'end_seconds':last/RATE,
      'native_start_frame_estimate':round(first*native_rate/RATE),
      'native_end_frame_estimate':round(last*native_rate/RATE),'rounding':'Nearest16k sample, then nearestnative sample; no GT/offset fit',
      'tail_padding_frames':0}

def project_all(words,geometry,native_rate):
    result=[]
    for word in words:
        a,b=word['start_seconds'],word['end_seconds']
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in (a,b)):raise ValueError('Nonfinite word clock')
        offset=geometry['start_frame_16k']/RATE
        result.append({'original_word':dict(word),'source_start_seconds':offset+a,'source_end_seconds':offset+b,
          'source_start_frame_estimate':round((offset+a)*native_rate),'source_end_frame_estimate':round((offset+b)*native_rate),
          'inside_submitted_window':0<=a<=b<=(geometry['end_frame_16k']-geometry['start_frame_16k'])/RATE,
          'timing_accuracy_qualified':False})
    return result

def validate_binding(expected,actual):
    if expected!=actual:raise ValueError('Source/model/request association differs')

def self_checks(root):
    N=load(root/'development/acoustic-phrase-anchor-natural-regression/runner.py','original_positive_reader')
    F=load(root/'development/jamendolyrics-first-cue/runner.py','original_numeric_reference')
    checks=[]
    g=window_geometry(44100*10,44100,16000*100)
    assert (g['start_frame_16k'],g['end_frame_16k'],g['native_start_frame_estimate'])==(80000,560000,220500)
    checks.append('exact_native_to16k_origin_end')
    assert window_geometry(0,44100,12345)['end_frame_16k']==12345 and window_geometry(0,44100,12345)['tail_padding_frames']==0
    checks.append('zero_origin_and_unpadded_tail')
    words=[{'start_seconds':-0.1,'end_seconds':.2,'score':.01},{'start_seconds':29.9,'end_seconds':30.1,'score':.9}]
    out=project_all(words,g,44100)
    assert len(out)==2 and out[0]['original_word']==words[0] and out[0]['source_start_seconds']==4.9
    assert all(x['inside_submitted_window'] is False for x in out)
    checks.append('every_word_and_outside_window_uncertainty_retained')
    for key in ('source','voice','model','request'):
        try:validate_binding({key:'a'},{key:'b'})
        except ValueError:pass
        else:raise AssertionError('Changed identity admitted')
    checks.append('changed_source_voice_model_request_refused')
    try:F.first_reference(b'word_start,word_end,line_end\n1,2,nan\n',predictions_sealed=False)
    except ValueError:pass
    else:raise AssertionError('Premature reference parse admitted')
    checks.append('reference_before_prediction_seal_refused')
    voice={'frame_centers_seconds':[i/70 for i in range(141)],'author_smoothed_scores':[.1]*141}
    voice['author_smoothed_scores'][14:21]=[.9]*7;voice['author_smoothed_scores'][70:100]=[.9]*30
    assert N.first_positive(voice,8000,16000,16000)=={'start_frame':1600,'end_frame':2400}
    checks.append('earliest100ms_event_not_later_sustained')
    print(json.dumps({'software_controls':checks,'models_audio_or_engine_calls':0}))

def baseline(work,C):
    meta=api('actions/artifacts/'+str(BASELINE['artifact']));run=api('actions/runs/'+str(BASELINE['run']))
    if (meta['workflow_run']['id']!=BASELINE['run'] or meta['workflow_run']['head_sha']!=BASELINE['head']
       or meta['size_in_bytes']!=BASELINE['bytes'] or meta['digest']!='sha256:'+BASELINE['sha256'] or meta['expired']
       or run['head_sha']!=BASELINE['head'] or run['run_attempt']!=1 or run['conclusion']!='success'):
        raise ValueError('Frozen historical A identity differs')
    archive=work/'HISTORICAL-AB-ORIGINAL.zip'
    with archive.open('xb') as stream:
        result=subprocess.run(['gh','api','repos/ahmadmhdnabilalzain-bot/djai-engine/actions/artifacts/'+str(BASELINE['artifact'])+'/zip'],stdout=stream,stderr=subprocess.PIPE,timeout=120)
    if result.returncode or archive.stat().st_size!=BASELINE['bytes'] or sha(archive)!=BASELINE['sha256']:raise ValueError('Historical archive download/identity failed')
    selected={}
    with zipfile.ZipFile(archive) as z:
        if len(z.infolist())!=368 or len(set(z.namelist()))!=368 or z.testzip() is not None:raise ValueError('Original368 member CRC/inventory differs')
        for name,h in BASELINE_MEMBERS.items():
            raw=z.read(name)
            if len(raw)>MAX_LEAF or hashlib.sha256(raw).hexdigest()!=h:raise ValueError('Original A member differs')
            selected[name.rsplit('/',1)[1]]=json.loads(raw)
    write(work/'HISTORICAL-A.json',{'identity':BASELINE,'parsed_members':BASELINE_MEMBERS,
      'scored_summary_or_human_reference_parsed':False,'selected':selected})
    return selected

def run(root,work,reference_metrics):
    source=source_check(root);versions();work.mkdir(parents=True,exist_ok=False)
    write(work/'SOURCE-INVENTORY.json',source)
    C=load(root/'development/natural-intro-corpus-current/driver.py','original_acquisition')
    F=load(root/'development/jamendolyrics-first-cue/runner.py','original_reference')
    N=load(root/'development/acoustic-phrase-anchor-natural-regression/runner.py','original_positive')
    catalog=json.loads((root/CATALOG).read_bytes());row=next(x for x in catalog['references'] if x['case_id']=='case01')
    proofs={str(root/name):h for name,h in source['sha256'].items()};started=time.monotonic();deadline=started+600
    result={'status':'started','case_id':'case01','head':source['head'],'source_parent':PARENT,
      'source_parent_full_CI_qualification':'pending','fixed_denominator':1,'known_exposed_development_case':True,
      'model_calls':{'original_voice':0,'context_ASR':0},'production_cue_changed':False,
      'audio_returned':False,'professional_or_musical_qualified':False,'earlier_voice_veto_removed':False}
    def guard():
        for name,h in proofs.items():
            if sha(name)!=h:raise ValueError('Bound source/input changed')
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError('Original shared600s diagnostic allowance exhausted')
        return min(600,remaining)
    def retain(path):
        value={'path':str(path),'sha256':sha(path),'bytes':path.stat().st_size};proofs[str(path)]=value['sha256'];return value
    stage='rights_admission'
    try:
        if row['known_embedded_rights_conflict'] is not None:raise ValueError('Known rights conflict refused before media')
        rights=work/'publisher.csv';C.acquire(catalog['publisher_csv']['url'],rights,MAX_LEAF);F.bound(rights,catalog['publisher_csv']);retain(rights)
        import csv,io
        matches=[x for x in csv.DictReader(io.StringIO(rights.read_text(encoding='utf8'))) if x['Filepath']==row['publisher_key_value']]
        if len(matches)!=1 or F.family(matches[0]['LicenseType'])!=row['license_family']:raise ValueError('Publisher rights family differs')
        result['rights']={'family':row['license_family'],'version':None,'edited_audio_delivery_authorized':False,'publisher_sha256':sha(rights),'attribution':row['attribution']}
        stage='source_acquisition_and_identity'
        media=work/'source.mp3';C.acquire(row['audio']['url'],media,40*1024**2);F.bound(media,row['audio']);result['source_reference']=retain(media)
        result['encoded_geometry']=C.probe(media,minimum=90,maximum=600)
        stage='historical_A_identity'
        previous=baseline(work,C);guard()
        oldcase=previous['CASE-SUMMARY.json'];old=previous['A_original-0-OBSERVED.json']
        validate_binding(row['audio']['sha256'],oldcase['source_reference']['sha256'])
        import numpy as np
        import soundfile as sf
        from djai.audio import decode_file,native_decoded_timeline
        from djai.jobs import run_worker
        from djai.veracity_model import installed_veracity_model
        from djai.turbo_int8_model import installed_turbo_int8_model
        stage='native_clock_and_installed_models'
        result['installed_models']={'voice':installed_veracity_model(),'words':installed_turbo_int8_model()}
        clock=native_decoded_timeline(media,expected_sha256=row['audio']['sha256'])['source_timeline']
        validate_binding({k:clock[k] for k in ('frames','sample_rate_hz','channels')},
                         {k:oldcase['native_decoded_clock']['source_timeline'][k] for k in ('frames','sample_rate_hz','channels')})
        stage='original_voice_worker'
        result['native_source_clock']=clock;result['model_calls']['original_voice']+=1
        voice=run_worker(media,work/'voice',module='djai.veracity_activity_worker',result_name='voice-activity.json',parameters={},timeout_seconds=guard(),memory_mib=3072)
        validate_binding(row['audio']['sha256'],voice['source_sha256']);validate_binding(clock,voice['source_timeline'])
        validate_binding(result['installed_models']['voice'],voice['model'])
        write(work/'ORIGINAL-VOICE.json',voice);retain(work/'ORIGINAL-VOICE.json')
        stage='earliest_positive_and_original_context'
        earliest=N.first_positive(voice,clock['sample_rate_hz'],clock['frames'],clock['frames'])
        result['earliest_original_positive_event']=earliest
        if earliest is None:raise ValueError('No measured original positive event; no later/fallback search')
        full=work/'original-16k.wav';decode_file(media,full,sample_rate=RATE,channels=1);retain(full)
        info=sf.info(full)
        if info.samplerate!=RATE or info.channels!=1 or info.subtype!='FLOAT' or abs(info.frames/RATE-clock['frames']/clock['sample_rate_hz'])>.02:raise ValueError('Full original16k/native clock mismatch')
        g=window_geometry(earliest['start_frame'],clock['sample_rate_hz'],info.frames);result['context_geometry']=g
        clip=work/'context.wav'
        with sf.SoundFile(full) as reader:
            reader.seek(g['start_frame_16k']);samples=reader.read(g['end_frame_16k']-g['start_frame_16k'],dtype='float32')
        if len(samples)!=g['end_frame_16k']-g['start_frame_16k'] or not np.isfinite(samples).all():raise ValueError('Complete finite unaltered context slice required')
        with sf.SoundFile(clip,mode='x',samplerate=RATE,channels=1,subtype='FLOAT') as writer:writer.write(samples)
        with sf.SoundFile(clip) as reader:
            saved=reader.read(dtype='float32')
        if saved.tobytes()!=samples.tobytes():raise ValueError('Saved context does not equal source FLOAT32 slice')
        result['context_input']=retain(clip);result['context_input']['source_slice_pcm_sha256']=hashlib.sha256(samples.tobytes()).hexdigest()
        stage='context_ASR_worker'
        result['model_calls']['context_ASR']+=1
        observed=run_worker(clip,work/'probe',module='djai.turbo_probe_worker',result_name='turbo-probe.json',parameters={'checkpoint_profile':'prequantized-int8'},timeout_seconds=guard(),memory_mib=3072)
        stage='decoder_identity_and_clock_projection'
        validate_binding(result['context_input']['sha256'],observed['source_sha256'])
        validate_binding(DECODING,observed['configuration']['decoding_parameters'])
        validate_binding(result['installed_models']['words'],observed['model']);validate_binding(old['model'],observed['model'])
        if observed['canonical']['frames']!=len(samples) or observed['canonical']['sample_rate_hz']!=RATE:raise ValueError('Local probe clock differs from supplied exact slice')
        write(work/'CONTEXT-OBSERVED.json',observed);retain(work/'CONTEXT-OBSERVED.json')
        # Raw/rejected decoder output stays intact in this whole original report.
        words=[w for s in observed['accepted_segments'] for w in s['words']]
        result['projected_every_accepted_word']=project_all(words,g,clock['sample_rate_hz'])
        result['accepted_word_count']=len(words);result['historical_A_accepted_words']=[w for s in old['accepted_segments'] for w in s['words']]
        result['first_accepted_word_kind']='Accepted-segment estimate; may be caption/non-lyrical, not confirmed first lyric'
        result['bounded_raw_segment_diagnostics_retained']=True
        result['decoder_diagnostic_limits']=observed['decoder_diagnostics']['diagnostic_policy']
        stage='final_source_and_model_integrity'
        result['no_score_filter_applied']=True
        validate_binding(result['installed_models']['voice'],installed_veracity_model())
        validate_binding(result['installed_models']['words'],installed_turbo_int8_model())
        guard();result['status']='diagnostic_completed'
    except Exception as error:
        result.update(status='failed',failed_stage=stage,error_type=type(error).__name__,reason='Bounded diagnostic refused/failed; original stage outputs retained')
    finally:
        result['elapsed_seconds']=time.monotonic()-started;result['effective_case_limit_seconds']=600
        write(work/'PREDICTION.json',result)
        files={str(f.relative_to(work)):sha(f) for f in work.rglob('*') if f.is_file() and f.suffix in ('.json','.log','.txt')}
        write(work/'PREDICTION-SEALED.json',{'head':source['head'],'case_id':'case01','files':files,'reference_parsed':False})
    seal=sha(work/'PREDICTION-SEALED.json');score={'status':'not_requested'}
    integrity=True
    try:
        for name,h in files.items():validate_binding(h,sha(work/name))
    except Exception as error:
        integrity=False;result['status']='prediction_integrity_failed'
        score={'status':'refused_changed_prediction','error_type':type(error).__name__}
    if reference_metrics and integrity:
        try:
            ref=work/'reference.csv';C.acquire(row['word_annotation']['url'],ref,MAX_LEAF);F.bound(ref,row['word_annotation'])
            human=F.first_reference(ref.read_bytes(),predictions_sealed=True)
            projected=result.get('projected_every_accepted_word',[])
            score={'status':'available' if projected else 'no_accepted_word','reference_sha256':sha(ref),'human_first_word':human,
              'scope':'Known lexical proxy, not phonation; encoded/player/native delay uncalibrated; no GT input/fit',
              'first_accepted_signed_proxy_error_seconds':None if not projected else projected[0]['source_start_seconds']-human['start_seconds']}
        except Exception as error:
            score={'status':'reference_unavailable','error_type':type(error).__name__,'prediction_rewritten':False}
    try:
        validate_binding(seal,sha(work/'PREDICTION-SEALED.json'))
        for name,h in files.items():validate_binding(h,sha(work/name))
    except Exception as error:
        result['status']='prediction_integrity_failed'
        score={'status':'refused_changed_prediction','error_type':type(error).__name__}
    write(work/'SUMMARY.json',{'head':source['head'],'source_parent':PARENT,'source_parent_full_CI_qualification':'pending',
      'case_id':'case01','status':result['status'],'fixed_denominator':1,'prediction_seal_sha256':seal,'score':score,
      'model_calls':result['model_calls'],'audio_returned':False,'production_cue_changed':False,
      'professional_or_musical_qualified':False,'merge_clearance':False,
      'limits':['Known exposed Englishn1 diagnostic, not unseen validation or catalogue readiness.',
       'Historical A is not a newly paired repeat; frontend/model identity is checked but runtime numerical determinism is not proved.',
       'First positive scores are uncalibrated presence evidence. No short-event deletion or earlier-vocal veto exemption.',
       'Window origin/word projection are estimated clocks, not verified first phonation, lyrics or bar cues.',
       'All accepted words remain. Rejected/internal-skip segment diagnostics retain original worker bounds/truncation fields; complete rejected word arrays are not claimed.',
       'No audio delivery; exact licence version unconfirmed. No separation, rhythm, render, new model/provider or retry.']})
    export=work/'export';export.mkdir();total=0;copied=[]
    leaves=[f for f in sorted(work.rglob('*')) if f.is_file() and export not in f.parents and f.suffix in ('.json','.log','.txt','.csv')]
    try:
        for f in leaves:
            size=f.stat().st_size
            if size>MAX_LEAF or total+size>MAX_METADATA:raise ValueError('Original4MiB leaf/64MiB metadata cap exceeded')
            target=export/f.relative_to(work);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,target);total+=size
            copied.append(str(f.relative_to(work)))
    except Exception as error:
        # Pathless-of-host inventory, never exception text/private capability URLs.
        unreturned=[]
        for f in leaves:
            if str(f.relative_to(work)) in copied:continue
            try:size=f.stat().st_size
            except OSError:size=None
            unreturned.append({'relative_path':str(f.relative_to(work)),'bytes':size})
        write(work/'EXPORT-FAILURE.json',{'status':'metadata_export_failed','failed_stage':'metadata_export',
          'error_type':type(error).__name__,'exported_metadata_bytes':total,'exported_relative_paths':copied,
          'unreturned_leaf_count':len(unreturned),'unreturned_leaves':unreturned[:256],
          'inventory_truncated':len(unreturned)>256,'leaf_limit_bytes':MAX_LEAF,'total_limit_bytes':MAX_METADATA,
          'limits_waived':False,'head':source['head'],'prediction_seal_sha256':seal})
        raise
    if result['status']!='diagnostic_completed':raise ValueError('Diagnostic execution not complete; retained failure is not a quality pass')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source-check',action='store_true');parser.add_argument('--setup-models',action='store_true');parser.add_argument('--self-check',action='store_true');parser.add_argument('--work-root',type=Path);parser.add_argument('--reference-metrics',action='store_true');args=parser.parse_args()
    root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root/'src'))
    if args.source_check:print(json.dumps(source_check(root)));return
    if args.setup_models:subset_setup(root);return
    if args.self_check:self_checks(root);return
    if args.work_root is None:parser.error('One owned work root required')
    if os.environ.get('APPROVED_SOURCE_SHA')!=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD']).decode().strip():raise ValueError('Exact human-approved source SHA required')
    run(root,args.work_root.resolve(),args.reference_metrics)

if __name__=='__main__':main()
