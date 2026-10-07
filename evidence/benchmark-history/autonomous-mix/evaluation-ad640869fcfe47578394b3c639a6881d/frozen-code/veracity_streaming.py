"""Global-clock bounded Veracity spectrum/logit streaming; staging candidate."""
from pathlib import Path
import numpy as np
import soundfile as sf
import torch

RATE=22050
HOP=315
FFT=1024
MAX_SAMPLES=RATE*1200

def spectrum_frames(read_samples,sample_count,start_frame,end_frame):
    """Return [start,end) spectrum frames, with global edges and zero context.

    read_samples(start,end) returns exact finite float32 mono samples; only
    in-range coordinates are requested. Outside the global spectrum timeline
    rows are zeros (before mel/log), not reflected spectrum rows.
    """
    if not callable(read_samples):raise ValueError('Sample reader must be callable')
    if isinstance(sample_count,bool) or not isinstance(sample_count,int) or not 513<=sample_count<=MAX_SAMPLES:raise ValueError('Invalid sample count')
    if any(isinstance(x,bool) or not isinstance(x,int) for x in (start_frame,end_frame)) or not 1<=end_frame-start_frame<=146:raise ValueError('Spectrum chunk must contain1..146frames')
    total=1+sample_count//HOP
    if start_frame < -57 or end_frame>total+57:raise ValueError('Outside supported spectrum context')
    result=torch.zeros((end_frame-start_frame,513),dtype=torch.float32)
    lo=max(0,start_frame);hi=min(total,end_frame)
    if lo>=hi:return result
    # Exact torch centered-reflect support: center-512 through center+511.
    indices=np.arange(lo*HOP-512,(hi-1)*HOP+512,dtype=np.int64)
    period=2*(sample_count-1)
    reflected=np.mod(indices,period)
    reflected=np.where(reflected<sample_count,reflected,period-reflected)
    first=int(reflected.min());last=int(reflected.max())+1
    samples=read_samples(first,last)
    if not isinstance(samples,np.ndarray) or samples.dtype!=np.float32 or samples.ndim!=1 or len(samples)!=last-first or not np.isfinite(samples).all() or np.any(np.abs(samples)>1e6):raise ValueError('Reader returned invalid samples')
    padded=torch.from_numpy(samples[reflected-first].copy())
    frames=padded.unfold(0,FFT,HOP)
    if frames.shape[0]!=hi-lo:raise ValueError('STFT frame accounting mismatch')
    magnitude=torch.fft.rfft(frames*torch.hann_window(FFT),n=FFT,dim=-1).abs()
    if not torch.isfinite(magnitude).all():raise ValueError('Nonfinite spectrum')
    result[lo-start_frame:hi-start_frame]=magnitude
    return result

@torch.inference_mode()
def stream_logits(model,canonical_path,*,output_chunk_frames=16,progress=None):
    """Preserve raw frame centers k/70; callback exceptions cancel immediately.

    The caller owns source/model hashes and process resource monitoring. This
    function reads the complete file once for finiteness, then bounded windows.
    """
    if isinstance(output_chunk_frames,bool) or not isinstance(output_chunk_frames,int) or not 1<=output_chunk_frames<=32:raise ValueError('Output chunks must be1..32frames')
    if progress is not None and not callable(progress):raise ValueError('Invalid progress callback')
    with sf.SoundFile(Path(canonical_path)) as source:
        count=int(source.frames)
        if source.samplerate!=RATE or source.channels!=1 or source.subtype!='FLOAT' or not 513<=count<=MAX_SAMPLES:raise ValueError('Canonical22050monoFLOAT513samples..1200seconds required')
        for block in source.blocks(blocksize=65536,dtype='float32'):
            if not np.isfinite(block).all() or np.any(np.abs(block)>1e6):raise ValueError('Nonfinite canonical source')
        if progress:progress({'stage':'finite_scan_complete','samples':count})
        def read_samples(start,end):
            source.seek(start)
            return source.read(end-start,dtype='float32')
        total=1+count//HOP
        output=np.empty(total,dtype=np.float32)
        for start in range(0,total,output_chunk_frames):
            end=min(total,start+output_chunk_frames)
            if progress:progress({'stage':'inference','start_frame':start,'end_frame':end,'total_frames':total})
            spec=spectrum_frames(read_samples,count,start-57,end+57)
            logits=model(spec[None,None]).reshape(-1)
            if logits.device.type!='cpu' or logits.dtype!=torch.float32 or len(logits)!=end-start or not torch.isfinite(logits).all():raise ValueError('Invalid model logits')
            output[start:end]=logits.numpy()
    return output

def smooth_scores(scores,*,chunk_frames=1024):
    """56-frame upper median, global edge replication28left/27right."""
    if not isinstance(scores,np.ndarray) or scores.ndim!=1 or scores.dtype!=np.float32 or not 1<=len(scores)<=84001 or not np.isfinite(scores).all() or np.any((scores<0)|(scores>1)):raise ValueError('Invalid score sequence')
    if isinstance(chunk_frames,bool) or not isinstance(chunk_frames,int) or not 1<=chunk_frames<=4096:raise ValueError('Invalid smoothing chunk')
    out=np.empty_like(scores)
    for start in range(0,len(scores),chunk_frames):
        end=min(len(scores),start+chunk_frames)
        indices=np.clip(np.arange(start-28,end+27),0,len(scores)-1)
        windows=np.lib.stride_tricks.sliding_window_view(scores[indices],56)
        out[start:end]=np.partition(windows,28,axis=1)[:,28]
    return out
