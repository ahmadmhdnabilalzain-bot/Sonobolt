"""Blends: which stem estimates, weighted how, on the 3 windows. Greedy Mega53 subtraction rebuilt here. usage: -I blend.py"""
import os, sys, json, itertools
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import dec, si_sdr, rd, DRUMS, CHILD, W, L, SR, WIN
db = lambda x: 10 * np.log10(np.mean(x ** 2) + 1e-20)
tab = {}
for nn in ('06', '19', '22'):
    a0 = int(WIN[nn] * SR); a1 = a0 + 60 * SR
    mv = {k: dec(f'{W}/mvsep/{nn}/{k}.mp3')[a0:a1] for k in ('drums', 'vocals', 'bass', 'guitar', 'piano', 'other')}
    mix = sf.read(f'{L}/w{nn}.wav', dtype='float64', always_2d=True)[0]
    d = f'{L}/build/a53_{nn}'; heads = {f[:-4]: rd(d, f[:-4]) for f in os.listdir(d) if f.endswith('.wav')}
    nond = [k for k in heads if k not in DRUMS and k not in CHILD]
    r = mix.copy(); used = []
    for lv, k in sorted(((db(heads[k]), k) for k in nond), reverse=True):
        t = r - heads[k]
        if np.mean(t ** 2) < np.mean(r ** 2): r = t; used.append(k)
    print(nn, 'kept', used)
    s = {x: rd(f'{L}/build/{x}_{nn}', 'drums')[:60 * SR] for x in ('bsr4', 'scnet', 'spl')}; s['msub'] = r; s['mhead'] = heads['drums']; s['mkit'] = sum(heads[k] for k in ('kick', 'snare', 'toms', 'hh', 'percussion', 'tambourine', 'congas'))
    for n_ in (1, 2, 3, 4):
        for c in itertools.combinations(('msub', 'scnet', 'bsr4', 'spl', 'mkit'), n_):
            tab.setdefault('+'.join(c), {})[nn] = si_sdr(sum(s[k] for k in c) / n_, mv['drums'])
    # same for vocals and bass, Mega vs SCNet vs BSR4 vs Spleeter
    for stem, hk in (('vocals', 'vocal'), ('bass', 'bass')):
        z = {x: rd(f'{L}/build/{x}_{nn}', stem)[:60 * SR] for x in ('bsr4', 'scnet', 'spl')}; z['mega'] = heads[hk]
        for n_ in (1, 2, 3):
            for c in itertools.combinations(('mega', 'scnet', 'bsr4', 'spl'), n_):
                tab.setdefault(stem + ':' + '+'.join(c), {})[nn] = si_sdr(sum(z[k] for k in c) / n_, mv[stem])
for k, v in sorted(tab.items(), key=lambda kv: (kv[0].split(':')[0] if ':' in kv[0] else 'drums', -min(kv[1].values()))):
    print(f'{k:32s}', v, 'min', min(v.values()), 'mean', round(sum(v.values()) / 3, 2))
