"""Apply an explicit filter sweep to the outgoing overlap of a prepared deck."""
from pathlib import Path
import math
import os

import numpy as np
import soundfile as sf

from .cache import file_hash, fingerprint
from .effects import MAX_OUTPUT_FRAMES


def filter_outgoing_deck(source, destination, *, overlap_seconds, mode,
                         start_hz, end_hz):
    """Preserve the deck timeline and smoothly insert an end-of-deck sweep.

    The first up-to-50 ms of the overlap crossfades dry to filtered. This
    prevents a hard insertion boundary; it is not a perceptual click guarantee.
    No gain normalization is applied here. The downstream renderer provides
    its separately documented sample-peak attenuation.
    """
    from .filter_sweep import filter_sweep_frames
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination or destination.exists():
        raise ValueError('Filtered deck destination must be new and distinct from its source.')
    if not math.isfinite(overlap_seconds) or overlap_seconds <= 0:
        raise ValueError('Filter overlap must be finite and positive.')
    identity=file_hash(source)
    config={'mode':mode,'start_hz':start_hz,'end_hz':end_hz,
            'overlap_seconds':overlap_seconds,'insertion_seconds':.05,
            'cutoff_policy':'Smoothstep in log frequency over the complete overlap.',
            'filter_policy':'First-order matched-pole lowpass; highpass is input minus lowpass; first-sample state.',
            'output_subtype':'DOUBLE'}
    with sf.SoundFile(source) as reader:
        if reader.samplerate != 44100 or reader.channels != 2 or reader.format not in {'WAV','WAVEX'}:
            raise ValueError('Filtering requires a prepared 44100 Hz stereo WAV deck.')
        count=round(overlap_seconds*reader.samplerate)
        if not 2 <= count <= min(len(reader),MAX_OUTPUT_FRAMES) or len(reader)>1200*44100:
            raise ValueError('Filter overlap or deck exceeds its frame limit.')
        offset=len(reader)-count
        reader.seek(offset)
        original=reader.read(count,dtype='float64',always_2d=True)
        if len(original)!=count or not np.isfinite(original).all():
            raise ValueError('Truncated or nonfinite overlap audio.')
        filtered=filter_sweep_frames(original,reader.samplerate,start_hz=start_hz,end_hz=end_hz,mode=mode)
        insertion=min(count,max(2,round(.05*reader.samplerate)))
        wet=np.ones(count,dtype=np.float64)
        progress=np.linspace(0.,1.,insertion)
        wet[:insertion]=progress*progress*(3-2*progress)
        with np.errstate(over='ignore',invalid='ignore'):
            transformed=original*(1-wet[:,None])+filtered*wet[:,None]
        if transformed.shape!=original.shape or not np.isfinite(transformed).all():
            raise ValueError('Filter produced invalid output samples.')
        destination.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        try:
            with os.fdopen(fd,'wb') as stream:
                with sf.SoundFile(stream,mode='w',format='WAV',samplerate=44100,channels=2,subtype='DOUBLE') as writer:
                    reader.seek(0)
                    remaining=offset
                    while remaining:
                        block=reader.read(min(16384,remaining),dtype='float64',always_2d=True)
                        if not len(block) or not np.isfinite(block).all():
                            raise ValueError('Truncated or nonfinite deck prefix.')
                        writer.write(block)
                        remaining-=len(block)
                    writer.write(transformed)
            if file_hash(source)!=identity:
                raise ValueError('Prepared source changed during filtering.')
            if sf.info(destination).frames != len(reader):
                raise ValueError('Filtering changed the deck duration.')
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
    return {'status':'complete','source_sha256':identity,'output_sha256':file_hash(destination),
            'method':'Explicit outgoing filter sweep with smooth dry-to-wet insertion',
            'path':str(destination),'frames':offset+count,'sample_rate_hz':44100,
            'start_frame':offset,'end_frame':offset+count,'insertion_frames':insertion,
            'configuration':config,'implementation_fingerprint':fingerprint(config),
            'limits':['Explicit filter controls; no musical technique selection.',
                      'Smooth dry-to-filter insertion is not a perceptual click guarantee.',
                      'No normalization or true-peak limiting in the effect stage.']}
