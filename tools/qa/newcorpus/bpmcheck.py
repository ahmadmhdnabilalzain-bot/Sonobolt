import os
WORK = os.environ.get("DJAI_WORK", "/home/claude/work")
import sys, json, numpy as np, librosa
for nn in sys.argv[1:]:
    y, sr = librosa.load(f"{WORK}/inputs/{nn}.mp3", sr=22050, mono=True, offset=30, duration=90)
    oenv = librosa.onset.onset_strength(y=y, sr=sr)
    t_def = float(librosa.feature.tempo(onset_envelope=oenv, sr=sr)[0])
    t_120 = float(librosa.feature.tempo(onset_envelope=oenv, sr=sr, start_bpm=120, prior=None)[0]) if False else None
    rec = json.load(open(f"{WORK}/tracks/{nn}/analysis.json"))
    b = np.asarray(rec["grid"]["beats"]) if "beats" in rec["grid"] else None
    ibi = np.diff(b) if b is not None else None
    # beat-grid fit: onset strength at grid beats vs at off-beats
    ot = librosa.times_like(oenv, sr=sr) + 30
    def strength(ts):
        ts = ts[(ts > 31) & (ts < 119)]
        return float(np.mean(np.interp(ts, ot, oenv)))
    on = strength(b); off = strength(b[:-1] + np.diff(b) / 2)
    print(nn, f"engine {rec['grid']['bpm']:.1f}  librosa {t_def:.1f}  ibi_cv {np.std(ibi)/np.mean(ibi):.3f}  onset@beat/offbeat {on/off:.2f}")
