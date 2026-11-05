"""Which head subset and threshold keeps the subtraction stable? Uses the stored dumps; MVSEP only scores. usage: -I greedy_sets.py"""
import os, sys, numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import dec, si_sdr, rd, W, L, SR, WIN
db = lambda x: 10 * np.log10(np.mean(x ** 2) + 1e-20)
SETS = {'p23': 'accordion banjo bass bells brass dobro glockenspiel guitar harmonica harp harpsichord keys mandolin marimba organ piano sitar strings synth ukulele vocal wind woodwind',
        'p12': 'vocal bass guitar piano keys synth strings accordion organ brass wind woodwind',
        'p9': 'vocal bass guitar piano keys synth strings accordion organ',
        'p7': 'vocal bass guitar piano keys synth strings',
        'p5': 'vocal bass guitar piano keys', 'p4': 'vocal bass guitar piano'}
print('min_gain_db', 'set', '06 19 22')
for mg in (0.0, 0.01, 0.05, 0.2):
    for name, ks in SETS.items():
        out = []
        for nn in ('06', '19', '22'):
            a0 = int(WIN[nn] * SR); D = dec(f'{W}/mvsep/{nn}/drums.mp3')[a0:a0 + 60 * SR]
            mix = sf.read(f'{L}/w{nn}.wav', dtype='float64', always_2d=True)[0]; heads = {k: rd(f'{L}/build/a53_{nn}', k) for k in ks.split()}
            r = mix.copy(); used = []
            for lv, k in sorted(((db(heads[k]), k) for k in heads), reverse=True):
                t = r - heads[k]
                if db(r) - db(t) > mg: r = t; used.append(k)
            out.append(si_sdr(r, D))
        print(mg, name, out, 'mean', round(sum(out) / 3, 2), used)
