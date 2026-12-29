"""Usage: PYTHONPATH=<dj-brain checkout>/src python tools/analysis/folds_per_sixteenth.py BUILD_FOLDER STEMS_DIR NUMBER   (the recording NN.mp3 lies beside STEMS_DIR).
Where in the bar each kind of event falls, folded per sixteenth over the song part of a finished build (events read on the parts, placed by the file's bars)."""
import sys, glob, json, numpy as np, librosa
from pathlib import Path
from scipy.signal import butter, sosfiltfilt
from djai.lean.song_check import engine, plain
from djai.lean import audio_io
build, stems = Path(sys.argv[1]), Path(sys.argv[2]).resolve(); n = sys.argv[3]
rep = json.load(open(glob.glob(str(build / "*_qa.json"))[0]))
src = Path(glob.glob(str(stems.parent / "*.mp3"))[0])
rep = engine.with_origin(rep, Path(glob.glob(str(build / "*_work"))[0]), src, stems)
y = plain.decode(glob.glob(str(build / "*.mp3"))[0], trimmed=True); x = audio_io.load(str(src)).mean(axis=1); sr = plain.RATE
their = 240/float(rep["one_tempo"]["native_bpm"]); E, B = float(rep["entry_s"]), float(rep["bar_s"])
st = {k: audio_io.load(str(stems / f"{k}.flac")).mean(axis=1) for k in ("drums", "bass", "vocals", "melody")}
walk = plain.compare_kicks(y, x, st["drums"], entry_s=E, bar_s=B, their_bar_s=their, about_s=rep["origin"]["first_beat_s"] + int(rep["entry_bar"])*their, intro_bars=8).walk
H = 256
def onsets(v, delta=0.07, floor_db=-25.0):
    env = librosa.onset.onset_strength(y=v.astype(np.float32), sr=sr, hop_length=H)
    fr = librosa.onset.onset_detect(onset_envelope=env, sr=sr, hop_length=H, delta=delta, wait=10)
    w = int(.08*sr); lv = np.array([np.sqrt(np.mean(v[f*H:f*H+w]**2) + 1e-20) for f in fr])
    keep = 20*np.log10(lv / np.percentile(lv, 95)) > floor_db
    return fr[keep]*H/sr, env[fr[keep]]
def chord_changes():
    v = st["melody"] + st["bass"]
    c = librosa.feature.chroma_cqt(y=v.astype(np.float32), sr=sr, hop_length=H)
    half = int(their/4*sr/H)                         # one beat each side
    nov = np.zeros(c.shape[1])
    for i in range(half, c.shape[1]-half):
        a, b = c[:, i-half:i].mean(1), c[:, i:i+half].mean(1)
        nov[i] = 1 - a @ b / (np.linalg.norm(a)*np.linalg.norm(b) + 1e-9)
    pk = librosa.util.peak_pick(nov, pre_max=half, post_max=half, pre_avg=2*half, post_avg=2*half, delta=0.01, wait=2*half)
    pk = pk[nov[pk] >= np.percentile(nov[pk], 50)]
    return pk*H/sr, nov[pk]
def line_starts():
    v = st["vocals"]; h = int(.02*sr)
    lv = np.array([20*np.log10(np.sqrt(np.mean(v[i:i+h]**2)) + 1e-9) for i in range(0, len(v)-h, h)])
    on = lv > np.percentile(lv, 95) - 25; out = []
    for i in range(15, len(on)-10):
        if on[i] and not on[i-12:i].any() and on[i:i+10].mean() > .6: out.append(i*h/sr)
    return np.array(out), np.ones(len(out))
low = sosfiltfilt(butter(4, 150, "lowpass", fs=sr, output="sos"), st["drums"]); high = sosfiltfilt(butter(4, 2500, "highpass", fs=sr, output="sos"), st["drums"])
kinds = [("bass starts", onsets(st["bass"])), ("chord changes", chord_changes()), ("sung line starts", line_starts()),
         ("melody starts", onsets(st["melody"])), ("low drum strokes", onsets(low)), ("high drum strokes", onsets(high))]
print("song %s: bars %d-%d; position in the bar as beat.sixteenth; counts per position" % (n, 9, 8 + len(walk)))
print("%-18s %5s | " % ("", "n") + " ".join("%4s" % f"{q+1}.{i+1}" for q in range(4) for i in range(4)) + " | on beat  16th before  half beat")
for name, (times, _) in kinds:
    hist = np.zeros(16)
    for here, there, long, like in walk:
        if like < 0.7: continue
        for t in times[(times >= there - long/32) & (times < there + long - long/32)]:
            hist[int(round((t - there)/long*16)) % 16] += 1
    tot = hist.sum()
    share = lambda ix: 100*hist[ix].sum()/max(tot, 1)
    print("%-18s %5d | " % (name, tot) + " ".join("%4d" % v for v in hist) + " |  %3.0f %%     %3.0f %%     %3.0f %%" % (share([0,4,8,12]), share([3,7,11,15]), share([2,6,10,14])))
ev = {}
for name, (times, _) in kinds:
    rows = [(9 + k, (t - there)/long*4) for k, (here, there, long, like) in enumerate(walk) if like >= 0.7
            for t in times[(times >= there - long/32) & (times < there + long - long/32)]]
    ev[name] = np.array(rows) if rows else np.zeros((0, 2))
print("per 16 bars: fullest sixteenth places in the beat (1 on the line, 2, 3 half, 4 the 16th before), share %")
for name in ("bass starts", "chord changes", "sung line starts", "low drum strokes", "high drum strokes"):
    out = []
    for a in range(9, 9 + len(walk), 16):
        r = ev[name][(ev[name][:, 0] >= a) & (ev[name][:, 0] < a + 16), 1]
        if len(r) < 3: out.append("b%d: n=%d" % (a, len(r))); continue
        h = np.bincount(np.round(r*4).astype(int) % 4, minlength=4)*100/len(r); o = np.argsort(h)[::-1]
        out.append("b%d: %d(%.0f) %d(%.0f) n=%d" % (a, o[0]+1, h[o[0]], o[1]+1, h[o[1]], len(r)))
    print("  %-17s" % name, " | ".join(out))
print("what carries each beat of the bar, with the lines where they are, a 16th earlier, half a beat later: share on the beat and count on beats 1 2 3 4")
for name, v in ev.items():
    out = []
    for label, shift in (("as is", 0.0), ("16th earlier", 0.25), ("half later", -0.5)):
        p = v[:, 1] + shift; on = np.abs(p - np.round(p)) <= .125
        b = np.bincount(np.floor(p[on] + .5).astype(int) % 4, minlength=4)
        out.append("%s: %.0f %% [%s]" % (label, 100*np.mean(on) if len(p) else 0, " ".join(str(x) for x in b)))
    print("  %-17s n=%-5d" % (name, len(v)), " | ".join(out))
