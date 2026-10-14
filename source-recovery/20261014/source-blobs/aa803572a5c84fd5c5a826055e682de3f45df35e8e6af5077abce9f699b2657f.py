"""Independent chunked FLOAT PCM level review; no audio mutation."""
import json
from pathlib import Path
import struct
import numpy as np

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
D = ROOT / 'demo-output/right-now-original-kick-v4'

def pcm(name):
    path = D / name
    with path.open('rb') as f:
        magic, size, kind = struct.unpack('<4sI4s', f.read(12))
        assert magic == b'RIFF' and kind == b'WAVE'
        while f.tell() < size + 8:
            tag, n = struct.unpack('<4sI', f.read(8)); start = f.tell()
            if tag == b'fmt ': fmt = struct.unpack('<HHIIHH', f.read(16))
            if tag == b'data': offset, length = start, n
            f.seek(start+n+n%2)
    assert fmt[0:3] == (3,2,44100) and fmt[-1] == 32
    return np.memmap(path, dtype='<f4', mode='r', offset=offset, shape=(length//8,2))

def db(x): return float(20*np.log10(max(float(x),1e-12)))
def stats(x):
    x = np.asarray(x, dtype='float64')
    return {'peak_dbfs':db(np.max(np.abs(x))), 'rms_dbfs':db(np.sqrt(np.mean(x*x))),
            'band_25_130_rms_dbfs':band_rms(x,25,130), 'band_150_2000_rms_dbfs':band_rms(x,150,2000)}

def band_rms(x,lo,hi):
    # Rectangular FFT Parseval energy; diagnostic spectrum, no filter or synthesis.
    n=len(x); f=np.fft.rfftfreq(n,1/44100); z=np.fft.rfft(x,axis=0)
    weights=np.full(len(f),2.);weights[0]=1
    if n%2==0:weights[-1]=1
    energy=np.sum(np.abs(z[(f>=lo)&(f<hi)])**2*weights[(f>=lo)&(f<hi),None])/(n*n*x.shape[1])
    return db(np.sqrt(energy))

def filtered(x,lo,hi):
    # Full retained interval with reflected padding reduces discontinuity leakage
    # when examining short attack windows. This produces diagnostic PCM only.
    x=np.asarray(x,dtype='float64'); pad=min(len(x)-1,44100)
    y=np.pad(x,((pad,pad),(0,0)),mode='reflect');n=len(y)
    f=np.fft.rfftfreq(n,1/44100);z=np.fft.rfft(y,axis=0)
    z[(f<lo)|(f>=hi)]=0
    return np.fft.irfft(z,n=n,axis=0)[pad:pad+len(x)]

result=json.loads((D/'RENDER-RESULT.json').read_text())
main=pcm('Right Now (Na Na Na) - Original Kick Groove Remake v4.wav')
support=pcm('Right Now (Na Na Na) - Added Source Kick Support v4.wav')
intro=pcm('Right Now (Na Na Na) - Source Kick Groove v4.wav')
drums=pcm('Source - four-bar-original-drums.wav')
kick=pcm('Source - four-bar-kick-focused.wav')
segments=[]
for a,b in [(0,12.18),(14,20),(20,30),(30,40),(40,50),(50,60),(60,70),(198,205)]:
    a,b=round(a*44100),round(b*44100)
    x,y=np.asarray(main[a:b]),np.asarray(support[a:b]); residual=x-y
    segments.append({'output_seconds':[a/44100,b/44100], 'support':stats(y),'full':stats(x),
                     'residual_full_minus_added_support':stats(residual)})

events=[]
ingress=result['original_ingress_frame']
for e in result['planned_source_groove_events']:
    frame=e['frame']+ingress
    if not 14*44100 <= frame < 50*44100:continue
    n=round(.08*44100);x=np.asarray(main[frame:frame+n]);y=np.asarray(support[frame:frame+n]);residual=x-y
    events.append({'frame':frame,'seconds':frame/44100,'support':stats(y),'residual':stats(residual),
                   'attack_band_support_to_residual_db':band_rms(y,150,2000)-band_rms(residual,150,2000)})

phrase_events=result['source_kick_extraction']['phrase_events']
donor=[]
for e in phrase_events:
    f=e['relative_frame'];n=round(.08*44100)
    if f+n>len(kick): continue
    x=np.asarray(drums[f:f+n]);y=np.asarray(kick[f:f+n])
    donor.append({'offset_seconds':f/44100,'kick':stats(y),'source_drums':stats(x),
                  '150_2000_extraction_loss_db':band_rms(y,150,2000)-band_rms(x,150,2000),
                  'late_28_80ms_loss_db':band_rms(y[1235:],150,2000)-band_rms(x[1235:],150,2000)})

payload={'status':'complete','global_gain':result['global_constant_attenuation'],
         'global_gain_db':db(result['global_constant_attenuation']),'segments':segments,'events_first_50_seconds':events,
         'source_phrase_attack_retention':donor,'summary':{
           'body_attack_support_to_residual_median_db':float(np.median([e['attack_band_support_to_residual_db'] for e in events])),
           'source_attack_band_retention_median_db':float(np.median([e['150_2000_extraction_loss_db'] for e in donor])),
           'source_late_attack_retention_median_db':float(np.median([e['late_28_80ms_loss_db'] for e in donor]))},
         'limits':['Residual is full mix minus added support, not isolated vocals.',
                   'FFT band energy is a diagnostic, not playback audibility or precise musical phase proof.',
                   'Native drums are retained in the residual; support-only levels must not describe total kick energy.']}
df=filtered(drums,150,2000);kf=filtered(kick,150,2000)
accurate_donor=[]
for e in phrase_events:
    f=e['relative_frame']; n=round(.08*44100)
    if f+n>len(kick):continue
    late=round(.028*44100)
    source_rms=np.sqrt(np.mean(df[f:f+n]**2));kick_rms=np.sqrt(np.mean(kf[f:f+n]**2))
    source_late=np.sqrt(np.mean(df[f+late:f+n]**2));kick_late=np.sqrt(np.mean(kf[f+late:f+n]**2))
    # Signed attack timing comparison identifies losses around estimated onset.
    aa=max(0,f-round(.035*44100));bb=min(len(kick),f+round(.060*44100))
    source_peak=aa+int(np.argmax(np.mean(df[aa:bb]**2,axis=1)))
    kick_peak=aa+int(np.argmax(np.mean(kf[aa:bb]**2,axis=1)))
    accurate_donor.append({'offset_seconds':f/44100,'source_band_rms_dbfs':db(source_rms),
                         'kick_band_rms_dbfs':db(kick_rms),'retention_db':db(kick_rms)-db(source_rms),
                         'late_28_80ms_retention_db':db(kick_late)-db(source_late),
                         'source_band_peak_vs_declared_onset_ms':(source_peak-f)/44.1,
                         'kick_band_peak_vs_source_peak_ms':(kick_peak-source_peak)/44.1})
mf=filtered(main[:80*44100],150,2000);sf=filtered(support[:80*44100],150,2000)
accurate_events=[]
for e in events:
    f=e['frame'];n=round(.08*44100)
    a=sf[f:f+n];b=mf[f:f+n]-a
    accurate_events.append({'seconds':f/44100,'support_band_rms_dbfs':db(np.sqrt(np.mean(a*a))),
                           'residual_band_rms_dbfs':db(np.sqrt(np.mean(b*b))),
                           'support_to_residual_db':db(np.sqrt(np.mean(a*a)))-db(np.sqrt(np.mean(b*b)))})
payload['full_interval_filtered_source_attack_retention']=accurate_donor
payload['full_interval_filtered_body_attack_levels']=accurate_events
payload['summary']['accurate_source_retention_median_db']=float(np.median([e['retention_db'] for e in accurate_donor]))
payload['summary']['accurate_source_late_retention_median_db']=float(np.median([e['late_28_80ms_retention_db'] for e in accurate_donor]))
payload['summary']['accurate_body_attack_support_residual_median_db']=float(np.median([e['support_to_residual_db'] for e in accurate_events]))
Path(__file__).with_name('LEVEL-REVIEW.json').write_text(json.dumps(payload,indent=2)+'\n')
print(json.dumps({'status':'complete','summary':payload['summary'],'accurate_donor':accurate_donor},indent=2))
