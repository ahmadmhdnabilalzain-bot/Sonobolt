"""Frozen paired context experiment; unchanged classifier and decision policy."""
import argparse,json,os,subprocess,sys,time,uuid
from pathlib import Path
import numpy as np
import psutil
from djai.audio import ROOT,probe,decoded_stream,_hidden
from djai.cache import atomic_json,file_hash
from djai.tag_model import Cnn6Inference,installed_tag_model
from djai.sound_tags import content_candidate,sound_groups

DEST=ROOT/'benchmarks/sound-context-development'
GROUP_CODE=ROOT/'src/djai/sound_tags.py'


def worker(job_path):
    job=json.loads(job_path.read_text(encoding='utf-8'));item=job['item'];source=Path(item['audio_path'])
    if file_hash(source)!=item['audio_sha256'] or file_hash(GROUP_CODE)!=job['sound_policy_sha256']:
        raise ValueError('Source or frozen classifier policy changed')
    metadata=probe(source);duration=metadata['duration_seconds']
    if not 0<duration<=30:raise ValueError('Experiment clip duration must be <=30 seconds')
    seconds=job['window_seconds']
    if seconds not in [2,10]:raise ValueError('Unfrozen context')
    model=Cnn6Inference()
    if model.manifest!=job['model']:raise ValueError('Frozen model manifest changed')
    voice,instruments,excluded=sound_groups(model)
    frames=32000*seconds;offset=0;rows=[]
    with decoded_stream(source,mono=True,sample_rate=32000) as stream:
        while True:
            raw=stream.read(frames*4)
            if not raw:break
            if len(raw)%4:raise ValueError('Incomplete decoded sample')
            y=np.frombuffer(raw,dtype='<f4').copy()
            if not np.isfinite(y).all():raise ValueError('Nonfinite input')
            start=offset/32000;end=min(duration,(offset+len(y))/32000)
            if end<=start:break
            level=float(20*np.log10(max(1e-8,np.sqrt(np.mean(y.astype(np.float64)**2)))))
            scores=np.zeros(527) if level<-70 else model(np.pad(y,(0,frames-len(y))))
            if scores.shape!=(527,) or not np.isfinite(scores).all() or np.any((scores<0)|(scores>1)):
                raise ValueError('Invalid classifier scores')
            vocal=float(max(scores[voice]));instrument=float(max(scores[instruments]))
            rows.append({'start_seconds':start,'end_seconds':end,'actual_samples':len(y),
                'zero_padding_samples':frames-len(y),'rms_dbfs':level,'vocal_score':vocal,
                'instrument_score':instrument,'candidate_content_type':content_candidate(vocal,instrument,level),
                'class_scores':scores.tolist()})
            offset+=len(y)
    if abs(offset/32000-duration)>.1:raise ValueError('Decoded timeline mismatch')
    if file_hash(source)!=item['audio_sha256'] or file_hash(GROUP_CODE)!=job['sound_policy_sha256']:
        raise ValueError('Source or policy changed during inference')
    proportions={};presence=0
    for row in rows:
        weight=(row['end_seconds']-row['start_seconds'])/duration
        key=row['candidate_content_type'];proportions[key]=proportions.get(key,0)+weight
        presence+=weight*(row['vocal_score']>=.5)
    atomic_json(Path(job['output']),{'status':'complete','source_sha256':item['audio_sha256'],
        'window_seconds':seconds,'duration_seconds':duration,'intervals':rows,'model':model.manifest,
        'excluded_vocal_instrument_ids':excluded,'candidate_duration_proportions':proportions,
        'vocal_presence_duration_proportion':presence,
        'any_vocal_window':any(row['vocal_score']>=.5 for row in rows),
        'majority_vocal_presence':presence>.5,'majority_vocal_only':proportions.get('vocal_only',0)>.5,
        'majority_instrumental_only':proportions.get('instrumental_only',0)>.5})


def bounded(job_path):
    started=time.monotonic();peak=0
    env=dict(os.environ,OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',PYTHONUTF8='1')
    with job_path.with_suffix('.log').open('w',encoding='utf-8') as log:
        process=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--worker',str(job_path)],
            cwd=ROOT,env=env,stdout=log,stderr=log,**_hidden())
        monitored=psutil.Process(process.pid)
        try:
            while process.poll() is None:
                try:peak=max(peak,sum(p.memory_info().rss for p in [monitored]+monitored.children(recursive=True) if p.is_running()))
                except psutil.NoSuchProcess:pass
                if peak>3072*1024**2 or psutil.virtual_memory().available<256*1024**2:raise ValueError('Memory budget/floor reached')
                if time.monotonic()-started>600:raise TimeoutError('600-second experiment deadline')
                time.sleep(.2)
            if process.returncode:raise RuntimeError('Context worker failed; see '+str(job_path.with_suffix('.log')))
        finally:
            if process.poll() is None:
                try:children=monitored.children(recursive=True)
                except psutil.NoSuchProcess:children=[]
                for child in children:
                    try:child.kill()
                    except psutil.NoSuchProcess:pass
                process.kill();process.wait()
    return {'peak_process_tree_rss_mib':peak/1024**2,'elapsed_seconds':time.monotonic()-started}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--worker',type=Path);args=parser.parse_args()
    if args.worker:return worker(args.worker)
    DEST.mkdir(parents=True,exist_ok=True)
    items=[];manifests=[]
    for corpus,label in [('vocalset-pilot','vocal_positive'),('guitarset-pilot','vocal_negative_acoustic_guitar')]:
        path=ROOT/'benchmarks'/corpus/'manifest.json';manifest=json.loads(path.read_text(encoding='utf-8'))
        if manifest['status']!='complete':raise ValueError('Corpus acquisition incomplete')
        manifests.append({'path':str(path),'sha256':file_hash(path)})
        for entry in manifest['items']:
            items.append({'id':corpus+'-'+entry['id'],'reference_group':label,'audio_path':entry['audio_path'],
                          'audio_sha256':entry['audio_sha256']})
    model=installed_tag_model()
    if model is None:raise ValueError('Installed model required')
    policy={'items':items,'source_manifests':manifests,'contexts_seconds':[2,10],
        'sound_policy_sha256':file_hash(GROUP_CODE),'model':model,'frozen_before_predictions':True,
        'decisions':'Existing corrected sound_groups and content_candidate, silence<-70dBFS; last window zero padded to context length.',
        'diagnostics':'Any window vocal>=.5; duration-majority vocal>=.5, vocal_only or instrumental_only (>50%). All thresholds fixed before runs.',
        'limits':['Labels are clip recording protocols, not detailed hand timings.',
            'Training overlap unknown; related GuitarSet recordings share a lead sheet.',
            'Positive and negative groups reported separately; no threshold tuning or default change.',
            'Longer context scores do not locate exact vocal entrances or exits.'],
        'resource_limits':{'max_audio_seconds':30,'memory_mib':3072,'deadline_seconds':600,'available_ram_floor_mib':256}}
    selection=DEST/'selection.json'
    if selection.exists():
        if json.loads(selection.read_text(encoding='utf-8'))!=policy:raise ValueError('Frozen experiment policy changed')
    else:atomic_json(selection,policy)
    folder=DEST/('evaluation-'+uuid.uuid4().hex);folder.mkdir()
    record={'status':'running','selection_sha256':file_hash(selection),'script_sha256':file_hash(Path(__file__)),
            'results':[],'limits':policy['limits']};atomic_json(folder/'results.json',record)
    for item in items:
        for seconds in [2,10]:
            row={'id':item['id'],'reference_group':item['reference_group'],'window_seconds':seconds}
            try:
                output=folder/(item['id']+f'-{seconds}s.json');job=output.with_suffix('.job.json')
                atomic_json(job,{'item':item,'window_seconds':seconds,'output':str(output),
                    'sound_policy_sha256':policy['sound_policy_sha256'],'model':model})
                resources=bounded(job)
                prediction=json.loads(output.read_text(encoding='utf-8'))
                if prediction['source_sha256']!=item['audio_sha256']:raise ValueError('Prediction source mismatch')
                row.update(status='complete',resources=resources,prediction_path=str(output),prediction_sha256=file_hash(output))
                for key in ['candidate_duration_proportions','vocal_presence_duration_proportion','any_vocal_window',
                            'majority_vocal_presence','majority_vocal_only','majority_instrumental_only']:row[key]=prediction[key]
            except (ValueError,RuntimeError,OSError,KeyError) as error:row.update(status='failed',error=f'{type(error).__name__}: {error}')
            record['results'].append(row);atomic_json(folder/'results.json',record)
            print(item['id'],seconds,row['status'],row.get('candidate_duration_proportions'),flush=True)
    record['summary']=[]
    for group in ['vocal_positive','vocal_negative_acoustic_guitar']:
        for seconds in [2,10]:
            rows=[r for r in record['results'] if r['status']=='complete' and r['reference_group']==group and r['window_seconds']==seconds]
            record['summary'].append({'reference_group':group,'window_seconds':seconds,'completed_clips':len(rows),
                **{key:sum(r[key] for r in rows) for key in ['any_vocal_window','majority_vocal_presence','majority_vocal_only','majority_instrumental_only']},
                'macro_vocal_presence_duration_proportion':float(np.mean([r['vocal_presence_duration_proportion'] for r in rows])) if rows else None})
    record['status']='complete' if all(r['status']=='complete' for r in record['results']) else 'partial'
    atomic_json(folder/'results.json',record);print(folder/'results.json',flush=True)


if __name__=='__main__':main()
