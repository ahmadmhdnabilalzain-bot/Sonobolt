"""Acoustic scan of Citizen DJ one-shots: voicing, pitch stability, noise floor, hiss, attack, tail (dryness proxy)."""
import sys, json, glob, os
import numpy as np, soundfile as sf, librosa
from concurrent.futures import ProcessPoolExecutor

def analyse(p):
    try:
        x, sr = sf.read(p, always_2d=True)
    except Exception as e:
        return dict(file=os.path.basename(p), error=str(e))
    m = x.mean(axis=1)
    dur = len(m) / sr
    y = librosa.resample(m, orig_sr=sr, target_sr=16000) if sr != 16000 else m
    hop = 160
    f0, vflag, vprob = librosa.pyin(y, fmin=70, fmax=700, sr=16000, frame_length=1024, hop_length=hop)
    rms = librosa.feature.rms(y=y, frame_length=640, hop_length=hop)[0]
    n = min(len(rms), len(vflag)); rms, vflag, f0, vprob = rms[:n], vflag[:n], f0[:n], vprob[:n]
    rdb = 20*np.log10(rms+1e-9); top = rdb.max()
    loud = rdb > top - 20
    # longest voiced run with stable pitch (semitone std <= 0.6 over the run)
    best = (0, 0, 0); i = 0
    while i < n:
        if vflag[i] and loud[i]:
            j = i
            while j < n and vflag[j] and loud[j]: j += 1
            seg = f0[i:j]
            if j - i >= 3:
                st = 12*np.log2(seg/np.nanmedian(seg))
                # trim to most stable sub-run greedily: use whole run std
                best = max(best, (j - i, float(np.nanstd(st)), i), key=lambda b: b[0] if b[1] <= 1.0 else 0)
            i = j
        else:
            i += 1
    run_s = best[0]*hop/16000
    # noise floor: 10th pct frame vs 95th
    floor = float(np.percentile(rdb, 10) - np.percentile(rdb, 95))
    # hiss: energy 6-8 kHz in the quietest 20% of frames vs loud frames' 300-3k
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))**2
    fr = librosa.fft_frequencies(sr=16000, n_fft=1024)
    k = min(S.shape[1], n)
    hi = S[(fr>=5000)&(fr<7800)][:, :k].sum(0); mid = S[(fr>=300)&(fr<3000)][:, :k].sum(0)
    q = rdb[:k] <= np.percentile(rdb[:k], 20)
    hiss_db = float(10*np.log10(hi[q].mean()+1e-12) - 10*np.log10(mid[loud[:k]].mean()+1e-12))
    flat = librosa.feature.spectral_flatness(S=S)[0][:k]
    # attack: frames from -30 dB under peak to -3 dB under peak at the first loud onset
    on = np.argmax(rdb > top - 30); pk = np.argmax(rdb > top - 3)
    attack_ms = float(max(0, pk - on) * hop / 16)
    # edges: level at start/end vs peak (isolated word = both low)
    head_db = float(rdb[:3].mean() - top); tail_db = float(rdb[-3:].mean() - top)
    # tail decay after last loud frame: ms to fall 30 dB (dryness proxy, short = dry)
    last = np.flatnonzero(rdb > top - 6)[-1]
    after = np.flatnonzero(rdb[last:] < top - 30)
    decay_ms = float(after[0]*hop/16) if len(after) else None
    return dict(file=os.path.basename(p), sr=sr, ch=x.shape[1], dur=round(dur,3), peak_dbfs=round(float(20*np.log10(np.abs(m).max()+1e-9)),1),
                voiced=round(float(np.mean(vflag[loud])),2), stable_run_s=round(run_s,3), stable_run_st=round(best[1],2),
                f0_med=round(float(np.nanmedian(f0[vflag])) if vflag.any() else 0,1),
                floor_db=round(floor,1), hiss_db=round(hiss_db,1), flat_loud=round(float(np.median(flat[loud[:k]])),3),
                attack_ms=round(attack_ms,1), head_db=round(head_db,1), tail_db=round(tail_db,1), decay_ms=decay_ms)

if __name__ == "__main__":
    files = sorted(glob.glob(os.path.join(sys.argv[1], "*.wav")))
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(analyse, files, chunksize=16))
    json.dump(rows, open(sys.argv[2], "w"), indent=0)
    print(len(rows))
