"""Quick per-stem SI-SDR of 4-stem candidate dirs against MVSEP windows. usage: -I score.py name=dirpat(with {n}) ..."""
import os, sys, json
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import dec, si_sdr, W, L, SR, WIN
for nn in ('06', '19', '22'):
    a0 = int(WIN[nn] * SR); a1 = a0 + 60 * SR
    mv = {k: dec(f'{W}/mvsep/{nn}/{k}.mp3')[a0:a1] for k in ('drums', 'vocals', 'bass', 'guitar', 'piano', 'other')}
    mv['other3'] = mv['guitar'] + mv['piano'] + mv['other']
    for arg in sys.argv[1:]:
        name, pat = arg.split('='); d = pat.format(n=nn); r = {}
        for k, ref in (('vocals', 'vocals'), ('drums', 'drums'), ('bass', 'bass'), ('other', 'other3')):
            r[k] = si_sdr(sf.read(f'{d}/{k}.wav', dtype='float64', always_2d=True)[0][:60 * SR], mv[ref])
        t = json.load(open(f'{d}/timing.json')) if os.path.exists(f'{d}/timing.json') else {}
        print(nn, name, r, 'wall/min', round(t.get('wall_s_per_audio_min', 0)), 'peakGB', round(t.get('peak_ws_gb', 0), 2))
