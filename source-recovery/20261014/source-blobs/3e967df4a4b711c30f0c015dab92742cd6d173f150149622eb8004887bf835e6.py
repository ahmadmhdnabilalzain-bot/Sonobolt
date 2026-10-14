"""Independent read-only actual PCM junction measurements, not an audition."""
import json
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt, find_peaks
from scipy.ndimage import uniform_filter1d

HERE = Path(__file__).resolve().parent
ROOT = Path('C:/Users/Opera/Projects/DJAI')
FOLDER = ROOT / 'demo-output/right-now-intro-original-v5'
full, rate = sf.read(FOLDER / 'Right Now (Na Na Na) - Accepted Intro and Original Song v5.wav', dtype='float32', always_2d=True)
intro, irate = sf.read(FOLDER / 'Right Now (Na Na Na) - Accepted Intro.wav', dtype='float32', always_2d=True)
assert irate == rate == 44100 and np.array_equal(full[:len(intro)], intro)
original = full[len(intro):]
bins=[]
energies={}
for label, lo, hi in [('low',25,150),('mid',150,2000),('high',2000,10000)]:
    filtered=sosfiltfilt(butter(4,(lo,hi),btype='bandpass',fs=rate,output='sos'),original[:10*rate].astype(float),axis=0)
    energy=uniform_filter1d(np.mean(filtered**2,axis=1),round(.01*rate))
    energies[label]=energy
    for start in np.arange(0,4,.1):
        a,b=round(start*rate),round((start+.1)*rate)
        bins.append({'band':label,'source_seconds':round(float(start),3),'rms_dbfs':round(float(10*np.log10(max(1e-20,np.mean(energy[a:b])))),3)})
events={}
for label,e in energies.items():
    p,_=find_peaks(e,distance=round(.07*rate),prominence=max(1e-8,float(np.max(e))*.01))
    events[label]=[{'seconds':round(float(x/rate),5),'energy_dbfs':round(float(10*np.log10(e[x])),3)} for x in p if x<4*rate]
seam_rows=[]
for start in np.arange(12,18,.1):
    chunk=full[round(start*rate):round((start+.1)*rate)]
    seam_rows.append({'output_seconds':round(float(start),3),'rms_dbfs':round(float(20*np.log10(max(1e-10,np.sqrt(np.mean(chunk.astype(float)**2))))),3),'peak':float(np.max(abs(chunk)))})
silence = np.mean(original[:4*rate].astype(float)**2,axis=1) < 10**(-70/10)
# Runs of near silence show an actual gap, not merely low energy instrumentation.
edges=np.diff(np.r_[False,silence,False].astype(int))
runs=[{'source_start_seconds':int(a)/rate,'duration_seconds':int(b-a)/rate} for a,b in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1)) if b-a>=rate*.01]
result={'schema':'djai.independent-v5-boundary-pcm-diagnosis','status':'complete','rate':rate,'intro_frames':len(intro),'intro_end_seconds':len(intro)/rate,'original_start_output_seconds':len(intro)/rate,'original_frames':len(original),'original_has_appended_digital_gap':False,'source_near_silence_runs_over_10ms_first4s':runs,'source_band_peak_events_first4s':events,'source_rms_100ms_bins':bins,'junction_rms_100ms_bins':seam_rows,'limits':['No source stem inspection yet. Band peaks are not downbeat labels.','These actual PCM observations do not constitute subjective listening or certify musical phase.']}
(HERE/'BOUNDARY-REVIEW.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('source_rms_100ms_bins','junction_rms_100ms_bins')},indent=2))
