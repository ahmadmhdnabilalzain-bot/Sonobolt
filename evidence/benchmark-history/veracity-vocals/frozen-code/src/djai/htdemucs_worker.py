"""Streaming original HTDemucs worker with fixed whole-recording normalization."""
from contextlib import ExitStack
import json
import math
from pathlib import Path
import sys
import time
import numpy as np
import soundfile as sf
from .audio import decode_file
from .cache import atomic_json, file_hash, fingerprint
from .htdemucs_model import load_htdemucs


def mono_statistics(reader):
    count, mean, m2 = 0, 0., 0.
    reader.seek(0)
    for audio in reader.blocks(blocksize=65536,dtype='float32',always_2d=True):
        if not np.isfinite(audio).all():
            raise ValueError('Nonfinite input audio')
        mono=audio.mean(axis=1).astype(np.float64)
        n=len(mono)
        average=float(mono.mean())
        delta=average-mean
        combined=count+n
        m2 += float(np.sum((mono-average)**2))+delta*delta*count*n/combined
        mean += delta*n/combined
        count=combined
    return mean, math.sqrt(m2/(count-1)) if count>1 else 0.


def stream_predictions(read,predict,*,frames,window,hop):
    """Match upstream triangle OLA and TensorChunk centered tail context."""
    if frames<=0 or not 0<hop<=window:
        raise ValueError('Invalid HTDemucs window schedule')
    weights=np.concatenate((np.arange(1,window//2+1),np.arange(window-window//2,0,-1))).astype(np.float32)
    weights/=weights.max()
    accumulation=np.zeros((4,2,window),np.float32)
    normalization=np.zeros(window,np.float32)
    for start in range(0,frames,hop):
        size=min(window,frames-start)
        trim=(window-size)//2
        origin=start-trim
        left=max(0,origin)
        right=min(frames,origin+window)
        chunk=read(left,right-left)
        if chunk.shape != (2,right-left) or not np.isfinite(chunk).all():
            raise ValueError('Invalid normalized audio window')
        padded=np.pad(chunk,((0,0),(left-origin,origin+window-right)))
        prediction=np.asarray(predict(padded),dtype=np.float32)
        if prediction.shape != (4,2,window) or not np.isfinite(prediction).all():
            raise ValueError('Invalid HTDemucs prediction')
        accumulation[:,:,:size]+=prediction[:,:,trim:trim+size]*weights[:size]
        normalization[:size]+=weights[:size]
        emit=min(hop,frames-start)
        yield start,accumulation[:,:,:emit]/normalization[:emit]
        accumulation[:,:,:-hop]=accumulation[:,:,hop:]
        accumulation[:,:,-hop:]=0
        normalization[:-hop]=normalization[hop:]
        normalization[-hop:]=0


def work(job):
    started=time.perf_counter()
    destination=Path(job['destination'])
    source=Path(job['source'])
    if file_hash(source)!=job['source_sha256']:
        raise ValueError('Source identity changed before HTDemucs job')
    overlap=job.get('overlap',.25)
    if isinstance(overlap,bool) or not math.isfinite(overlap) or not 0<=overlap<=.75:
        raise ValueError('Overlap must be finite and within [0,.75]')
    canonical=destination/'canonical.wav'
    decode_file(source,canonical,sample_rate=44100,channels=2)
    info=sf.info(canonical)
    model,manifest=load_htdemucs()
    import torch
    window=int(model.segment*44100)
    hop=int((1-overlap)*window)
    names=list(model.sources)
    peak=np.zeros(4)
    error=power=0.
    activity=[]
    def predict(chunk):
        with torch.inference_mode():
            return model(torch.from_numpy(chunk).unsqueeze(0))[0].cpu().numpy()
    with ExitStack() as stack:
        reader=stack.enter_context(sf.SoundFile(canonical))
        mean,std=mono_statistics(reader)
        scale=std+1e-8
        outputs=[stack.enter_context(sf.SoundFile(destination/(name+'.wav'),mode='x',samplerate=44100,
                     channels=2,subtype='FLOAT')) for name in names]
        def read_original(start,count):
            reader.seek(start)
            return reader.read(count,dtype='float32',always_2d=True).T
        def read(start,count):
            return (read_original(start,count)-np.float32(mean))/np.float32(scale)
        for start,normalized in stream_predictions(read,predict,frames=info.frames,window=window,hop=hop):
            stems=normalized*np.float32(scale)+np.float32(mean)
            original=read_original(start,stems.shape[-1])
            error+=float(np.sum((stems.sum(axis=0)-original).astype(np.float64)**2))
            power+=float(np.sum(original.astype(np.float64)**2))
            peak=np.maximum(peak,np.max(np.abs(stems),axis=(1,2)))
            for index,writer in enumerate(outputs):
                writer.write(stems[index].T)
            end=start+stems.shape[-1]
            activity.append({'start_seconds':start/44100,'end_seconds':end/44100,
                             'stem_rms_dbfs':{name:float(20*np.log10(max(1e-8,np.sqrt(np.mean(stems[i].astype(np.float64)**2))))) for i,name in enumerate(names)}})
            atomic_json(destination/'worker-progress.json',{'status':'running','processed_seconds':end/44100,
                        'duration_seconds':info.duration,'elapsed_seconds':time.perf_counter()-started})
    if file_hash(source)!=job['source_sha256']:
        raise ValueError('Source changed during HTDemucs job')
    records=[]
    for index,name in enumerate(names):
        path=destination/(name+'.wav')
        details=sf.info(path)
        if details.frames!=info.frames or details.samplerate!=44100 or details.channels!=2:
            raise ValueError('HTDemucs output alignment failed')
        records.append({'name':name,'path':str(path),'sha256':file_hash(path),'frames':details.frames,
                        'channels':2,'sample_rate_hz':44100,'time_origin_seconds':0,
                        'sample_peak':float(peak[index]),'normalization_applied':False})
    configuration={'segment_seconds':float(model.segment),'overlap':overlap,'shifts':0,'device':'cpu','threads':2,
                   'weighting':'Upstream positive triangular normalized overlap/add',
                   'global_mono_mean':mean,'global_mono_std':std,'normalization_epsilon':1e-8}
    result={'version':'1.0.0','status':'complete','source_sha256':job['source_sha256'],'source':str(source),
            'duration_seconds':info.duration,'canonical_frames':info.frames,'canonical_sha256':file_hash(canonical),
            'canonical_path':str(canonical),'model':manifest,'configuration':configuration,'stems':records,
            'stem_energy_intervals':activity,'reconstruction_relative_rms':math.sqrt(error/power) if power else None,
            'elapsed_seconds':time.perf_counter()-started,
            'implementation_fingerprint':fingerprint({'model':manifest['sha256'],'configuration':configuration}),
            'limitations':['No random-shift augmentation; deterministic shifts=0.',
                          'Global mono statistics use stable float64 streaming accumulation, not full-tensor float32 reduction.',
                          'Broad stems may contain artifacts/leakage; peaks can exceed full scale.',
                          'Upstream mean is restored to each stem; reconstruction residual is diagnostic.',
                          'Separation quality and semantic benefit require independent evaluation.']}
    atomic_json(destination/'separation.json',result)
    return result


if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination'])/'worker-error.json',{'error':str(error),'type':type(error).__name__})
        raise
