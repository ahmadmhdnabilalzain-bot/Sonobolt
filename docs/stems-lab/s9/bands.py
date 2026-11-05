"""Where the leak reads come from, per band, weak genres vs a strong one."""
import json, os
import numpy as np, soundfile as sf
from djai.lean.ears import stemcheck as C
from djai.lean.ears.common import resample, to_mono, SR
F = os.environ['DJ'].replace('/c/', 'C:/') + '/stemlab/s9/final'
win = json.load(open(F + '/windows.json'))
edges = np.unique(np.round(np.geomspace(60, 8000, 10) * C.N_FFT / SR).astype(int))
hz = [round(e * SR / C.N_FFT) for e in edges]
print('bands Hz', hz)
def per_band(A, B):
    PA, PB = np.abs(A) ** 2, np.abs(B) ** 2; sel = (PB > PA) & (PB > np.percentile(PB, 99.9) * 1e-5)
    blocks = np.arange(0, A.shape[1], 430); c = A * np.conj(B) * sel; pb = PB * sel; out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        cb = np.add.reduceat(c[lo:hi].sum(0), blocks); pp = np.add.reduceat(pb[lo:hi].sum(0), blocks)
        out.append(float((np.maximum(cb.real, 0) ** 2 / (pp + 1e-20)).sum()))
    return np.round(10 * np.log10(np.maximum(out, 1e-30) / PA.sum()), 0).astype(int).tolist()
for nn in ('07', '30', '26', '25', '18'):
    d, v, m = (C._tf(resample(to_mono(sf.read(f'{F}/stems_{nn}/{k}.wav', dtype='float32', always_2d=True)[0]), 44100, SR)) for k in ('drums', 'vocals', 'melody'))
    print(nn, win[nn]['genre'], 'm>d', per_band(d, m), 'v>d', per_band(d, v), 'v>m', per_band(m, v), 'm>v', per_band(v, m), 'share of drums power by band', np.round(10 * np.log10([(np.abs(d[lo:hi]) ** 2).sum() / (np.abs(d) ** 2).sum() for lo, hi in zip(edges[:-1], edges[1:])]), 0).astype(int).tolist(), flush=True)
