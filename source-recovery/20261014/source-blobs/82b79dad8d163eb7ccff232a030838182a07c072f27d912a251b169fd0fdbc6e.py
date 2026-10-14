"""New controlled carriers; original all-set source geometry, no production edits."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

RATE=44100
TEMPOS=(90,92,94)
OFFSETS=(8300,34513,12300)
VOICES=(721,997,1423)
OTHERS=(330,440,550)
BASSES=(73,109,149)
DRUMS=(3900,5100,6500)


def raw(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def ref(path,**extra):
    path=Path(path).resolve();body=path.read_bytes()
    return {'path':str(path),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),**extra}


def save(path,value):
    with Path(path).open('xb') as stream:stream.write(raw(value))
    return ref(path)


def make_sources(folder):
    import numpy as np
    import soundfile as sf
    folder=Path(folder);rows=[]
    for i,(bpm,offset,voice,other) in enumerate(zip(TEMPOS,OFFSETS,VOICES,OTHERS)):
        beats=[offset+round(Fraction(k*60*RATE,bpm)) for k in range(65)]
        frames=beats[-1];time=np.arange(frames,dtype=np.float64)/RATE
        signals={}
        for name,frequency,amplitude in [('bass',BASSES[i],.02),('other',other,.04),('vocals',voice,.03)]:
            wave=amplitude*np.sin(2*np.pi*frequency*time)
            signals[name]=np.stack((wave,.8*wave),axis=1).astype(np.float32)
        signals['drums']=np.zeros((frames,2),dtype=np.float32)
        positions=np.arange(-441,442)
        pulse=.01*np.hanning(len(positions))*np.cos(2*np.pi*DRUMS[i]*positions/RATE)
        for frame in beats[:-1]:
            lo,hi=max(0,frame-441),min(frames,frame+442)
            signals['drums'][lo:hi]+=pulse[lo-(frame-441):hi-(frame-441),None]
        source_path=folder/f'track-{i}.wav'
        pcm=sum((v.astype(np.float64) for v in signals.values()),np.zeros((frames,2))).astype(np.float32)
        sf.write(source_path,pcm,RATE,subtype='FLOAT')
        source=ref(source_path,frames=frames,sample_rate_hz=RATE,channels=2)
        stems=[]
        for name,signal in signals.items():
            path=folder/f'track-{i}-{name}.wav';sf.write(path,signal,RATE,subtype='FLOAT')
            stems.append({'name':name,**ref(path),'frames':frames,'sample_rate_hz':RATE,'channels':2,
                          'time_origin_seconds':0,'normalization_applied':False})
        separation={'status':'complete','source':source['path'],'source_sha256':source['sha256'],
            'canonical_path':source['path'],'canonical_sha256':source['sha256'],'canonical_frames':frames,
            'duration_seconds':frames/RATE,'stems':stems,
            'producer':{'kind':'owned_aligned_test_stems','policy_id':'owned-generated-intro-control-v1'}}
        rows.append({'source':source,'bpm':bpm,'beats':beats,
                     'separation_reference':save(folder/f'track-{i}-separation.json',separation)})
    return rows


def spectrum(samples):
    import numpy as np
    samples=np.asarray(samples,dtype=np.float64)
    window=np.hanning(len(samples));magnitude=2*np.abs(np.fft.rfft(samples*window))/window.sum()
    frequencies=np.fft.rfftfreq(len(samples),1/RATE)
    return frequencies,magnitude


def carrier(samples,frequency):
    f,m=spectrum(samples)
    return float(m[abs(f-frequency)<=2].max(initial=0))


def drum_energy(samples,frequency):
    import numpy as np
    samples=np.asarray(samples,dtype=np.float64)
    transformed=np.fft.rfft(samples);f=np.fft.rfftfreq(len(samples),1/RATE)
    return float(2*np.sum(np.abs(transformed[(f>=frequency-200)&(f<=frequency+200)])**2)/len(samples)**2)
