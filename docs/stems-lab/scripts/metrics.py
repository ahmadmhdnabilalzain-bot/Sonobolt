"""Compare stem sets against MVSEP stems and the mix on one window of a song.
usage: -I metrics.py NN START DUR name=dir [name=dir ...]   (start/dur in seconds; dir holds <stem>.wav decoded/aligned to window)
Writes out/metrics_NN.json. MVSEP is a reference, not ground truth."""
import json, os, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import correlate, butter, sosfilt
DJ = os.environ['DJ'].replace('/c/', 'C:/'); W = DJ + '/work'; SR = 44100
def dec(p):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(b, '<f4').reshape(-1, 2).astype(np.float64)
def lag(ref, y, maxs=8820):
    """Samples y is LATE against ref (+ = late), corr at that lag. Middle 30 s."""
    n = min(len(ref), len(y)); w = min(n, 30 * SR); a = max(maxs, (n - w) // 2); b = min(n - maxs, a + w)
    r = ref[a:b].mean(1); s = y[a:b].mean(1)
    c = correlate(s, r, mode='same', method='fft')
    mid = len(c) // 2; seg = c[mid - maxs:mid + maxs + 1]; L = int(np.argmax(seg)) - maxs
    s2 = y[a + L:b + L].mean(1)
    return L, float(np.dot(r, s2) / (np.linalg.norm(r) * np.linalg.norm(s2) + 1e-20))
def shift(y, L):
    if L == 0: return y
    z = np.zeros_like(y)
    if L > 0: z[:len(y) - L] = y[L:]
    else: z[-L:] = y[:L]
    return z
def si_sdr(est, ref):
    e, r = est.ravel(), ref.ravel(); a = np.dot(e, r) / (np.dot(r, r) + 1e-20); t = a * r; d = e - t
    return float(10 * np.log10(np.dot(t, t) / (np.dot(d, d) + 1e-20) + 1e-20))
def si_sdr_med(est, ref, win=SR):
    v = []
    for i in range(0, len(ref) - win, win):
        if np.mean(ref[i:i + win] ** 2) > 1e-6: v.append(si_sdr(est[i:i + win], ref[i:i + win]))
    return float(np.median(v)) if v else None
def db(x): return float(10 * np.log10(x + 1e-20))
def transients(drums, anchors):
    """Measured at the same hit times for every model (anchors from the MVSEP drums). 1 ms RMS envelope."""
    m = drums.mean(1); h = int(SR * .001); e = np.sqrt(np.convolve(m ** 2, np.ones(h) / h, 'same')) + 1e-9
    rise, jump, crest = [], [], []
    for t in anchors:
        a, b = t - int(.03 * SR), t + int(.015 * SR)
        if a < 0 or b >= len(e): continue
        seg = e[a:b]; p = int(np.argmax(seg)); pk = seg[p]
        pre = seg[:p + 1]
        i10 = np.where(pre <= .1 * pk)[0]; i90 = np.where(pre >= .9 * pk)[0]
        if len(i10) and len(i90): rise.append((i90[0] - i10[-1]) / SR * 1e3 if i90[0] > i10[-1] else np.nan)
        j = max(0, p - int(.01 * SR)); jump.append(20 * np.log10(pk / seg[j]))
        w = m[a:b]; crest.append(20 * np.log10(np.max(np.abs(w)) / (np.sqrt(np.mean(w ** 2)) + 1e-12)))
    return dict(hits=len(jump), rise_10_90_ms=float(np.nanmedian(rise)), jump_10ms_db=float(np.median(jump)), crest_db=float(np.median(crest)))
def hits(drums, n=200):
    m = drums.mean(1); h = int(SR * .005); e = np.sqrt(np.convolve(m ** 2, np.ones(h) / h, 'same'))
    d = np.diff(e, prepend=0); d[d < 0] = 0; o = []
    g = int(SR * .08)
    for i in np.argsort(d)[::-1]:
        if all(abs(i - j) >= g for j in o): o.append(int(i))
        if len(o) >= n: break
        if len(o) and d[i] < .1 * d[o[0]]: break
    return sorted(o)

nn, start, dur = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); a0, a1 = int(start * SR), int((start + dur) * SR)
mix_full = dec(f'{W}/inputs/{nn}.mp3')
mv_full = {k: dec(f'{W}/mvsep/{nn}/{k}.mp3') for k in ('vocals', 'drums', 'bass', 'guitar', 'piano', 'other')}
n = min(len(mix_full), *[len(v) for v in mv_full.values()]); mix_full = mix_full[:n]
mv_sum = sum(v[:n] for v in mv_full.values())
mvL, mvC = lag(mix_full, mv_sum)
res = {'song': nn, 'window': [start, dur], 'mvsep_full_song_lag_samples': mvL, 'mvsep_corr': mvC}
mv = {k: shift(v[:n], mvL)[a0:a1] for k, v in mv_full.items()}
mix = mix_full[a0:a1]
words = json.load(open(f'{W}/tracks/{nn}/asr_mvsep.json', encoding='utf8'))['words']
# Unsung mask: >=2 s gaps between ASR words, with 0.5 s guards.
ts = sorted((w['start'], w['end']) for w in words); unsung = []; p = 0.
for s, e in ts + [(len(mix_full) / SR, 0)]:
    if s - p >= 2.0: unsung.append((p + .5, s - .5))
    p = max(p, e)
mask = np.zeros(a1 - a0, bool)
for s, e in unsung:
    i, j = max(int(s * SR) - a0, 0), min(int(e * SR) - a0, a1 - a0)
    if j > i: mask[i:j] = True
res['unsung_s_in_window'] = float(mask.sum() / SR)
anch = hits(mv['drums'])
def report(name, st):
    r = {}
    fm = {k: v for k, v in st.items()}
    four = {'vocals': fm['vocals'], 'drums': fm['drums'], 'bass': fm['bass']}
    four['other3'] = sum(fm[k] for k in ('other', 'guitar', 'piano') if k in fm)
    mv4 = {'vocals': mv['vocals'], 'drums': mv['drums'], 'bass': mv['bass'], 'other3': mv['other'] + mv['guitar'] + mv['piano']}
    r['si_sdr_vs_mvsep_db'] = {k: round(si_sdr(four[k], mv4[k]), 2) for k in four}
    r['si_sdr_median_1s_db'] = {k: round(si_sdr_med(four[k], mv4[k]), 2) for k in four}
    for k in ('guitar', 'piano', 'other'):
        if k in fm and 'guitar' in fm and 'piano' in fm: r['si_sdr_vs_mvsep_db'][k + '_6s'] = round(si_sdr(fm[k], mv[k]), 2)
    if mask.any():
        v = fm['vocals'][mask]; r['unsung_vocal_rms_rel_mix_db'] = round(db(np.mean(v ** 2)) - db(np.mean(mix[mask] ** 2)), 2)
        r['unsung_vocal_rms_dbfs'] = round(db(np.mean(v ** 2)), 2)
        nv = fm['vocals'][~mask]
        if len(nv): r['sung_vocal_rms_dbfs'] = round(db(np.mean(nv ** 2)), 2)
    r['stem_rms_dbfs'] = {k: round(db(np.mean(fm[k] ** 2)), 1) for k in fm}
    if mask.any():
        # 1-s windows inside the ASR-unsung zones: the quiet tail is the least likely to hold real singing.
        seg = [(db(np.mean(fm['vocals'][i:i + SR] ** 2)), db(np.mean(mix[i:i + SR] ** 2))) for i in range(0, len(mix) - SR, SR) if mask[i:i + SR].all()]
        rel = sorted(a - b for a, b in seg)
        r['unsung_vocal_rel_mix_1s_db'] = dict(n=len(rel), p10=round(rel[len(rel) // 10], 1), p50=round(rel[len(rel) // 2], 1), p90=round(rel[9 * len(rel) // 10], 1))
    r['transients'] = {k: round(v, 2) for k, v in transients(fm['drums'], anch).items()}
    s = sum(fm.values()); r['sum_residual_vs_mix_db'] = round(db(np.mean((s - mix) ** 2)) - db(np.mean(mix ** 2)), 2)
    res[name] = r
report('mvsep(ref itself)', mv)
for arg in sys.argv[4:]:
    name, d = arg.split('=', 1); st = {}
    for f in os.listdir(d):
        if f.endswith('.wav'):
            x, sr = sf.read(os.path.join(d, f), dtype='float64', always_2d=True); assert sr == SR; st[f[:-4]] = x
    if not st: continue
    L0 = min(len(v) for v in st.values()); st = {k: v[:L0] for k, v in st.items()}
    # dirs hold the window only: compare to the same window of the mix, measuring lag first.
    m0 = mix_full[a0:a0 + L0]; L, C = lag(m0, sum(st.values()))
    st = {k: shift(v, L)[:a1 - a0] for k, v in st.items()}
    report(name, st); res[name]['lag_vs_mix_samples'] = L; res[name]['lag_corr'] = round(C, 5)
    res[name]['n'] = L0
json.dump(res, open(f'{os.path.dirname(os.path.abspath(__file__))}/../out/metrics_{nn}.json', 'w'), indent=1); print(json.dumps(res, indent=1))
