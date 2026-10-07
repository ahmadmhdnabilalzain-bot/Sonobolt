"""Isolated, resource-bounded GTZAN feature-only evaluation; no audio claims."""
import argparse,json,os,subprocess,sys,time,uuid
from pathlib import Path
import numpy as np
import psutil
from djai.audio import ROOT,_hidden
from djai.cache import atomic_json,file_hash
from djai.models import installed_model
from evaluate_guitarset_timing import event_scores,tempo_scores

DEST=ROOT/'benchmarks/gtzan-features-pilot'


def worker(job_path):
    job=json.loads(job_path.read_text(encoding='utf-8'))
    item=job['item'];feature=Path(item['feature_path'])
    if file_hash(feature)!=item['feature_sha256']:raise ValueError('Feature identity changed')
    installed=installed_model()
    if installed is None or installed[1]['sha256']!=job['model_sha256']:raise ValueError('Model absent or changed')
    values=np.load(feature,allow_pickle=False)
    if values.ndim!=2 or values.shape[1]!=128 or not 1<=len(values)<=1600 or not np.isfinite(values).all():
        raise ValueError('Unexpected publisher pilot feature shape/range')
    import torch
    from beat_this.inference import Spect2Frames
    from beat_this.model.postprocessor import Postprocessor
    torch.set_num_threads(2)
    model=Spect2Frames(checkpoint_path=str(installed[0]),device='cpu',float16=False)
    beat_logits,downbeat_logits=model(torch.as_tensor(values.astype(np.float32)))
    if any(v.shape!=(len(values),) or not torch.isfinite(v).all() for v in [beat_logits,downbeat_logits]):
        raise ValueError('Invalid output logits')
    beats,downbeats=Postprocessor(type='minimal',fps=50)(beat_logits,downbeat_logits)
    if file_hash(feature)!=item['feature_sha256']:raise ValueError('Feature identity changed')
    output=Path(job['output'])
    np.savez_compressed(output.with_suffix('.npz'),beat_logits=beat_logits.numpy(),downbeat_logits=downbeat_logits.numpy())
    atomic_json(output,{'status':'complete','feature_sha256':item['feature_sha256'],
        'model_sha256':job['model_sha256'],'beats_seconds':np.asarray(beats).tolist(),
        'downbeats_seconds':np.asarray(downbeats).tolist(),'feature_frames':len(values),'feature_fps':50,
        'scope':'Publisher float16 features cast float32; no waveform decoding or frontend evaluation.',
        'configuration':{'device':'cpu','threads':2,'chunk_frames':1500,'border_frames':6,
                         'overlap_mode':'keep_first','postprocessor':'minimal','dbn':False}})


def bounded(job_path):
    start=time.monotonic();peak=0
    environment=dict(os.environ,OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',PYTHONUTF8='1')
    with job_path.with_suffix('.log').open('w',encoding='utf-8') as log:
        process=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--worker',str(job_path)],
            cwd=ROOT,env=environment,stdout=log,stderr=log,**_hidden())
        monitored=psutil.Process(process.pid)
        try:
            while process.poll() is None:
                try:peak=max(peak,sum(p.memory_info().rss for p in [monitored]+monitored.children(recursive=True) if p.is_running()))
                except psutil.NoSuchProcess:pass
                if peak>3072*1024**2 or psutil.virtual_memory().available<256*1024**2:
                    raise ValueError('Feature worker memory budget/floor reached')
                if time.monotonic()-start>600:raise TimeoutError('Feature worker 600-second deadline')
                time.sleep(.2)
            if process.returncode:raise RuntimeError('Feature worker failed; see '+str(job_path.with_suffix('.log')))
        finally:
            if process.poll() is None:
                try:children=monitored.children(recursive=True)
                except psutil.NoSuchProcess:children=[]
                for child in children:
                    try:child.kill()
                    except psutil.NoSuchProcess:pass
                process.kill();process.wait()
    return {'peak_process_tree_rss_mib':peak/1024**2,'elapsed_seconds':time.monotonic()-start}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--worker',type=Path);args=parser.parse_args()
    if args.worker:return worker(args.worker)
    manifest_path=DEST/'manifest.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest['status']!='complete':raise ValueError('Acquisition incomplete')
    selection=DEST/'selection.json'
    if file_hash(selection)!=manifest['selection_sha256']:raise ValueError('Selection changed')
    model=installed_model()
    if model is None:raise ValueError('Installed BeatThis required; no automatic downloads')
    folder=DEST/('evaluation-'+uuid.uuid4().hex);folder.mkdir()
    record={'status':'running','manifest_sha256':file_hash(manifest_path),'selection_sha256':file_hash(selection),
        'script_sha256':file_hash(Path(__file__)),'metric_script_sha256':file_hash(Path(__file__).with_name('evaluate_guitarset_timing.py')),
        'model':model[1],'results':[],
        'limits':['Feature-only model evaluation; no original audio, decoder, frontend or baseline tested.',
            'GTZAN excluded at dataset level from small0 training; underlying song/artist overlap remains unverified.',
            'Ten deterministic genre-stratified items are a pilot, not whole-GTZAN accuracy.',
            'Genre labels and beat references may contain errors; documented selection exclusions retained.',
            'No automatic model promotion or default change.'],
        'protocol':{'beat_window_seconds':.07,'downbeat_position':1,'tempo_tolerance':.04,
                    'initial_beats_trimmed':False,'worker_memory_mib':3072,'worker_seconds':600,'available_ram_floor_mib':256}}
    atomic_json(folder/'results.json',record)
    for item in manifest['items']:
        row={'id':item['id'],'genre':item['genre'],'feature_sha256':item['feature_sha256'],
             'annotation_sha256':item['annotation_sha256']}
        try:
            feature=Path(item['feature_path']);annotation=Path(item['annotation_path'])
            if file_hash(feature)!=item['feature_sha256'] or file_hash(annotation)!=item['annotation_sha256']:
                raise ValueError('Pilot identity changed')
            ref=np.loadtxt(annotation,ndmin=2)
            if ref.shape[1]!=2 or not np.isfinite(ref).all() or np.any(np.diff(ref[:,0])<=0) or np.any(ref[:,0]<0):
                raise ValueError('Invalid beat reference')
            output=folder/(item['id']+'.json');job_path=folder/(item['id']+'.job.json')
            atomic_json(job_path,{'item':item,'model_sha256':model[1]['sha256'],'output':str(output)})
            resources=bounded(job_path)
            prediction=json.loads(output.read_text(encoding='utf-8'))
            if prediction['status']!='complete' or prediction['feature_sha256']!=item['feature_sha256']:
                raise ValueError('Invalid prediction identity')
            if file_hash(feature)!=item['feature_sha256'] or file_hash(annotation)!=item['annotation_sha256']:
                raise ValueError('Pilot identity changed during inference')
            beats=np.asarray(prediction['beats_seconds']);downbeats=np.asarray(prediction['downbeats_seconds'])
            row.update(status='complete',resources=resources,prediction_path=str(output),prediction_sha256=file_hash(output),
                beat_scores=event_scores(ref[:,0],beats),downbeat_scores=event_scores(ref[ref[:,1]==1,0],downbeats),
                tempo_scores=tempo_scores(ref[:,0],beats),
                beat_level_alternatives={'half_even':event_scores(ref[::2,0],beats),'half_odd':event_scores(ref[1::2,0],beats),
                    'double_interpolated':event_scores(np.sort(np.r_[ref[:,0],(ref[:-1,0]+ref[1:,0])/2]),beats)})
        except (ValueError,RuntimeError,OSError,KeyError) as error:row.update(status='failed',error=f'{type(error).__name__}: {error}')
        record['results'].append(row);atomic_json(folder/'results.json',record)
        print(item['id'],row['status'],row.get('beat_scores',{}).get('f1'),flush=True)
    completed=[r for r in record['results'] if r['status']=='complete']
    record['status']='complete' if len(completed)==len(manifest['items']) else 'partial'
    record['summary']={'completed_items':len(completed),
        'macro_beat_f1':float(np.mean([r['beat_scores']['f1'] for r in completed])) if completed else None,
        'macro_downbeat_f1':float(np.mean([r['downbeat_scores']['f1'] for r in completed])) if completed else None,
        'tempo_exact_count':sum(r['tempo_scores']['exact_within_4percent'] for r in completed),
        'tempo_exact_half_double_count':sum(r['tempo_scores']['exact_half_or_double_within_4percent'] for r in completed)}
    atomic_json(folder/'results.json',record);print(folder/'results.json',flush=True)


if __name__=='__main__':main()
