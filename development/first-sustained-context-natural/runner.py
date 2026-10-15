"""Two fixed natural requests; real reports preserved, no cue or reference hints."""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CASES=('case01','case02')
POLICY='first_sustained_context_v1'
CATALOG='development/jamendolyrics-first-cue/catalog.json'
MAX_LEAF=4*1024**2
MAX_METADATA=64*1024**2


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def atomic(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    staging=path.with_name(path.name+'.tmp')
    staging.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')
    staging.replace(path)


def pin():return json.loads((HERE/'SOURCE.json').read_bytes())


def bound(path,row):
    if Path(path).stat().st_size!=row['bytes'] or digest(path)!=row['sha256']:
        raise ValueError('Frozen source/helper/media binding changed')


def load(name,relative):
    path=ROOT/relative;spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    if Path(module.__file__).resolve()!=path.resolve(strict=True):raise ValueError('Helper origin changed')
    return module


def validate_parent_binding(source,head,parent):
    expected=source.get('parent')
    if not isinstance(expected,str) or re.fullmatch('[0-9a-f]{40}',expected) is None:
        raise ValueError('UNBOUND_PARENT: reviewed cue source and actual software prerequisite must be bound first')
    q=source.get('software_prerequisite',{})
    if q.get('status')!='ACTUAL_411_PASS':
        raise ValueError('UNBOUND_SOFTWARE_PREREQUISITE: actual current-head411 evidence is required')
    if (parent!=expected or head!=os.environ.get('GITHUB_SHA') or head!=os.environ.get('APPROVED_SOURCE_SHA')
            or q.get('head')!=expected or type(q.get('run_id')) is not int or q['run_id']<=0
            or q['run_id']!=q.get('required_run_id')
            or type(q.get('attempt')) is not int or q['attempt']<=0
            or type(q.get('artifact_id')) is not int or q['artifact_id']<=0
            or type(q.get('artifact_bytes')) is not int or q['artifact_bytes']<=0
            or not isinstance(q.get('artifact_sha256'),str)
            or re.fullmatch('[0-9a-f]{64}',q['artifact_sha256']) is None
            or q.get('expected_cases')!={'context':28,'sustained':28,'v2':16,'legacy':339,'total':411}):
        raise ValueError('Exact approved parent/software prerequisite binding is missing or differs')
    return q


def admit_source():
    source=pin()
    def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
    head=git('rev-parse','HEAD').decode().strip();parent=git('rev-parse','HEAD^').decode().strip()
    q=validate_parent_binding(source,head,parent)
    manifest_path=HERE/'SOURCE-MANIFEST.json';manifest=json.loads(manifest_path.read_bytes())
    if manifest['parent']!=parent:raise ValueError('New auxiliary source manifest parent differs')
    expected={'.github/workflows/first-sustained-context-natural.yml',*(str(HERE.relative_to(ROOT)/n).replace('\\','/')
        for n in ('runner.py','test_runner.py','SOURCE.json','README.md'))}
    if set(manifest['files'])!=expected or set(git('diff','--name-only',parent,head).decode().splitlines())!=expected|{manifest_path.relative_to(ROOT).as_posix()}:
        raise ValueError('Unexpected auxiliary change set')
    for name,row in manifest['files'].items():bound(ROOT/name,row)
    if git('diff','--name-only',parent,head,'--','src','tests').strip():raise ValueError('Natural job changed canonical source/tests')
    tracked=set(git('ls-tree','-r','--name-only',head).decode().splitlines())
    subjects=sorted(n for n in tracked if n.endswith('.py') and n.startswith(('src/','tests/')))
    if len(subjects)!=255 or sum(n.startswith('src/') for n in subjects)!=121:raise ValueError('Current121/134 epoch membership differs')
    epoch=source['source_epoch'];publication_path=ROOT/epoch['manifest_path'];bound(publication_path,epoch)
    publication=json.loads(publication_path.read_bytes());policy=json.loads((ROOT/'development/pyin-production-ci-candidate/POLICY.json').read_bytes())
    rows=publication['current_closure']
    if (epoch.get('active_source_test_count')!=len(subjects) or len(source['feature_files'])!=7
            or type(epoch.get('closure_count')) is not int or len(rows)!=epoch['closure_count']
            or publication['current_closure_count']!=len(rows) or len({r['path'] for r in rows})!=len(rows)
            or type(epoch.get('code_count')) is not int or len(publication['code_files'])!=epoch['code_count']):
        raise ValueError('Unbound or inconsistent derived current closure')
    current={row['path']:row for row in rows}
    for name in subjects:
        if name not in current:raise ValueError('Whole current255 epoch lacks an active source/test row')
        bound(ROOT/name,current[name])
    aliases=[]
    for row in rows:
        name=row['path'];target=name
        if name not in tracked:
            matches=[r for r in publication['replay_targets'] if r['path']==name]
            if not matches and name=='.runtime/discovery-retention262-actual/QUALIFIED.json':
                matches=[policy['automatic_discovery_production']['historical_replay']]
            if (not name.startswith('.runtime/') or not matches
                    or len({(r['bytes'],r['sha256'],r['publication_path']) for r in matches})!=1):
                raise ValueError('Historical alias lacks unique declared authority')
            witness=matches[0]
            if witness['path']!=name or (witness['bytes'],witness['sha256'])!=(row['bytes'],row['sha256']):
                raise ValueError('Historical alias witness differs')
            target=witness['publication_path'];aliases.append({'original':name,'declared_target':target})
        if target not in tracked:raise ValueError('Current closure target is not tracked')
        bound(ROOT/target,row)
    for name,row in source['feature_files'].items():bound(ROOT/name,row)
    for name,row in source['helper_files'].items():bound(ROOT/name,row)
    def api(endpoint):return json.loads(subprocess.check_output(['gh','api','repos/'+os.environ['GITHUB_REPOSITORY']+'/'+endpoint]))
    run=api('actions/runs/'+str(q['run_id']));artifact=api('actions/artifacts/'+str(q['artifact_id']))
    if (run.get('head_sha')!=parent or run.get('run_attempt')!=q['attempt'] or run.get('status')!='completed'
            or run.get('conclusion')!='success' or run.get('event')!='workflow_dispatch'
            or run.get('path')!='.github/workflows/first-sustained-context.yml'
            or artifact.get('expired') is not False or artifact.get('workflow_run',{}).get('id')!=q['run_id']
            or artifact['workflow_run'].get('head_sha')!=parent or artifact.get('size_in_bytes')!=q['artifact_bytes']
            or artifact.get('digest')!='sha256:'+q['artifact_sha256']):raise ValueError('Actual focused software prerequisite differs')
    subprocess.run(['git','diff','--check',parent,head],cwd=ROOT,check=True)
    return source,head,{'source_parent':parent,'whole_current_epoch_members':len(subjects),
        'current_closure_count':len(rows),'historical_aliases':aliases,'software_prerequisite':q,
        'musical_qualification':False}


def selected_rows(catalog):
    rows=[r for r in catalog.get('references',[]) if r.get('case_id') in CASES]
    if (catalog.get('fixed_denominator')!=6 or [r['case_id'] for r in rows]!=list(CASES)
            or len({r['audio']['sha256'] for r in rows})!=2
            or any(r['license_family']!='BY-SA' or r['license_version'] is not None
                   or r['known_embedded_rights_conflict'] is not None for r in rows)):
        raise ValueError('Fixed case01 English/case02 German processing scope changed')
    return rows


def invoke_once(C,case_id,source,case,environment,state):
    if case_id not in CASES or state.get('cli_invocations',0)!=0:raise ValueError('Exactly one canonical CLI invocation per fixed case')
    state['cli_invocations']=1
    command=[sys.executable,'-m','djai','prepare-intro',str(source),'--cue-policy','first_sustained_phrase',
        '--vocal-anchor-policy',POLICY,'--output',str(case/'output'),'--headroom-policy','final_peak_minus3_v1',
        '--vocal-pickup-policy','preserve_bounded_pickup','--export-mp3']
    atomic(case/'INVOCATION.json',{'case_id':case_id,'argv':command,'canonical_CLI_invocations':1,
        'complete_request_seconds':1800,'observer_seconds':1950,'reference_or_language_hints':False})
    result,execution=C.run_cli(command,case,environment)
    if result is not None:atomic(case/'public-result.json',result)
    state['execution']=execution
    if result is None:state.update(status='failed',failure_stage='engine')
    elif result.get('preparation_status')=='unsupported':
        state.update(status='refused',reason=result.get('selection',{}).get('reason') or result.get('reason'),
                     failure_stage='policy_selection',rendered=False)
    elif result.get('preparation_status')!='prepared_experimental':raise ValueError('Unexpected canonical preparation status')
    return result


def refusal_context(case,source,result):
    """Posthoc diagnostic only: never replaces production admission or ASR."""
    record={'diagnostic_only_not_vocal_entry_admission':True,'used_to_retry_or_change_cue':False,
        'selection_reason':None if result is None else result.get('selection',{}).get('reason')}
    try:
        entries=[json.loads(p.read_bytes()) for p in (case/'output/analysis').rglob('intro.json')]
        entries=[r for r in entries if r.get('evidence_kind')=='corroborated_vocal_phrase' and r.get('source_sha256')==digest(source)]
        if len(entries)!=1:raise ValueError('No unique complete original vocal-entry report')
        evidence=entries[0];path=Path(evidence['reports']['voice']['path'])
        if case not in path.parents or path.resolve(strict=True)!=path or digest(path)!=evidence['reports']['voice']['sha256']:
            raise ValueError('Original raw voice source binding differs')
        from djai.intro_worker import voice_intervals
        from djai.intro_selection import sustained_phrase_groups
        rate,frames=evidence['sample_rate_hz'],evidence['frames'];end=evidence['transcription']['coverage_end_frame']
        events=voice_intervals(json.loads(path.read_bytes()),rate,frames,end,retain_short_positive=True)
        record.update(status='replayed_original_raw_events',source_sha256=evidence['source_sha256'],
            voice_report_sha256=digest(path),all_positive_intervals=events,original_transcription=evidence['transcription'],
            original_report_references=evidence['reports'],word_context_policy=evidence.get('word_context_policy'),
            context_report_replacement_not_independently_replayed_in_refusal_diagnostic=True)
        try:record['grouping']=sustained_phrase_groups(events,rate,frames,end)
        except ValueError as error:record['grouping']={'status':'unsupported','reason':str(error)}
    except (OSError,ValueError,KeyError,TypeError) as error:
        record.update(status='diagnostic_unavailable',error_type=type(error).__name__)
    atomic(case/'posthoc-refusal-context.json',record)


def retain_metadata(C,case,destination,total):
    """No audio/weights returned; bounded raw reports and failures remain exact."""
    destination.mkdir(parents=True,exist_ok=False);files={}
    for path in sorted(case.rglob('*')):
        if not path.is_file() or path.suffix.lower() not in ('.json','.log','.txt'):continue
        C.within(path,case);size=path.stat().st_size
        if size>MAX_LEAF or total[0]+size>MAX_METADATA:
            atomic(destination/'RETENTION-FAILURE.json',{'status':'failed','relative_path':path.relative_to(case).as_posix(),
                'bytes':size,'retained_bytes_before_refusal':total[0],'file_limit':MAX_LEAF,'total_limit':MAX_METADATA})
            raise ValueError('Original metadata retention bound exceeded; no complete-evidence claim')
        relative=path.relative_to(case);C.copy_checked(path,destination/relative,case);total[0]+=size
        files[relative.as_posix()]={'bytes':size,'sha256':digest(path)}
    atomic(destination/'RETURN-MANIFEST.json',{'files':files,'audio_returned':False,'weights_returned':False})
    return files


def seal_predictions(case_rows,seals,path):
    if [r['case_id'] for r in case_rows]!=list(CASES) or len(seals)!=2:
        raise ValueError('Both fixed terminal predictions must exist before reference access')
    if any(r.get('status') not in ('failed','refused','acquisition_failure','rendered_engineering_only') for r in case_rows):
        raise ValueError('Nonterminal prediction cannot open the reference barrier')
    if [r.get('case_id') for r in seals]!=list(CASES) or any(not isinstance(r.get('prediction_files'),dict) for r in seals):
        raise ValueError('Terminal seal identities must bind both fixed cases in order')
    atomic(path,{'fixed_denominator':2,'cases':seals,'reference_parsed':False})
    return digest(path)


def references_after_seal(C,B,rows,case_rows,seal,expected,folder):
    if not seal.is_file() or digest(seal)!=expected:raise ValueError('Both predictions must be sealed before reference acquisition')
    value=json.loads(seal.read_bytes())
    if (value.get('fixed_denominator')!=2 or [r['case_id'] for r in value.get('cases',[])]!=list(CASES)
            or [r.get('case_id') for r in rows]!=list(CASES) or [r.get('case_id') for r in case_rows]!=list(CASES)):
        raise ValueError('Reference barrier does not bind both fixed predictions')
    for entry in value['cases']:
        owner=seal.parent/'cases'/entry['case_id']
        for relative,expected_hash in entry['prediction_files'].items():
            path=owner/relative
            if owner not in path.resolve(strict=True).parents or digest(path)!=expected_hash:
                raise ValueError('Original terminal prediction changed before reference acquisition')
    scores=[]
    for row,status in zip(rows,case_rows):
        score={'case_id':row['case_id'],'engine_status':status['status'],'scope':'human first lexical word proxy, not first sustained phrase or first phonation'}
        try:
            path=folder/(row['case_id']+'.csv');C.acquire(row['word_annotation']['url'],path,MAX_LEAF);B.bound(path,row['word_annotation'])
            truth=B.first_reference(path.read_bytes(),predictions_sealed=True)
            score.update(status='post_prediction_reference_available',reference_sha256=digest(path),human_first_word=truth,
                         frame_or_delay_fitted=False,lead_phrase_accuracy_claimed=False)
        except (OSError,ValueError,KeyError) as error:score.update(status='reference_unavailable',error_type=type(error).__name__)
        scores.append(score)
    if digest(seal)!=expected:raise ValueError('Prediction seal changed during reference scoring')
    return scores


def context_mapping(N,result):
    """Invoke the independent contextual consumer explicitly; never fall back to v1."""
    mapping=N.context_phrase_mapping(result)
    activity=result['selection']['cue_selection']['vocal_activity']
    if (mapping.get('status')!='passed_context_phrase_mapping_v1'
            or result.get('vocal_anchor_policy')!=POLICY
            or activity.get('schema')!='first-sustained-context-anchor-v1'
            or activity.get('evidence_kind')!='first_sustained_context_phrase'
            or activity.get('global_ASR_erased') is not False
            or activity.get('outside_cut_global_ASR_is_diagnostic') is not True
            or 'first_word' in activity):
        raise ValueError('Explicit contextual native mapping/global-ASR retention differs')
    return mapping


def audit_rendered(C,N,A,result,source,case):
    if result['source_sha256']!=digest(source) or result.get('professional_qualified') is not False:raise ValueError('Rendered source/quality binding differs')
    C.verify_dependencies(result['dependencies_sha256'],case,(ROOT/'models').resolve(strict=True))
    full,intro,preview=[C.within(result['audio'][k],case) for k in ('full','intro','preview')]
    for path in (full,intro,preview):
        if digest(path)!=result['output_sha256'][path.name]:raise ValueError('Saved WAV changed')
    separates=[json.loads(p.read_bytes()) for p in (case/'output').rglob('separation.json')]
    separates=[r for r in separates if r.get('source_sha256')==digest(source)]
    if len(separates)!=1:raise ValueError('Unique original canonical separation is required')
    canonical=C.within(separates[0]['canonical_path'],case)
    options=argparse.Namespace(source_status='published_current',headroom_policy='final_peak_minus3_v1',
                              vocal_pickup_policy='preserve_bounded_pickup',current_source_path=str(source))
    gain=C.verify_output_policy(result,options,full);construction=result['construction']
    audit=A.audit_intro(full,intro,canonical,result['cue_source_frame'],construction['phrase_frames'],
                        construction['final_bar_start_frame'],body_gain_linear=gain)
    atomic(case/'independent-PCM-audit.json',audit);C.verify_audit_association(audit,result,full,intro,canonical,gain,uniform=True)
    atomic(case/'eight-bar-geometry.json',C.eight_geometry(result,intro))
    mapping=context_mapping(N,result);atomic(case/'independent-context-mapping.json',mapping)
    activity=result['selection']['cue_selection']['vocal_activity']
    manifests=[json.loads(p.read_bytes()) for p in (case/'output/analysis').rglob('intro.json')]
    evidence=[r for r in manifests if r.get('evidence_kind')=='corroborated_vocal_phrase' and r.get('source_sha256')==digest(source)]
    if len(evidence)!=1 or activity['original_transcription']!=evidence[0]['transcription']:raise ValueError('Real original ASR changed or missing')
    if result.get('vocal_anchor_policy')!=POLICY or 'first_word' in activity:raise ValueError('Context policy was relabeled or a first word invented')
    phrase=activity['phrase_context'];reference=evidence[0]['reports']['phrase_context']
    if (reference!={'path':phrase['report_path'],'sha256':phrase['report_sha256']}
            or evidence[0].get('word_context_policy')!=POLICY):raise ValueError('Additional original context report association differs')
    from djai.intro_preparation import verify_intro_publication,audit_intro_handoff
    from djai.quality import loudness,_decoded_sample_peak
    import soundfile as sf
    verify_intro_publication(result,full.parent,source)
    handoff=audit_intro_handoff(full,result['cue_output_frame']);atomic(case/'fresh-handoff.json',handoff)
    if handoff['status']!='passed_engineering_policy':raise ValueError('Fresh handoff failed')
    meters={}
    for path in (full,intro,preview):
        meters[path.name]=loudness(path,sf.info(path).duration)
        if meters[path.name].get('status')!='measured' or meters[path.name].get('true_peak_dbfs',math.inf)>-3:raise ValueError('Fresh WAV peak failed')
    mp3=C.within(result['audio']['mp3'],case)
    if digest(mp3)!=result['output_sha256'][mp3.name]:raise ValueError('Saved MP3 changed')
    decoded=_decoded_sample_peak(mp3);meters['mp3']=loudness(mp3,decoded['frames']/decoded['sample_rate_hz'])
    if (meters['mp3'].get('status')!='measured' or meters['mp3'].get('true_peak_dbfs',math.inf)>-3
            or decoded['sample_peak_linear']>10**(-3/20) or decoded['frames']!=sf.info(full).frames
            or decoded['sample_rate_hz']!=sf.info(full).samplerate):raise ValueError('Fresh MP3 peak/native geometry failed')
    atomic(case/'fresh-output-meters.json',{'meters':meters,'mp3_decode':decoded})
    return {'physical_audit_passed':True,'context_mapping_passed':True,
        'selected_group_index':activity['voice_grouping']['selected_group_index'],
        'first_positive_source_frame':activity['voice_grouping']['first_positive_event']['start_frame'],
        'selected_sustained_onset_source_frame':activity['onset_frame'],
        'native_source_timeline':activity['raw_voice_context']['native_source_timeline'],
        'first_phonation_or_lead_vocal_qualified':False}


def run(work,reference_metrics):
    source,head,admission=admit_source()
    catalog=json.loads((ROOT/CATALOG).read_bytes());rows=selected_rows(catalog)
    C=load('context_original_corpus_helpers','development/natural-intro-corpus-current/driver.py')
    B=load('context_original_reference_helpers','development/jamendolyrics-first-cue/runner.py')
    N=load('context_independent_native_consumer','development/acoustic-phrase-anchor-natural-regression/runner.py')
    A=load('context_original_PCM_auditor','development/automatic-reviewer-candidate/independent_audit.py')
    owned=set(source['feature_files'])|set(source['helper_files'])|{CATALOG}
    inventory=lambda:{n:digest(ROOT/n) for n in sorted(owned)}
    before=inventory()
    def prove():
        C.verify_git_source(ROOT,head)
        if inventory()!=before:raise ValueError('Current source/helper/catalogue changed')
    work=Path(work).absolute()
    if work.exists() or work.is_symlink() or shutil.disk_usage(work.parent).free<13*1024**3:raise ValueError('Fresh work root/13GiB reservation required')
    work.mkdir();export=work/'export';export.mkdir();(work/'cases').mkdir();(work/'references').mkdir()
    atomic(export/'CONFIGURATION.json',{'head':head,'admission':admission,'fixed_cases':list(CASES),
        'workers':1,'cue_policy':'first_sustained_phrase','vocal_anchor_policy':POLICY,
        'complete_request_seconds':1800,'observer_seconds':1950,'metadata_only':True,'musical_qualification':False})
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src'),DJAI_CORPUS_REPOSITORY=str(ROOT),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    C.preflight_interpreter(Path(sys.executable),ROOT,C.interpreter_identity(Path(sys.executable))[1])
    sys.path.insert(0,str(ROOT/'src'))
    from djai.models import installed_model
    from djai.stem_model import installed_stem_model
    from djai.structure_model import installed_structure_model
    from djai.intro_worker import installed_vocal_entry_models
    rhythm,stems,structure=installed_model(),installed_stem_model(),installed_structure_model()
    if rhythm is None or stems is None or structure is None:raise ValueError('Same approved installed models required')
    voice,words,_,_,backend=installed_vocal_entry_models()
    if backend!='turbo-int8':raise ValueError('Frozen original Turbo backend is required; no fallback model substitution')
    atomic(export/'MODEL-INVENTORY.json',{'rhythm':C.checkpoint_inventory(rhythm),'stems':C.checkpoint_inventory(stems),
        'structure':structure,'voice':voice,'words':words,'backend':backend})
    publisher=work/'publisher.csv';C.acquire(catalog['publisher_csv']['url'],publisher,MAX_LEAF);B.bound(publisher,catalog['publisher_csv'])
    publisher_rows=list(csv.DictReader(io.StringIO(publisher.read_text(encoding='utf-8-sig'))))
    results=[];seals=[];seen=set()
    for row in rows:
        prove();case=work/'cases'/row['case_id'];case.mkdir();audio=case/'source.mp3'
        status={'case_id':row['case_id'],'status':'acquiring','cli_invocations':0,'musical_qualified':False}
        try:
            rights=[r for r in publisher_rows if r[catalog['publisher_key_column']]==row['publisher_key_value']]
            if len(rights)!=1 or B.family(rights[0]['LicenseType'])!=row['license_family']:raise ValueError('Publisher rights identity changed')
            atomic(case/'rights.json',{'publisher_row':rights[0],'publisher_sha256':digest(publisher),'delivery_authorized':False})
            C.acquire(row['audio']['url'],audio,40*1024**2);B.bound(audio,row['audio'])
            if digest(audio) in seen:raise ValueError('Distinct source identity required')
            seen.add(digest(audio));status['source_sha256']=digest(audio)
            atomic(case/'source-geometry.json',C.probe(audio,minimum=90,maximum=600));status['status']='engine'
            result=invoke_once(C,row['case_id'],audio,case,env,status)
            if result is not None and result.get('preparation_status')=='prepared_experimental':
                status.update(audit_rendered(C,N,A,result,audio,case),status='rendered_engineering_only')
            else:refusal_context(case,audio,result)
        except Exception as error:
            status.update(status='acquisition_failure' if status['status']=='acquiring' else 'failed',
                error_type=type(error).__name__,failure_stage=status.get('failure_stage','engine_or_audit'))
        finally:
            if audio.exists() and status.get('source_sha256') and digest(audio)!=status['source_sha256']:raise ValueError('Actual source changed')
            prove();atomic(case/'CASE-SUMMARY.json',status)
            files={p.relative_to(case).as_posix():digest(p) for p in sorted(case.rglob('*')) if p.is_file() and p.suffix.lower() in ('.json','.log','.txt')}
            seals.append({'case_id':row['case_id'],'prediction_files':files});results.append(status)
    for status in results:
        if status.get('source_sha256') and digest(work/'cases'/status['case_id']/'source.mp3')!=status['source_sha256']:
            raise ValueError('Original case source changed before prediction sealing')
    seal=work/'BOTH-PREDICTIONS-SEALED.json';seal_hash=seal_predictions(results,seals,seal)
    scores=references_after_seal(C,B,rows,results,seal,seal_hash,work/'references') if reference_metrics else []
    for entry in seals:
        case=work/'cases'/entry['case_id']
        if any(digest(case/name)!=sha for name,sha in entry['prediction_files'].items()):raise ValueError('Sealed prediction changed')
    prove();C.copy_checked(seal,export/seal.name,work)
    if reference_metrics:
        for path in sorted((work/'references').glob('*.csv')):
            if path.name not in {c+'.csv' for c in CASES} or path.stat().st_size>MAX_LEAF:
                raise ValueError('Unexpected or oversized post-seal reference metadata')
            C.copy_checked(path,export/'references'/path.name,work)
    total=[sum(p.stat().st_size for p in export.rglob('*') if p.is_file())];retention=[]
    for row in rows:
        try:
            retain_metadata(C,work/'cases'/row['case_id'],export/'evidence'/row['case_id'],total)
            retention.append({'case_id':row['case_id'],'status':'complete'})
        except (OSError,ValueError) as error:retention.append({'case_id':row['case_id'],'status':'failed','error_type':type(error).__name__})
    engineering=all(r['status']=='rendered_engineering_only' for r in results) and all(r['status']=='complete' for r in retention)
    summary={'status':'completed_diagnostic','head':head,'policy':POLICY,'fixed_denominator':2,'selected_known_cases':list(CASES),'cases':results,'reference_scores':scores,
        'prediction_seal_sha256':seal_hash,'retention':retention,
        'engineering_passed':engineering,'regression_engineering_passed':engineering,
        'audio_returned':False,'musical_or_professional_qualified':False,'first_phonation_or_lead_vocal_qualified':False}
    atomic(export/'SUMMARY.json',summary)
    if any(p.stat().st_size>MAX_LEAF for p in export.rglob('*') if p.is_file()) or sum(p.stat().st_size for p in export.rglob('*') if p.is_file())>MAX_METADATA:
        raise ValueError('Complete compact return exceeds original metadata bounds')
    prove()
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-root',type=Path,required=True);parser.add_argument('--reference-metrics',action='store_true')
    args=parser.parse_args();summary=run(args.work_root,args.reference_metrics)
    print(json.dumps(summary));return 0


if __name__=='__main__':raise SystemExit(main())
