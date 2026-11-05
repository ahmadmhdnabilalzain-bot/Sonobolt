"""Direct bleed test the critic does not run: cut an 8-bar loop from each drum stem at song 19's most sung bars, then measure it.
usage: -I intro_ear.py cut | -I intro_ear.py score   Ears run separately via mega_sep.py. Ear on a known clean kit = the ear's false-positive floor."""
import json, os, sys
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import rd, L, SR
B = L + '/build'; S = L + '/../scratch/base'; I = f'{B}/ear'
if sys.argv[1] == 'cut':
    a = json.load(open(f'{S}/tracks/19/analysis.json', encoding='utf8')); bars = a['grid']['bars']; vdb = np.array(a['bars']['vocal_db']); n = min(len(vdb), len(bars) - 1)
    run = np.convolve(vdb[:n], np.ones(8), 'valid'); i = int(np.argmax(run)); t0, t1 = bars[i], bars[i + 8]; print('sung bars', i, i + 8, round(t0, 2), round(t1, 2), 'vocal_db', vdb[i:i + 8].round(1).tolist())
    a0, a1 = int(t0 * SR), int(t1 * SR); os.makedirs(I, exist_ok=True)
    for k, p in (('bsr4', f'{B}/tri_full/bsr4_19/drums.wav'), ('sub', f'{B}/tri_full/sub_19/drums.wav'), ('mvsep', f'{S}/tracks/19/stems/mvsep/drums.wav')):
        sf.write(f'{I}/{k}.wav', sf.read(p, dtype='float32', always_2d=True)[0][a0:a1], SR, subtype='FLOAT')
    k = sf.read(f'{B}/ch_19/drums.wav', dtype='float32', always_2d=True)[0][:a1 - a0]; sf.write(f'{I}/known.wav', k, SR, subtype='FLOAT')
else:
    for ear, head in (('m', 'vocal'), ('b', 'vocals')):
        for k in ('known', 'mvsep', 'bsr4', 'sub'):
            d = f'{I}/{ear}_{k}'
            if os.path.exists(f'{d}/{head}.wav'):
                x = sf.read(f'{I}/{k}.wav', dtype='float64', always_2d=True)[0]; y = rd(d, head)[:len(x)]
                r = 10 * np.log10(np.mean(y ** 2) / np.mean(x ** 2) + 1e-14); env = [10 * np.log10(np.mean(y[i:i + SR] ** 2) / np.mean(x ** 2) + 1e-14) for i in range(0, len(y) - SR, SR)]
                print('ear', head, 'on', k, 'vocal re loop dB', round(r, 1), 'worst 1 s', round(max(env), 1))
