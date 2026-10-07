"""Bounded spectral extraction matching All-In-One's quantized stem path."""
from pathlib import Path
import numpy as np
import soundfile as sf


def stem_spectrogram(path, block_frames=3000):
    """Return global (ceil(samples/441),81) features and normalization metadata.

    First scan determines the whole-stem scale. Each second-pass FFT batch has
    three context frames on either side; the returned feature matrix scales with
    duration, but neither decoded audio nor the full FFT matrix is retained.
    """
    if isinstance(block_frames,bool) or not isinstance(block_frames,(int,np.integer)) or block_frames < 1:
        raise ValueError('block_frames must be a positive integer')
    from allin1_infer.spectrogram import build_spec_processor
    from madmom_infer.audio.signal import Signal
    path = Path(path)
    before = path.stat()
    with sf.SoundFile(path) as reader:
        if reader.format not in ('WAV','WAVEX') or reader.channels != 2 or reader.samplerate != 44100 or len(reader) < 1:
            raise ValueError('Stem must be a nonempty stereo 44100 Hz WAV')
        samples = len(reader)
        peak = 0.0
        for audio in reader.blocks(blocksize=65536,dtype='float32',always_2d=True):
            if not np.isfinite(audio).all():
                raise ValueError('Stem contains nonfinite audio')
            peak = max(peak,float(np.max(np.abs(audio))))
        # PyTorch scalar multiplication in prevent_clip is float32, too.
        scale = np.maximum(np.float32(1.01)*np.float32(peak),np.float32(1))
        if not np.isfinite(scale):
            raise ValueError('Stem normalization overflow')
        total = (samples+440)//441
        result = np.empty((total,81),dtype=np.float32)
        processor = build_spec_processor()
        batches = 0
        for start in range(0,total,block_frames):
            end = min(total,start+block_frames)
            left = max(0,start-3)
            right = min(total,end+3)
            reader.seek(left*441)
            audio = reader.read(min(samples-left*441,(right-left)*441),dtype='float32',always_2d=True)
            if not np.isfinite(audio).all():
                raise ValueError('Stem changed to nonfinite audio during extraction')
            audio /= scale
            np.clip(audio,-1,1,out=audio)
            audio *= np.float32(32768)
            np.rint(audio,out=audio)
            np.clip(audio,-32768,32767,out=audio)
            mono = audio.astype(np.int16).mean(axis=1).astype(np.int16)
            features = np.asarray(processor(Signal(mono,sample_rate=44100)))
            core = features[start-left:end-left]
            if core.shape != (end-start,81) or not np.isfinite(core).all():
                raise ValueError('Feature processor returned invalid shape or values')
            result[start:end] = core
            batches += 1
    after = path.stat()
    if (after.st_size,after.st_mtime_ns) != (before.st_size,before.st_mtime_ns):
        raise ValueError('Stem changed during extraction')
    return result, {'sample_peak':peak,'normalization_scale':float(scale),'sample_frames':samples,
                    'feature_frames':total,'sample_rate_hz':44100,'hop_samples':441,
                    'block_frames':int(block_frames),'batches':batches,
                    'method':'Whole-stem float32 rescale, PCM16 quantize, truncated stereo mean; upstream centered 2048 FFT with 1323-sample context.'}
