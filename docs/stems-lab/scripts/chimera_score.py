"""Score drum/vocal/melody variants on the known-drums mixes. usage: -I chimera_score.py  (writes out/build/chimera.json)
Leak = estimate - truth, located by which known source dominates each STFT cell, re the true drums' energy. Gap floor = estimate level where the true kit is silent (< -60 dB re its peak)."""
import json, os, sys
import numpy as np, soundfile as sf
from scipy.ndimage import median_filter
from scipy.signal import stft, istft
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import si_sdr, rd, L, SR
from assemble import greedy_residual
NF, HOP = 2048, 512; KW = dict(nperseg=NF, noverlap=NF - HOP); fr = np.fft.rfftfreq(NF, 1 / SR); B = L + '/build'
P9 = 'vocal bass guitar piano keys synth strings accordion organ'.split()
def S(x): return np.stack([stft(x[:, c], **KW)[2] for c in range(2)])
def iS(Z, n): return np.stack([istft(Z[c], **KW)[1][:n] for c in range(2)], 1)
def percussive(x, beta=2.0, lo=150.):
    Z = S(x); A = np.abs(Z); G = np.ones_like(A)
    for c in range(2):
        H = median_filter(A[c], size=(1, 17)); P = median_filter(A[c], size=(17, 1)); G[c] = P ** 2 / (P ** 2 + (H / beta) ** 2 + 1e-20)
    G[:, fr < lo] = 1
    return iS(G * Z, len(x))
def db(a, b): return round(float(10 * np.log10(a / (b + 1e-20) + 1e-12)), 1)
res = {}
for nn in sys.argv[1:] or ('06', '19', '22'):
    d = f'{B}/ch_{nn}'; mix, D, V, Mel = (rd(d, k) for k in ('mix', 'drums', 'vocals', 'melody')); n = len(mix)
    h = {k: rd(f'{B}/chm_{nn}', k)[:n] for k in P9}; bsr = rd(f'{B}/chb_{nn}', 'drums')[:n]; bv = rd(f'{B}/chb_{nn}', 'vocals')[:n]
    msub, kept = greedy_residual(mix, h)
    Zd, Zv, Zm = (np.abs(S(x)) ** 2 for x in (D, V, Mel)); tot = Zd + Zv + Zm + 1e-20; Mv, Mm = Zv / tot, Zm / tot
    env = np.sqrt(np.convolve(D.mean(1) ** 2, np.ones(441) / 441, 'same')); gap = env < 1e-3 * env.max()
    # keep only gap samples at least 20 ms from a hit
    gap = np.convolve(~gap, np.ones(1764), 'same') == 0
    sec = SR; vs = np.array([np.mean(V[i:i + sec] ** 2) for i in range(0, n - sec + 1, sec)]); sung_sec = vs > 1e-4 * np.mean(mix ** 2) * 10
    frame_t = np.arange(Zv.shape[-1]) * HOP / SR; idx = np.minimum((frame_t).astype(int), len(sung_sec) - 1); sung = sung_sec[idx]
    cand = {'mega_drums_sub': msub, 'bsr4_drums': bsr, 'avg_sub_bsr4': (msub + bsr) / 2, 'sub_perc': percussive(msub), 'avg_perc': percussive((msub + bsr) / 2)}
    res[nn] = {'kept': kept, 'sung_s': int(sung_sec.sum()), 'unsung_s': int((~sung_sec).sum()), 'gap_share': round(float(gap.mean()), 3)}
    v = h['vocal']
    for name, e in cand.items():
        m = mix - e - v; Ze = np.abs(S(e - D)) ** 2; E = Zd.sum(); r = {}
        for lab, sel in (('sung', sung), ('unsung', ~sung)):
            if sel.any():
                Es = Zd[..., sel].sum()
                r[f'voc_leak_{lab}'] = db((Mv * Ze)[..., sel].sum(), Es); r[f'mel_leak_{lab}'] = db((Mm * Ze)[..., sel].sum(), Es)
        r['gap_floor_re_drums'] = db(np.mean(e[gap] ** 2), np.mean(D ** 2)); r['truth_gap'] = db(np.mean(D[gap] ** 2), np.mean(D ** 2))
        Zmel = np.abs(S(m - Mel)) ** 2
        r['voc_in_mel'] = db((Mv * Zmel).sum(), np.sum(Zm)); r['drum_in_mel'] = db(((Zd / tot) * Zmel).sum(), np.sum(Zm)); r['sdr_D'] = si_sdr(e, D); r['sdr_V'] = si_sdr(v, V); r['sdr_M'] = si_sdr(m, Mel)
        r['sum_err'] = db(np.sum((e + v + m - mix) ** 2), np.sum(mix ** 2))
        res[nn][name] = r; print(nn, name, json.dumps(r), flush=True)
    res[nn]['bsr4_vocal_sdr'] = si_sdr(bv, V)
json.dump(res, open(f'{B}/chimera.json', 'w'), indent=1); print({k: {a: b for a, b in v.items() if a in ('kept', 'sung_s', 'unsung_s', 'gap_share', 'bsr4_vocal_sdr')} for k, v in res.items()})
