"""Compare official BeatThis minimal/DBN on identical saved small0 logits."""
import argparse,hashlib,importlib.metadata,json,math,os,statistics,time
from pathlib import Path
BEAT_COMMIT='ad7974846029835307ba19a3d5cefbf40b243041'
MADMOM_COMMIT='27f032e8947204902c675e5e341a3faf5dc86dae'
CHECKPOINT_SHA='6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b'
def need(v):
    if not v:raise ValueError('metric_decoder_binding_invalid')
def identity(path):
    with Path(path).open('rb') as f:return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def processor():
    from beat_this.model.postprocessor import Postprocessor
    return Postprocessor
def runtime_sources():
    import beat_this.inference as I
    import beat_this.model.postprocessor as P
    import madmom.features.downbeats as D
    import madmom.ml.hmm as H
    return {k:Path(v.__file__) for k,v in (('inference',I),('postprocessor',P),('madmom_downbeats',D),('madmom_HMM',H))},{k:importlib.metadata.version(k) for k in ('beat_this','madmom')}
def get_logits(samples,rate,checkpoint):
    import torch
    from unittest.mock import patch
    from beat_this.inference import Audio2Frames
    torch.set_num_threads(2)
    # A missing local checkpoint must never trigger upstream's URL fallback.
    with patch('torch.hub.load_state_dict_from_url',side_effect=RuntimeError('network_checkpoint_fallback_disabled')):
        model=Audio2Frames(checkpoint_path=str(checkpoint),device='cpu',float16=False)
        return model(samples,rate)
def events(beats,downs,frames):
    b,d=([float(v) for v in row] for row in (beats,downs));duration=frames/44100
    for row in (b,d):
        need(len(row)<=100000 and all(math.isfinite(v) and 0<=v<duration for v in row) and all(y>x for x,y in zip(row,row[1:])))
        f=[round(v*44100) for v in row];need(all(0<=v<frames for v in f) and all(y>x for x,y in zip(f,f[1:])))
    need(all(v in b for v in d));indices=[b.index(v) for v in d];hist={}
    for x,y in zip(indices,indices[1:]):hist[str(y-x)]=hist.get(str(y-x),0)+1
    bpm=60/statistics.median([y-x for x,y in zip(b,b[1:])]) if len(b)>1 else None
    return {'status':'estimated_decoder_hypothesis','beats_seconds':b,'downbeats_seconds':d,
        'beat_frames':[round(v*44100) for v in b],'downbeat_frames':[round(v*44100) for v in d],
        'downbeat_beat_indices':indices,'downbeat_spacing_histogram':hist,'median_bpm':bpm,
        'half_double_rate_alternatives_bpm':[] if bpm is None else [bpm/2,bpm,bpm*2],
        'median_downbeat_interval_seconds':statistics.median([y-x for x,y in zip(d,d[1:])]) if len(d)>1 else None,
        'time_origin_seconds':0,'sample_rate_hz':44100,'musical_meter_verified':False}
def decode(beat,down,frames):
    import torch
    need(beat.ndim==down.ndim==1 and beat.shape==down.shape and len(beat)>1 and abs(len(beat)-frames/44100*50)<=2)
    need(beat.dtype==down.dtype==torch.float32 and bool(torch.isfinite(beat).all()) and bool(torch.isfinite(down).all()))
    result={}
    for kind in ('minimal','dbn'):
        b,d=processor()(type=kind,fps=50)(beat,down);result[kind]=events(b,d,frames)
    return result
def work(source,checkpoint,normalization,output_root,*,expected_source_sha256):
    import numpy as np
    import soundfile as sf
    started=time.monotonic();source=Path(source);checkpoint=Path(checkpoint);normalization=Path(normalization);root=Path(output_root)
    need(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')) and not root.exists() and not root.is_symlink())
    for p in (source,checkpoint,normalization):need(p.is_file() and not p.is_symlink())
    need(normalization.stat().st_size<=32*1024**2)
    modules,versions=runtime_sources();before={p:identity(p) for p in (source,checkpoint,normalization,Path(__file__),*modules.values())}
    need(before[source]['sha256']==expected_source_sha256 and before[checkpoint]['sha256']==CHECKPOINT_SHA)
    need(versions=={'beat_this':'1.1.0','madmom':'0.17.dev0'})
    n=json.loads(normalization.read_bytes());info=sf.info(source);frames=info.frames
    need(n['status']=='seven_common_rate_files_equal_length' and info.samplerate==n['sample_rate_hz']==44100 and info.channels==n['channels']==2 and info.subtype=='FLOAT')
    need(type(n['common_frames']) is int and frames==n['common_frames'] and 0<frames<=600*44100 and n['files']['source']['output_identity']==before[source])
    native=n['files']['source']['native_geometry'];need(all(type(native.get(k)) is int and native[k]>0 for k in ('frames','sample_rate_hz','channels')))
    need(abs(frames/44100-native['frames']/native['sample_rate_hz'])<=1/44100+1e-12)
    samples,rate=sf.read(source,dtype='float32',always_2d=True);need(samples.shape==(frames,2) and np.isfinite(samples).all())
    root.mkdir(parents=True);beat,down=get_logits(samples,rate,checkpoint)
    raw={'beat':beat.detach().cpu().numpy(),'downbeat':down.detach().cpu().numpy()}
    need(all(v.dtype==np.float32 and v.ndim==1 and np.isfinite(v).all() for v in raw.values()))
    np.savez_compressed(root/'RAW-LOGITS.npz',**raw);raw_pin=identity(root/'RAW-LOGITS.npz');decoded=decode(beat,down,frames)
    need(all(identity(p)==pin for p,pin in before.items()) and time.monotonic()-started<600)
    result={'schema':'official_beatthis_metric_comparison_v1','status':'comparison_complete','source_sha256':before[source]['sha256'],
        'source_identity':before[source],'source_frames':frames,'sample_rate_hz':44100,'channels':2,'time_origin_seconds':0,
        'original_source_identity':n['files']['source']['input_identity'],'original_native_geometry':native,
        'normalization_identity':before[normalization],'source_hash_relabelled':False,'raw_logits_identity':raw_pin,'logit_fps':50,
        'checkpoint':dict(before[checkpoint],profile='small0'),'versions':versions,'upstream_source_commits':{'beat_this':BEAT_COMMIT,'madmom':MADMOM_COMMIT},
        'installed_source_identities':{k:before[p] for k,p in modules.items()},'installation_commits_independently_verified_here':False,
        'decoders':decoded,'DBN_constraints':{'beats_per_bar':[3,4],'min_bpm':55.,'max_bpm':215.,'transition_lambda':100,'fps':50},
        'metric_resolution':'unresolved','all_observed_inputs_unchanged':True,'renderer_activation':False,'musical_acceptance':False,
        'limitations':['Both hypotheses use identical raw model logits; DBN states constrain and can interpolate events, not establish musical meter.',
            'Half/double rate alternatives are descriptive, not an automatic choice; disagreement remains unresolved.',
            'No original-source hash substitution, beat anchor fabrication by this adapter, cue selection or renderer activation.',
            'External600sec/3072MiB guard and pinned package-build admission remain caller responsibilities.']}
    with (root/'METRIC-ANALYSIS.json').open('x',encoding='utf8',newline='\n') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    return result
def main():
    p=argparse.ArgumentParser()
    for name in ('source','checkpoint','normalization','work-root'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--source-sha256',required=True);a=p.parse_args()
    try:
        r=work(a.source,a.checkpoint,a.normalization,a.work_root,expected_source_sha256=a.source_sha256)
        print(json.dumps({'status':r['status'],'metric_resolution':r['metric_resolution'],'renderer_activation':False}));return 0
    except Exception as e:print(json.dumps({'status':'comparison_refused','exception_type':type(e).__name__,'private_exception_content_copied':False,'renderer_activation':False}));return 1
if __name__=='__main__':raise SystemExit(main())
