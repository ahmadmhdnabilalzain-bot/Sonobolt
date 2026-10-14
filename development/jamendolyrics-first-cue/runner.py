"""Six fixed public sources through the unchanged intro engine; references only afterward."""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

PARENT='03af27c8cbc09c3c9e008c934ac7973e4816e5e8'
QUALIFIED='8994e3b9d9f7501951bf69232c6539e4cd85d370'
PATHS={'.github/workflows/jamendolyrics-first-cue.yml','development/jamendolyrics-first-cue/runner.py','development/jamendolyrics-first-cue/catalog.json'}
MAX_METADATA=64*1024**2


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


def family(value):
    normalized=value.strip().upper().removeprefix('CC ').replace(' ','')
    if normalized not in {'BY','BY-SA'}:raise ValueError('Only frozen BY/BY-SA families; no NC/ND/version inference')
    return normalized


def bound(path,row):
    if Path(path).stat().st_size!=row['bytes'] or digest(path)!=row['sha256']:
        raise ValueError('Pinned reference/source bytes differ')


def first_reference(raw,*,predictions_sealed):
    if not predictions_sealed:raise ValueError('All-six prediction seal required before reference timing parsing')
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if reader.fieldnames!=['word_start','word_end','line_end']:raise ValueError('Original word CSV header differs')
    rows=list(reader)
    if not rows:raise ValueError('Empty reference annotation')
    # Original manual-word CSV has numeric word_start/word_end/line_end; no word text.
    first=None
    for row in rows:
        if set(row)!=set(reader.fieldnames) or any(v is None for v in row.values()):raise ValueError('Malformed original word row')
        start,end=float(row['word_start']),float(row['word_end'])
        if not math.isfinite(start) or not math.isfinite(end) or not 0<=start<end:
            raise ValueError('Invalid original word timing')
        if first is None:first={'start_seconds':start,'end_seconds':end}
    if first is None:raise ValueError('No original annotated word')
    return first


def self_checks():
    checks=[]
    for value in ('BY-NC','BY-ND'):
        try:family(value)
        except ValueError:checks.append('refuse-'+value)
        else:raise AssertionError('Restricted licence admitted')
    try:first_reference(b'word_start,word_end,line_end\n1,2,nan\n',predictions_sealed=False)
    except ValueError:checks.append('unsealed-reference-refused')
    else:raise AssertionError('Reference barrier bypassed')
    try:first_reference(b'word_start,word_end,line_end\n2,1,nan\n',predictions_sealed=True)
    except ValueError:checks.append('reversed-reference-refused')
    else:raise AssertionError('Invalid timing accepted')
    assert first_reference(b'word_start,word_end,line_end\n1.125,1.75,nan\n',predictions_sealed=True)=={'start_seconds':1.125,'end_seconds':1.75}
    checks.append('unaltered-numeric-reference')
    return checks


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-root',type=Path)
    parser.add_argument('--self-check',action='store_true')
    args=parser.parse_args()
    if args.self_check:
        print(json.dumps({'software_controls':self_checks(),'models_audio_or_engine_calls':0}));return 0
    if args.work_root is None:raise ValueError('Fresh exclusive work root required')
    root=Path(__file__).resolve().parents[2];here=Path(__file__).parent
    catalog=json.loads((here/'catalog.json').read_bytes())
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if head!=os.environ.get('GITHUB_SHA') or head!=os.environ.get('APPROVED_SOURCE_SHA'):
        raise ValueError('Exact approved source required')
    if subprocess.check_output(['git','rev-parse','HEAD^'],cwd=root,text=True).strip()!=PARENT:
        raise ValueError('Exact auxiliary parent required')
    subprocess.run(['git','merge-base','--is-ancestor',QUALIFIED,PARENT],cwd=root,check=True)
    if set(subprocess.check_output(['git','diff','--name-only',PARENT,head],cwd=root,text=True).splitlines())!=PATHS:
        raise ValueError('Unexpected auxiliary changes')
    if subprocess.check_output(['git','diff','--name-only',QUALIFIED,head,'--','src','tests'],cwd=root,text=True).strip():
        raise ValueError('Original application/tests changed')
    subprocess.run(['git','diff','--check',PARENT,head],cwd=root,check=True)
    for name,row in catalog['reused_files'].items():bound(root/name,row)
    C=load(root/'development/natural-intro-corpus-current/driver.py','original_corpus_helpers')
    auditor_path=root/'development/automatic-reviewer-candidate/independent_audit.py'
    observer=load(auditor_path,'original_independent_audit')
    def inventory():
        return {str(f.relative_to(root)):digest(f) for f in sorted(root.joinpath('src').rglob('*.py'))}|{
            str(f.relative_to(root)):digest(f) for f in sorted(root.joinpath('tests').rglob('*.py'))}|{
            name:digest(root/name) for name in sorted(set(catalog['reused_files'])|PATHS)}
    baseline=inventory()
    if len([n for n in baseline if n.startswith('src/')])!=121 or len([n for n in baseline if n.startswith('tests/')])!=134:
        raise ValueError('Original source/test membership differs')
    def prove():
        C.verify_git_source(root,head)
        if inventory()!=baseline:raise ValueError('Source/test/helper/catalogue membership or bytes changed')
    work=args.work_root.absolute()
    if work.exists() or work.is_symlink():raise ValueError('Fresh work root required')
    if shutil.disk_usage(work.parent).free<13*1024**3:raise ValueError('Preserved13GiB storage reservation unavailable')
    work.mkdir();export=work/'export';export.mkdir();(work/'cases').mkdir();(work/'references').mkdir()
    C.atomic(export/'FILESYSTEM.json',{'parent':str(work.parent),'free_bytes':shutil.disk_usage(work.parent).free,'required_bytes':13*1024**3,'no_cleanup':True})
    C.atomic(export/'CONFIGURATION.json',{'head':head,'parent':PARENT,'qualified_software_ancestor':QUALIFIED,'case_count':6,
        'workers':1,'headroom_policy':'final_peak_minus3_v1','vocal_pickup_policy':'preserve_bounded_pickup',
        'no_reference_or_language_hints':True,'models_unchanged':True,'delivery':'none; exact versioned delivery licences unconfirmed'})
    env=dict(os.environ,PYTHONPATH=str(root/'src'),DJAI_CORPUS_REPOSITORY=str(root),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    C.preflight_interpreter(Path(sys.executable),root,C.interpreter_identity(Path(sys.executable))[1])
    sys.path.insert(0,str(root/'src'))
    from djai.models import installed_model
    from djai.stem_model import installed_stem_model
    from djai.structure_model import installed_structure_model
    from djai.intro_worker import installed_vocal_entry_models
    if installed_model() is None or installed_stem_model() is None or installed_structure_model() is None:
        raise ValueError('Original installed models required')
    voice,words,_,_,backend=installed_vocal_entry_models()
    C.atomic(export/'MODEL-INVENTORY.json',{'rhythm':C.checkpoint_inventory(installed_model()),'stems':C.checkpoint_inventory(installed_stem_model()),
        'allinone':installed_structure_model(),'voice':voice,'words':words,'backend':backend})
    refs=catalog['references']
    if len(refs)!=6 or [r['case_id'] for r in refs]!=[f'case{i:02d}' for i in range(1,7)]:raise ValueError('Fixed six changed')
    # The publisher's metadata-only CSV supplies licence families, never timing/model hints.
    rights=work/'publisher.csv';C.acquire(catalog['publisher_csv']['url'],rights,4*1024**2);bound(rights,catalog['publisher_csv'])
    rights_rows=list(csv.DictReader(io.StringIO(rights.read_text(encoding='utf-8-sig'))))
    results=[];seals=[];actual_sources=set()
    for row in refs:
        prove();case=work/'cases'/row['case_id'];case.mkdir();status={'case_id':row['case_id'],'status':'acquiring','professional_qualified':False}
        source=case/'source.mp3';reference=work/'references'/(row['case_id']+'.csv')
        try:
            match=[r for r in rights_rows if r[catalog['publisher_key_column']]==row['publisher_key_value']]
            if len(match)!=1 or family(match[0]['LicenseType'])!=row['license_family']:raise ValueError('Pinned publisher rights row differs')
            C.atomic(case/'rights.json',{'publisher_csv_sha256':digest(rights),'publisher_row':match[0],
                'family':row['license_family'],'version':None,'delivery_authorized':False,'attribution':row['attribution']})
            if row['known_embedded_rights_conflict'] is not None:
                status.update(status='rights_refused',reason='Exact recording has a retained embedded Sampling+1.0 declaration conflicting with publisher CSV BY; no inference or substitution',
                              rights_conflict=row['known_embedded_rights_conflict'])
                continue
            C.acquire(row['audio']['url'],source,40*1024**2);bound(source,row['audio'])
            actual=digest(source)
            if actual in actual_sources:raise ValueError('Duplicate actual recording')
            actual_sources.add(actual);status['source_sha256']=actual
            geometry=C.probe(source,minimum=90,maximum=600);C.atomic(case/'source-geometry.json',geometry)
            # Retain raw reference bytes unparsed until all six predictions are sealed.
            C.acquire(row['word_annotation']['url'],reference,4*1024**2);bound(reference,row['word_annotation'])
            status['status']='engine'
            command=[sys.executable,'-m','djai','prepare-intro',str(source),'--cue-policy','first_vocal','--output',str(case/'output'),
                     '--headroom-policy','final_peak_minus3_v1','--vocal-pickup-policy','preserve_bounded_pickup','--export-mp3']
            result,execution=C.run_cli(command,case,env);status['execution']=execution
            if result is None:status.update(status='failed',failure_stage='engine')
            else:
                C.atomic(case/'public-result.json',result)
                if result.get('preparation_status')=='unsupported':status.update(status='refused',reason=result.get('selection',{}).get('reason') or result.get('reason'))
                elif result.get('preparation_status')!='prepared_experimental':raise ValueError('Unexpected engine result')
                else:
                    if result['source_sha256']!=actual or result.get('professional_qualified') is not False:raise ValueError('Source/quality association differs')
                    C.verify_dependencies(result['dependencies_sha256'],case,(root/'models').resolve(strict=True))
                    full,intro,preview=[C.within(result['audio'][role],case) for role in ('full','intro','preview')]
                    if any(digest(p)!=result['output_sha256'][p.name] for p in (full,intro,preview)):raise ValueError('Original output changed')
                    separations=[json.loads(p.read_bytes()) for p in (case/'output').rglob('separation.json')]
                    matches=[s for s in separations if s.get('source_sha256')==actual]
                    if len(matches)!=1:raise ValueError('Canonical source not unique')
                    canonical=C.within(matches[0]['canonical_path'],case)
                    options=argparse.Namespace(source_status='published_current',headroom_policy='final_peak_minus3_v1',
                        vocal_pickup_policy='preserve_bounded_pickup',current_source_path=str(source))
                    gain=C.verify_output_policy(result,options,full)
                    construction=result['construction']
                    audit=observer.audit_intro(full,intro,canonical,result['cue_source_frame'],construction['phrase_frames'],
                                               construction['final_bar_start_frame'],body_gain_linear=gain)
                    C.atomic(case/'independent-audit.json',audit)
                    C.verify_audit_association(audit,result,full,intro,canonical,gain,uniform=True)
                    C.atomic(case/'eight-bar-geometry.json',C.eight_geometry(result,intro))
                    from djai.intro_preparation import audit_intro_handoff,verify_intro_publication
                    verify_intro_publication(result,full.parent,source)
                    handoff=audit_intro_handoff(full,result['cue_output_frame']);C.atomic(case/'fresh-handoff.json',handoff)
                    if handoff['status']!='passed_engineering_policy' or handoff['meter']['summary']['true_peak_dbfs']>-3:
                        raise ValueError('Fresh output peak/handoff failed')
                    from djai.quality import loudness
                    mp3=C.within(result['audio']['mp3'],case)
                    if digest(mp3)!=result['output_sha256'][mp3.name]:raise ValueError('Built-in MP3 changed')
                    measured=loudness(mp3,C.probe(mp3,minimum=.4,maximum=1200)['duration_seconds'])
                    C.atomic(case/'fresh-mp3-levels.json',measured)
                    if measured.get('status')!='measured' or measured.get('true_peak_dbfs',math.inf)>-3:raise ValueError('Fresh MP3 peak failed')
                    status.update(status='rendered_engineering_only',physical_audit_passed=True,source_cue_seconds=result['cue_source_frame']/result['sample_rate_hz'],
                                  returned_audio=False,delivery_reason='Exact versioned delivery licence unconfirmed')
        except Exception as error:
            status.update(status='acquisition_failure' if status['status']=='acquiring' else 'failed',error_type=type(error).__name__,
                          error='Bounded acquisition/engine/audit failure; original logs and model reports retained')
        finally:
            if source.exists():
                status['source_unchanged']=digest(source)==status.get('source_sha256')
                if status.get('source_sha256') and not status['source_unchanged']:raise ValueError('Acquired source changed')
            prove();C.atomic(case/'CASE-SUMMARY.json',status)
            evidence={str(p.relative_to(case)):digest(p) for p in sorted(case.rglob('*')) if p.is_file() and p.suffix.lower() in ('.json','.log')}
            seals.append({'case_id':row['case_id'],'prediction_files':evidence});results.append(status)
    # This file exists only after each original case has a terminal outcome and sealed predictions.
    C.atomic(work/'ALL-SIX-PREDICTIONS-SEALED.json',{'cases':seals,'configuration_sha256':digest(export/'CONFIGURATION.json')})
    seal_hash=digest(work/'ALL-SIX-PREDICTIONS-SEALED.json');scores=[]
    for row,status,sealed in zip(refs,results,seals):
        case=work/'cases'/row['case_id']
        if any(digest(case/name)!=h for name,h in sealed['prediction_files'].items()):raise ValueError('Original sealed prediction changed')
        reference=work/'references'/(row['case_id']+'.csv')
        score={'case_id':row['case_id'],'engine_status':status['status'],'reference_scope_ambiguity':row['reference_scope_ambiguity']}
        try:
            bound(reference,row['word_annotation']);truth=first_reference(reference.read_bytes(),predictions_sealed=True)
            score['human_first_word']=truth
            manifests=[json.loads(p.read_bytes()) for p in (case/'output/analysis').rglob('intro.json')]
            manifests=[m for m in manifests if m.get('evidence_kind')=='corroborated_vocal_phrase']
            if len(manifests)!=1:score['word_estimate_status']='unavailable'
            else:
                model=manifests[0];lexical=model['transcription']['lexical_projection']['words']
                score['projected_evidence_geometry']={k:model[k] for k in ('sample_rate_hz','frames','time_origin_seconds')}
                if not lexical:score['word_estimate_status']='unavailable'
                else:
                    predicted=lexical[0]['start_frame']/model['sample_rate_hz']
                    score.update(word_estimate_status='estimated',predicted_first_word_seconds=predicted,
                        signed_first_word_error_seconds=predicted-truth['start_seconds'],absolute_first_word_error_seconds=abs(predicted-truth['start_seconds']))
            if (case/'public-result.json').exists():
                result=json.loads((case/'public-result.json').read_bytes())
                if result.get('preparation_status')=='prepared_experimental':
                    activity=result['selection']['cue_selection']['vocal_activity']
                    predicted=activity['onset_frame']/result['sample_rate_hz']
                    score['supported_cue_vocal_onset_seconds']=predicted
                    score['supported_cue_onset_error_seconds']=predicted-truth['start_seconds']
                    score['source_cue_bar_start_seconds']=result['cue_source_frame']/result['sample_rate_hz']
        except (OSError,ValueError,KeyError) as error:
            score['evaluation_status']='unavailable';score['evaluation_error_type']=type(error).__name__
        scores.append(score)
    prove()
    if digest(work/'ALL-SIX-PREDICTIONS-SEALED.json')!=seal_hash:raise ValueError('All-six seal changed')
    used=0
    for case in sorted((work/'cases').iterdir()):
        for path in sorted(case.rglob('*')):
            if not path.is_file() or path.suffix.lower() not in ('.json','.log'):continue
            if path.stat().st_size>4*1024**2 or used+path.stat().st_size>MAX_METADATA:raise ValueError('Preserved metadata bound exceeded')
            used+=path.stat().st_size;C.copy_checked(path,export/'evidence'/case.name/path.relative_to(case),case)
    C.copy_checked(work/'ALL-SIX-PREDICTIONS-SEALED.json',export/'ALL-SIX-PREDICTIONS-SEALED.json',work)
    C.atomic(export/'SUMMARY.json',{'status':'evaluation_completed','fixed_denominator':6,'head':head,'cases':results,'scores':scores,
        'all_six_prediction_seal_sha256':seal_hash,'human_annotations_parsed_only_after_all_six_seals':True,
        'scoring_threshold_added':False,'offset_fitted':False,
        'scope_limits':['Known/reused/exposed development references; no heldout or language-wide generalization',
            'First annotated lexical word is not necessarily first phonation/adlib',
            'Exact encoded source identity is bound; encoded/player/native delay is not independently calibrated',
            'Projection frame geometry is source-time evidence, not independently qualified container or musical phase'],
        'audio_returned':False,'delivery_reason':'No exact versioned delivery licence confirmed',
        'musical_or_professional_qualified':False,'evaluation_completion_is_not_all_engine_pass':True})
    prove();print(json.dumps({'evaluation_completed':True,'cases':6,'returned_audio':False,'statuses':[r['status'] for r in results]}));return 0


if __name__=='__main__':raise SystemExit(main())
