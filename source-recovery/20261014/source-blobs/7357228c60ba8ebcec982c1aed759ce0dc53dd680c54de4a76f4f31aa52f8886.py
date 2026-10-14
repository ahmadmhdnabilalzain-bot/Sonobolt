"""Read source stem openings and compare onset/cadence evidence, not musical labels."""
from pathlib import Path
import json, hashlib
import numpy as np
import soundfile as sf
from scipy.signal import stft, find_peaks, butter, sosfiltfilt
from scipy.ndimage import uniform_filter1d
HERE=Path(__file__).resolve().parent
FOLDER=HERE.parent/'opening'
rows={}
STEMS={}
metadata=json.loads((FOLDER/'OPENING.json').read_text())
for name in ('original','drums','bass','other','vocals'):
    path=FOLDER/(name+'-opening.wav')
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    assert sha==metadata['sources'][name]['sha256']
    x,rate=sf.read(path,always_2d=True,dtype='float32')
    assert rate==44100 and len(x)==8*rate
    STEMS[name]=x
    mono=x.astype(float).mean(axis=1)
    freq,t,z=stft(mono,fs=rate,nperseg=2048,noverlap=2048-128,boundary='zeros')
    mag=abs(z)
    mask=(freq>=150)&(freq<=6000)
    # Raw positive magnitude changes plus frequency-wise normalizing suppress
    # the domination of any one continuous high-energy frequency.
    flux=np.r_[0,np.mean(np.maximum(0,np.diff(mag[mask],axis=1)),axis=0)]
    norm=mag[mask]/np.maximum(1e-7,np.percentile(mag[mask],75,axis=1)[:,None])
    normflux=np.r_[0,np.mean(np.maximum(0,np.diff(norm,axis=1)),axis=0)]
    p,_=find_peaks(flux,distance=round(.12/(128/rate)),prominence=max(1e-7,flux.max()*.015))
    q,_=find_peaks(normflux,distance=round(.12/(128/rate)),prominence=normflux.max()*.02)
    events=[{'seconds':round(float(t[i]),5),'flux':float(flux[i]),'normalized_flux':float(normflux[i])} for i in p]
    normalized=[{'seconds':round(float(t[i]),5),'flux':float(flux[i]),'normalized_flux':float(normflux[i])} for i in q]
    rows[name]={'sha256_verified':sha,'rms_first1_66':float(np.sqrt(np.mean(x[:round(1.66*rate)].astype(float)**2))),'rms_first8':float(np.sqrt(np.mean(x.astype(float)**2))),'peak':float(abs(x).max()),'raw_flux_peaks':events,'normalized_flux_peaks':normalized}
    if name=='other':
        fingerprints=[]
        for candidate in (.8,1.66,3.4,5.14,6.88):
            chunk=mono[round(candidate*rate):round((candidate+.1)*rate)]
            spectrum=abs(np.fft.rfft(chunk*np.hanning(len(chunk))))**2
            f=np.fft.rfftfreq(len(chunk),1/rate)
            band=spectrum[(f>=150)&(f<=6000)]
            flatness=float(np.exp(np.mean(np.log(np.maximum(1e-20,band))))/np.mean(band))
            fingerprints.append({'candidate_source_seconds':candidate,'spectral_flatness_150_6000':flatness,'rms':float(np.sqrt(np.mean(chunk**2)))})
        rows[name]['candidate_fingerprints']=fingerprints
period=60/138
filtered=sosfiltfilt(butter(4,(150,2000),btype='bandpass',fs=rate,output='sos'),STEMS['other'].astype(float),axis=0)
energy=uniform_filter1d(np.mean(filtered**2,axis=1),round(.005*rate))
a,b=round(1.60*rate),round(1.75*rate)
floor=float(np.min(energy[a:round(1.66*rate)]))
peak=float(np.max(energy[a:b]))
entry_attack={'band_hz':[150,2000],'envelope_seconds':.005,'candidate_nominal_seconds':1.66,
 'relative10_percent_rise_seconds':float((a+np.flatnonzero(energy[a:b]>floor+.1*(peak-floor))[0])/rate),
 'relative20_percent_rise_seconds':float((a+np.flatnonzero(energy[a:b]>floor+.2*(peak-floor))[0])/rate),
 'energy_peak_seconds':float((a+np.argmax(energy[a:b]))/rate),
 'two_bar_flux_repeat_seconds':5.14902-1.66893}
cadence=[]
for phase in (.8,1.66):
    relevant=[e for e in rows['other']['raw_flux_peaks'] if e['seconds']>1.4]
    errors=[]
    for e in relevant:
        dist=(e['seconds']-phase+period/2)%period-period/2
        errors.append({'source_seconds':e['seconds'],'nearest_138bpm_phase_error_ms':round(dist*1000,3),'flux':e['flux']})
    cadence.append({'candidate_phase_seconds':phase,'beat_period_seconds':period,'events':errors})
result={'schema':'djai.independent-source-opening-stem-observations','status':'complete','stems':rows,'entry_attack':entry_attack,'cadence':cadence,'limits':['Spectral flux detects changes, not meter or semantic downbeats.','Frequency-flatness difference supports noisy pickup vs pitched entry only heuristically.','138 BPM is tested as a provided candidate, not estimated here.']}
(HERE/'STEM-REVIEW.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'stem_levels':{k:{key:r[key] for key in ('rms_first1_66','rms_first8','peak')} for k,r in rows.items()},'entry_attack':entry_attack,'fingerprints':rows['other']['candidate_fingerprints']},indent=2))
