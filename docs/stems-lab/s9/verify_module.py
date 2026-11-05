"""Real weights through stems_local.separate on 30 s of a tuning song; compared with the lab's cached runs."""
import json, os, time
import numpy as np, soundfile as sf
from djai.lean import stems_local as L
from djai.lean.ears.stemcheck import lag_of
S9 = os.environ['DJ'].replace('/c/', 'C:/') + '/stemlab/s9'; O = S9 + '/../out'
x = sf.read(f'{O}/w19.wav', dtype='float32', always_2d=True)[0][:30 * 44100]; os.makedirs(f'{S9}/vm', exist_ok=True); sf.write(f'{S9}/vm/mix.wav', x, 44100, subtype='FLOAT')
t = time.time(); r = L.separate(f'{S9}/vm/mix.wav', f'{S9}/vm/out', {'weights_dir': f'{S9}/wdir', 'threads': 7}, log=print)
d, v, m, b = (sf.read(str(r[k]), dtype='float32', always_2d=True)[0] for k in ('drums', 'vocals', 'melody', 'bass'))
print('wall', round(time.time() - t), 's for', r['seconds'], 's; max sum error', float(np.abs(d + v + m - x).max()), 'lags', [lag_of(x.mean(1), y.mean(1), 44100)[0] for y in (d, v, m, b)])
def sdr(e, c): return round(float(10 * np.log10(np.sum(c ** 2) / np.sum((e - c) ** 2))), 1)
n = 20 * 44100
bd = sf.read(f'{O}/build/bsr4_19/drums.wav', dtype='float32', always_2d=True)[0][5 * 44100:n]; mb = sf.read(f'{O}/build/a53_19/bass.wav', dtype='float32', always_2d=True)[0][5 * 44100:n]
print('agreement with the lab run (dB): drums', sdr(d[5 * 44100:n], bd), 'bass', sdr(b[5 * 44100:n], mb))
