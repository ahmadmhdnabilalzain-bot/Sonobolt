"""Three-stem cleanliness on the 60 s windows: drums, vocals, melody (= mix - drums - vocals).
usage: -I clean3.py   Writes out/build/clean3.json. MVSEP supplies only masks and scoring; it is a reference, not truth, and is itself the uncleared SW model.
Leak metrics (dB, lower is cleaner, compare with the 'ref' row which is the metric's floor):
  voc_in_X_sung/unsung  energy of stem X in cells dominated by the reference vocal, relative to X's energy
  mel_in_D              energy of the drum stem in cells dominated by reference melody, relative to drum energy
  tonal_D               reference-free: strongly tonal share of drum energy above 150 Hz (median-filter harmonic vs percussive)"""
import json, os, sys
import numpy as np, soundfile as sf
from scipy.ndimage import median_filter
from scipy.signal import stft, istft
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import dec, si_sdr, rd, W, L, SR, WIN
from assemble import greedy_residual
NF, HOP = 2048, 512; KW = dict(nperseg=NF, noverlap=NF - HOP)
P9 = 'vocal bass guitar piano keys synth strings accordion organ'.split()
fr = np.fft.rfftfreq(NF, 1 / SR)
def S(x): return np.stack([stft(x[:, c], **KW)[2] for c in range(2)])
def iS(Z, n): return np.stack([istft(Z[c], **KW)[1][:n] for c in range(2)], 1)
def percussive(x, beta=2.0, lo=150.):
    """Cuts only strongly tonal cells above lo Hz; noise-like hats pass (P~H gives gain .8). Kick body untouched."""
    Z = S(x); A = np.abs(Z); G = np.ones_like(A)
    for c in range(2):
        H = median_filter(A[c], size=(1, 17)); P = median_filter(A[c], size=(17, 1))
        G[c] = P ** 2 / (P ** 2 + (H / beta) ** 2 + 1e-20)
    G[:, fr < lo] = 1
    return iS(G * Z, len(x))
def consensus(a, b, mix):
    """Keep in each cell only what both estimates call drums; mix phase; capped at the mix."""
    Za, Zb, Zm = S(a), S(b), S(mix); g = np.minimum(np.minimum(np.abs(Za), np.abs(Zb)) / (np.abs(Zm) + 1e-12), 1)
    return iS(g * Zm, len(mix))
def hits(drums, n=200):
    m = drums.mean(1); h = int(SR * .005); e = np.sqrt(np.convolve(m ** 2, np.ones(h) / h, 'same')); d = np.diff(e, prepend=0); d[d < 0] = 0; o = []; g = int(SR * .08)
    for i in np.argsort(d)[::-1]:
        if all(abs(i - j) >= g for j in o): o.append(int(i))
        if len(o) >= n or (o and d[i] < .1 * d[o[0]]): break
    return sorted(o)
def transient(drums, anchors):
    m = drums.mean(1); h = int(SR * .001); e = np.sqrt(np.convolve(m ** 2, np.ones(h) / h, 'same')) + 1e-9; rise, jump = [], []
    for t in anchors:
        a, b = t - int(.03 * SR), t + int(.015 * SR)
        if a < 0 or b >= len(e): continue
        seg = e[a:b]; p = int(np.argmax(seg)); pk = seg[p]; pre = seg[:p + 1]; i10 = np.where(pre <= .1 * pk)[0]; i90 = np.where(pre >= .9 * pk)[0]
        if len(i10) and len(i90) and i90[0] > i10[-1]: rise.append((i90[0] - i10[-1]) / SR * 1e3)
        jump.append(20 * np.log10(pk / seg[max(0, p - int(.01 * SR))]))
    return round(float(np.median(rise)), 2), round(float(np.median(jump)), 2)
def tonal(x):
    A = np.abs(S(x)); out = 0.; tot = 0.
    for c in range(2):
        H = median_filter(A[c], size=(1, 17)); P = median_filter(A[c], size=(17, 1)); band = fr >= 150
        out += np.sum((A[c][band] ** 2)[(H[band] > 2 * P[band])]); tot += np.sum(A[c][band] ** 2)
    return round(10 * np.log10(out / (tot + 1e-20) + 1e-12), 2)
def dbr(a, b): return round(10 * np.log10(a / (b + 1e-20) + 1e-12), 2)

res = {}
for nn in ('06', '19', '22'):
    a0 = int(WIN[nn] * SR); a1 = a0 + 60 * SR; mv = {k: dec(f'{W}/mvsep/{nn}/{k}.mp3')[a0:a1] for k in ('drums', 'vocals', 'bass', 'guitar', 'piano', 'other')}
    mix = sf.read(f'{L}/w{nn}.wav', dtype='float64', always_2d=True)[0]; n = len(mix)
    V, D = mv['vocals'], mv['drums']; Mel = mix - V - D; Vz, Dz, Mz = (np.abs(S(x)) ** 2 for x in (V, D, Mel))
    tot = Vz + Dz + Mz + 1e-20; Mv, Mm = Vz / tot, Mz / tot
    words = json.load(open(f'{W}/tracks/{nn}/asr_mvsep.json', encoding='utf8'))['words']
    T = (np.arange(Vz.shape[-1]) * HOP) / SR + WIN[nn]; sung = np.zeros_like(T, bool)
    for w in words: sung |= (T >= w['start'] - .1) & (T <= w['end'] + .1)
    ts = sorted((w['start'], w['end']) for w in words); uns = np.zeros_like(T, bool); p = 0.
    for s, e in ts + [(1e9, 0)]:
        if s - p >= 2.0: uns |= (T >= p + .5) & (T <= s - .5)
        p = max(p, e)
    heads = {k: rd(f'{L}/build/a53_{nn}', k) for k in P9}; vocal = heads['vocal']
    msub, kept = greedy_residual(mix, heads); bsr = rd(f'{L}/build/bsr4_{nn}', 'drums')[:n]; sc = rd(f'{L}/build/scnet_{nn}', 'drums')[:n]
    anchors = hits(D)
    cand = {'ref_mvsep': (D, V), 'sub': (msub, vocal), 'bsr4': (bsr, vocal), 'scnet_uncleared': (sc, vocal), 'avg_sub_bsr4': ((msub + bsr) / 2, vocal),
            'cons_sub_bsr4': (consensus(msub, bsr, mix), vocal), 'sub_perc': (percussive(msub), vocal), 'avg_perc': (percussive((msub + bsr) / 2), vocal), 'cons_perc': (percussive(consensus(msub, bsr, mix)), vocal)}
    res[nn] = {'sung_s': round(float(sung.mean() * 60), 1), 'unsung_s': round(float(uns.mean() * 60), 1), 'kept': kept}
    for name, (d, v) in cand.items():
        m = mix - d - v; Xd, Xm = np.abs(S(d)) ** 2, np.abs(S(m)) ** 2; r = {}
        for lab, sel in (('sung', sung), ('unsung', uns)):
            if sel.any():
                r[f'voc_in_D_{lab}'] = dbr((Mv * Xd)[..., sel].sum(), Xd[..., sel].sum()); r[f'voc_in_M_{lab}'] = dbr((Mv * Xm)[..., sel].sum(), Xm[..., sel].sum())
                r[f'mel_in_D_{lab}'] = dbr((Mm * Xd)[..., sel].sum(), Xd[..., sel].sum())
        r['tonal_D'] = tonal(d); r['rise_ms'], r['jump_db'] = transient(d, anchors)
        r['sdr_D'] = si_sdr(d, D); r['sdr_V'] = si_sdr(v, V); r['sdr_M'] = si_sdr(m, Mel); r['sum_err_db'] = dbr(np.sum((d + v + m - mix) ** 2), np.sum(mix ** 2))
        r['D_rel_ref_db'] = dbr(np.sum(d ** 2), np.sum(D ** 2))
        res[nn][name] = r; print(nn, name, r, flush=True)
    # stem-level lag against MVSEP (the sum check is trivially 0 now)
    from scipy.signal import correlate
    def lag(a, b, mx=2000):
        c = correlate(a[10 * SR:40 * SR].mean(1), b[10 * SR:40 * SR].mean(1), mode='same', method='fft'); mid = len(c) // 2; return int(np.argmax(c[mid - mx:mid + mx + 1])) - mx
    res[nn]['lag'] = dict(drums=lag(msub, D), vocal=lag(vocal, V)); print(nn, 'lag', res[nn]['lag'])
json.dump(res, open(f'{L}/build/clean3.json', 'w'), indent=1)
