import json, os, numpy as np, soundfile as sf, librosa
D = "/home/user/research/scratching/sounds/citizen-dj/pack/one_shots"
rows=[r for r in json.load(open("cdj_scan.json")) if "error" not in r]
asr=json.load(open("asr_all.json"))
cand=[r for r in rows if r['stable_run_s']>=0.28 and 90<=r['f0_med']<=450]
out=[]
for r in cand:
    x, sr = sf.read(os.path.join(D, r['file']), always_2d=True)
    y = librosa.resample(x.mean(1), orig_sr=sr, target_sr=11025)
    f0, v, _ = librosa.pyin(y, fmin=80, fmax=500, sr=11025, frame_length=1024, hop_length=110)
    rms = librosa.feature.rms(y=y, frame_length=441, hop_length=110)[0]; n=min(len(rms),len(v)); v=v[:n]; f0=f0[:n]; rms=rms[:n]
    loud = 20*np.log10(rms+1e-9) > 20*np.log10(rms.max()) - 15
    best=(0,0)
    i=0
    while i<n:
        if v[i] and loud[i]:
            j=i
            while j<n and v[j] and loud[j]: j+=1
            if j-i>best[1]-best[0]: best=(i,j)
            i=j
        else: i+=1
    a,b=best
    seg=y[a*110:b*110]
    if len(seg)<1000: continue
    F=[]
    for k in range(0, len(seg)-512, 256):
        fr=seg[k:k+512]*np.hamming(512)
        A=librosa.lpc(fr, order=12)
        rts=[z for z in np.roots(A) if np.imag(z)>=0]
        fr_hz=sorted(np.angle(rts)*11025/(2*np.pi))
        fr_hz=[f for f in fr_hz if f>200]
        if len(fr_hz)>=2: F.append(fr_hz[:2])
    F=np.array(F)
    f1,f2=np.median(F[:,0]),np.median(F[:,1])
    st=np.nanstd(12*np.log2(f0[a:b]/np.nanmedian(f0[a:b])))
    out.append(dict(file=r['file'], text=asr.get(r['file'],"?"), run_s=round((b-a)*110/11025,2), f1=int(f1), f2=int(f2), f0=round(float(np.nanmedian(f0[a:b])),1), st=round(float(st),2),
                    start=round(a*110/11025,3), floor=r['floor_db'], hiss=r['hiss_db'], dur=r['dur']))
json.dump(out, open("formants.json","w"), indent=0)
ah=[o for o in out if 550<=o['f1']<=1000 and 900<=o['f2']<=1600]
ah.sort(key=lambda o:-o['run_s'])
for o in ah[:40]: print(o)
