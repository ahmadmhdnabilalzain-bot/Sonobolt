"""Explicit beat-timed, channel-preserving first-order filter sweeps.

This executes supplied controls, not inferred phrasing or a DJ-quality decision.
No resonance, gain normalization, resampling, or tail extension is performed.
"""
import math
import numpy as np
from .effects import _audio, beat_delay_samples


def cutoff_envelope(frames: int, sample_rate: int, start_hz: float, end_hz: float,
                    bpm: float, beats: float) -> np.ndarray:
    """Smoothstep in log-frequency over rounded beat duration, then hold end.

    The first/last sweep samples equal the requested endpoints. Zero endpoint
    slope reduces coefficient discontinuity; it cannot eliminate source clicks.
    """
    if isinstance(frames, bool) or not isinstance(frames, (int, np.integer)) or not 2 <= frames <= 4_800_000:
        raise ValueError('frames must be an integer in [2, 4800000]')
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, (int,np.integer)) or not 8000 <= sample_rate <= 192000:
        raise ValueError('sample_rate must be an integer in [8000, 192000]')
    for cutoff in (start_hz,end_hz):
        if isinstance(cutoff,bool) or not isinstance(cutoff,(int,float,np.integer,np.floating)) or not math.isfinite(cutoff) or not 10 <= cutoff <= .45*sample_rate:
            raise ValueError('Cutoff must be finite and in [10 Hz, 0.45 sample rate]')
    for value in (bpm,beats):
        if isinstance(value,bool) or not isinstance(value,(int,float,np.integer,np.floating)) or not math.isfinite(value) or value <= 0:
            raise ValueError('Tempo and beats must be finite positive numeric values')
    length=beat_delay_samples(sample_rate,bpm,beats)
    if not 2 <= length <= frames:
        raise ValueError('Sweep must span at least two frames and fit the audio')
    return np.pad(cutoff_ramp(length,sample_rate,start_hz,end_hz),(0,frames-length),mode="edge")


def cutoff_ramp(frames: int, sample_rate: int, start_hz: float, end_hz: float) -> np.ndarray:
    """Log-frequency smoothstep spanning exactly the supplied frame count."""
    if isinstance(frames,bool) or not isinstance(frames,(int,np.integer)) or not 2 <= frames <= 4_800_000:
        raise ValueError("frames must be an integer in [2, 4800000]")
    if isinstance(sample_rate,bool) or not isinstance(sample_rate,(int,np.integer)) or not 8000 <= sample_rate <= 192000:
        raise ValueError("sample_rate must be an integer in [8000, 192000]")
    for cutoff in (start_hz,end_hz):
        if isinstance(cutoff,bool) or not isinstance(cutoff,(int,float,np.integer,np.floating)) or not math.isfinite(cutoff) or not 10 <= cutoff <= .45*sample_rate:
            raise ValueError("Cutoff must be finite and in [10 Hz, 0.45 sample rate]")
    length=frames
    u=np.linspace(0.,1.,length)
    smooth=u*u*(3.-2.*u)
    envelope=np.empty(frames,dtype=np.float64)
    envelope[:length]=np.exp(math.log(start_hz)+(math.log(end_hz)-math.log(start_hz))*smooth)
    envelope[0]=start_hz;envelope[length-1:]=end_hz
    return envelope


def filter_sweep(audio: np.ndarray, sample_rate: int, *, start_hz: float,
                 end_hz: float, bpm: float, beats: float,
                 mode: str='lowpass') -> np.ndarray:
    """Return exact-length float64 stereo LP or complementary HP sweep.

    Per sample: a=exp(-2*pi*cutoff/rate), low=a*previous+(1-a)*input;
    high=input-low. This first-order matched-pole response is not a resonant
    biquad and the high-pass is its residual complement. Its LP state is
    initialized to the first sample separately per channel, avoiding an
    artificial DC startup transient. Consequently the first HP sample is zero.

    Coefficients vary continuously along the generated smooth trajectory; the
    recurrence retains state across the whole array. LP is a convex update, so
    bounded finite input remains stable. HP may exceed input peak. Nonfinite
    arithmetic is rejected. Callers joining processed/unprocessed passages must
    provide a suitable crossfade; this primitive does not alter clip endpoints.
    """
    source=_audio(audio)
    if mode not in ('lowpass','highpass'):
        raise ValueError('mode must be lowpass or highpass')
    cutoff=cutoff_envelope(len(source),sample_rate,start_hz,end_hz,bpm,beats)
    return _filter(source,sample_rate,cutoff,mode)


def filter_sweep_frames(audio: np.ndarray, sample_rate: int, *, start_hz: float,
                        end_hz: float, mode: str="lowpass") -> np.ndarray:
    """Same filter as filter_sweep, with an explicit full-array sweep duration.

    No BPM is inferred or needed; length defines the control span. The caller
    handles wet/dry insertion and output-level policy.
    """
    source=_audio(audio)
    if mode not in ("lowpass","highpass"):
        raise ValueError("mode must be lowpass or highpass")
    cutoff=cutoff_ramp(len(source),sample_rate,start_hz,end_hz)
    return _filter(source,sample_rate,cutoff,mode)


def _filter(source,sample_rate,cutoff,mode):
    output=np.empty_like(source,dtype=np.float64)
    left,right=float(source[0,0]),float(source[0,1])
    output[0]=source[0] if mode=='lowpass' else 0.
    # Small coefficient blocks bound scratch memory; state persists across blocks.
    with np.errstate(over='ignore',invalid='ignore'):
        for start in range(1,len(source),16384):
            stop=min(len(source),start+16384)
            alpha=np.exp(-2*math.pi*cutoff[start:stop]/sample_rate)
            for offset,a in enumerate(alpha):
                i=start+offset
                left=a*left+(1.-a)*source[i,0]
                right=a*right+(1.-a)*source[i,1]
                output[i,0]=left if mode=='lowpass' else source[i,0]-left
                output[i,1]=right if mode=='lowpass' else source[i,1]-right
            if not np.isfinite(output[start:stop]).all():
                raise ValueError('Filter arithmetic produced nonfinite samples')
    return output
