"""No-training baselines written here from the papers (HPSS: FitzGerald 2010; REPET-SIM: Rafii & Pardo 2012), no third-party weights or code beyond numpy/scipy.
Drums: percussive part of a median-filter split. Vocals: centre of the harmonic part minus a similarity-repeated backing (REPET-SIM idea).
Writes drums/vocals, then the same judge and known-stem scoring. usage: notrain.py [--items 30,26,25] [--bench 0,1]"""
import json, os, sys, time, warnings
DJ = 'C:/Users/Opera/Projects/DJAI-lean'; sys.path.insert(0, DJ + '/stemsl/src')
import numpy as np, soundfile as sf
from scipy.ndimage import median_filter
from scipy.signal import stft, istft
warnings.filterwarnings('ignore')
from djai.lean.ears import stemcheck as C
SR, NF, HOP = 44100, 4096, 1024
def S(x): return np.stack([stft(x[:, c], nperseg=NF, noverlap=NF - HOP, boundary='zeros')[2] for c in range(2)])
def iS(Z, n):
    y = np.stack([istft(Z[c], nperseg=NF, noverlap=NF - HOP, boundary=True)[1] for c in range(2)], 1)
    return np.pad(y, ((0, max(0, n - len(y))), (0, 0)))[:n].astype(np.float32)
def split(X):
    n = len(X); Z = S(X); A = np.sqrt((np.abs(Z) ** 2).sum(0))
    H = median_filter(A, size=(1, 31), mode='nearest'); P = median_filter(A, size=(31, 1), mode='nearest')
    mp = P ** 2 / (H ** 2 + P ** 2 + 1e-20)
    d = iS(mp[None] * Z, n)
    Zh = (1 - mp)[None] * Z; B = np.abs(Zh).mean(0)                     # REPET-SIM: each frame's backing = median of its most similar frames
    Bn = B / (np.linalg.norm(B, axis=0, keepdims=True) + 1e-12); step = 8; idx = np.arange(0, B.shape[1], step)
    Rep = np.empty_like(B)
    for t in idx:
        sim = Bn[:, t] @ Bn; sim[max(0, t - 40):t + 40] = -1            # at least about 1 s away
        top = np.argsort(sim)[-40:]
        Rep[:, t:t + step] = np.minimum(np.median(B[:, top], axis=1), B[:, t])[:, None]
    mv = 1 - (Rep / (B + 1e-12)) ** 2                                   # non-repeating part of the harmonic layer
    mid = Zh.mean(0); side = (Zh[0] - Zh[1]) / 2
    centre = np.abs(mid) ** 2 / (np.abs(mid) ** 2 + np.abs(side) ** 2 + 1e-20)   # leads are usually centred
    v = iS((np.clip(mv, 0, 1) * centre)[None] * Zh, n)
    return d, v
W = json.load(open(DJ + '/stemlab/s9/final/windows.json')); out = {}
rd = lambda p: sf.read(p, dtype='float32', always_2d=True)[0]
snr = lambda e, r: round(float(10 * np.log10((r ** 2).sum() / ((e - r) ** 2).sum())), 2)
for nn in sys.argv[1].split(','):
    X = rd(f'{DJ}/stemlab/s9/final/w{nn}.wav'); t = time.time(); d, v = split(X); wall = time.time() - t; m = X - d - v
    words = C.load_words(W[nn]['asr'], W[nn]['start'], 60.); r = C.check(X, d, v, m, SR, words); nu = r['numbers']['leak']
    print(nn, W[nn]['genre'], r['score'], r['verdict'], 'nowords', C.check(X, d, v, m, SR, None)['score'], 'wall', round(wall), [(k, nu[k]['re_stem_db']) for k in nu], [f['code'] for f in r['findings']], flush=True)
    out[nn] = dict(score=r['score'], wall=wall)
for k in sys.argv[2].split(','):
    D = f'{DJ}/stemlab/s10/bench/song{k}'; X = rd(D + '/mix.wav'); d, v = split(X); m = X - d - v; T = {h: rd(f'{D}/{h}.wav') for h in ('drums', 'vocals', 'melody')}
    r = C.check(X, d, v, m, SR, C.load_words(D + '/asr.json'))
    print('bench', k, 'sD', snr(d, T['drums']), 'sV', snr(v, T['vocals']), 'sM', snr(m, T['melody']), 'mix/3', snr(X / 3, T['drums']), snr(X / 3, T['vocals']), snr(X / 3, T['melody']), 'judge', r['score'], flush=True)
