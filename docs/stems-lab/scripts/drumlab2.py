"""NNLS head weighting vs greedy subtraction, self-supervised (MVSEP only used to score).
usage: -I drumlab2.py NN"""
import json, os, sys
import numpy as np, soundfile as sf
from scipy.optimize import nnls
from scipy.signal import stft, istft
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import dec, si_sdr, rd, wiener, DRUMS, W, L, SR, WIN, CHILD

def fit(y, H):
    """min ||y - H w||, w>=0, via the Gram matrix (float64, fits in RAM for 60 s)."""
    A = H.reshape(-1, H.shape[-1]); G = A.T @ A; c = A.T @ y.ravel()
    R = np.linalg.cholesky(G + 1e-9 * np.trace(G) / len(G) * np.eye(len(G))).T
    return nnls(R, np.linalg.solve(R.T, c), maxiter=2000)[0]

nn = sys.argv[1]; d = f'{L}/build/a53_{nn}'; a0 = int(WIN[nn] * SR); a1 = a0 + 60 * SR
mix = sf.read(f'{L}/w{nn}.wav', dtype='float64', always_2d=True)[0]
mv = {k: dec(f'{W}/mvsep/{nn}/{k}.mp3')[a0:a1] for k in ('drums', 'vocals', 'bass', 'guitar', 'piano', 'other')}
names = sorted(f[:-4] for f in os.listdir(d) if f.endswith('.wav')); heads = {k: rd(d, k) for k in names}
D = mv['drums']; res = {}; lev = {k: 10 * np.log10(np.mean(v ** 2) + 1e-20) for k, v in heads.items()}
# A: regress the mix on non-drum heads only (children too; NNLS handles overlap)
nd = [k for k in names if k not in DRUMS]
wA = fit(mix, np.stack([heads[k] for k in nd], -1)); restA = sum(w * heads[k] for w, k in zip(wA, nd))
print('A weights', sorted(((round(float(w), 2), k) for w, k in zip(wA, nd) if w > .02), reverse=True))
res['A_mix-nnls_nondrum'] = mix - restA
# B: regress on all heads; drums = weighted drum heads + unexplained residual
wB = fit(mix, np.stack([heads[k] for k in names], -1))
print('B weights', sorted(((round(float(w), 2), k) for w, k in zip(wB, names) if w > .02), reverse=True))
dB = sum(w * heads[k] for w, k in zip(wB, names) if k in DRUMS); restB = sum(w * heads[k] for w, k in zip(wB, names) if k not in DRUMS)
res['B_drumheads_only'] = dB; res['B_mix-nondrum'] = mix - restB
# C: only low-count heads, the shippable subset (parents, no children, no drums)
pa = [k for k in nd if k not in CHILD]
wC = fit(mix, np.stack([heads[k] for k in pa], -1)); restC = sum(w * heads[k] for w, k in zip(wC, pa)); res['C_mix-nnls_parents'] = mix - restC
print('C weights', sorted(((round(float(w), 2), k) for w, k in zip(wC, pa) if w > .02), reverse=True))
# Wiener refinement of the best-structured estimates
for name, t, r in (('wA', mix - restA, restA), ('wB', mix - restB, restB), ('wBd', dB, restB)):
    for p in (1.0, 2.0): res[f'{name}_p{p:.0f}'] = wiener(mix, t, r, p=p)
print(json.dumps({k: si_sdr(v, D) for k, v in res.items()}))
mv3 = mv['guitar'] + mv['piano'] + mv['other']
print('other3', {'A': si_sdr(restA - wA[nd.index('vocal')] * heads['vocal'] - wA[nd.index('bass')] * heads['bass'], mv3)})
