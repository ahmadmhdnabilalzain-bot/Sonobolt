"""Write 3-stem variants for the real-song windows, run the stemcheck judge on each, add bsr4_perc on known-drums mixes.
usage: -I tri_judge.py   Needs PYTHONPATH with the stemcheck worktree's src. Judge output goes to out/build/tri/<variant>_<nn>/judge.json"""
import json, os, subprocess, sys
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import dec, si_sdr, rd, W, L, SR, WIN
from assemble import greedy_residual
from scipy.ndimage import median_filter
from scipy.signal import stft, istft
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
# known-drums
for nn in ('06', '19', '22'):
    d = f'{B}/ch_{nn}'; D = rd(d, 'drums'); n = len(D); bsr = rd(f'{B}/chb_{nn}', 'drums')[:n]; e = percussive(bsr)
    env = np.sqrt(np.convolve(D.mean(1) ** 2, np.ones(441) / 441, 'same')); gap = np.convolve(~(env < 1e-3 * env.max()), np.ones(1764), 'same') == 0
    print('known', nn, 'bsr4 sdr', si_sdr(bsr, D), 'gap', db(np.mean(bsr[gap] ** 2), np.mean(D ** 2)), '| bsr4_perc sdr', si_sdr(e, D), 'gap', db(np.mean(e[gap] ** 2), np.mean(D ** 2)), flush=True)
# real windows through the judge
sumr = {}
for nn in ('06', '19', '22'):
    a0 = int(WIN[nn] * SR); a1 = a0 + 60 * SR; mix = sf.read(f'{L}/w{nn}.wav', dtype='float64', always_2d=True)[0]; n = len(mix)
    h = {k: rd(f'{B}/a53_{nn}', k) for k in P9}; msub = greedy_residual(mix, h)[0]; bsr = rd(f'{B}/bsr4_{nn}', 'drums')[:n]; v = h['vocal']
    Dm, Vm = dec(f'{W}/mvsep/{nn}/drums.mp3')[a0:a1], dec(f'{W}/mvsep/{nn}/vocals.mp3')[a0:a1]
    cand = {'mvsep_ref': (Dm, Vm), 'mega_sub': (msub, v), 'bsr4': (bsr, v), 'bsr4_perc': (percussive(bsr), v), 'avg': ((msub + bsr) / 2, v), 'avg_perc': (percussive((msub + bsr) / 2), v)}
    for name, (dr, vo) in cand.items():
        o = f'{B}/tri/{name}_{nn}'; os.makedirs(o, exist_ok=True); me = mix - dr - vo
        for k, x in (('drums', dr), ('vocals', vo), ('melody', me)): sf.write(f'{o}/{k}.wav', x, SR, subtype='FLOAT')
        r = subprocess.run([sys.executable, '-m', 'djai.lean.ears.stemcheck', f'{L}/w{nn}.wav', f'{o}/drums.wav', f'{o}/vocals.wav', f'{o}/melody.wav', '--asr', f'{W}/tracks/{nn}/asr_mvsep.json', '--asr-offset', str(WIN[nn]), '--json', f'{o}/judge.json'], capture_output=True, text=True)
        if r.returncode not in (0, 1): print(nn, name, 'JUDGE FAILED', r.returncode, r.stderr[-400:], flush=True); continue
        j = json.load(open(f'{o}/judge.json')); sumr[f'{name}_{nn}'] = j
        print(nn, name, j.get('verdict'), j.get('score'), [(f.get('code'), round(f.get('severity', 0), 2)) for f in j.get('findings', [])][:8], flush=True)
json.dump({k: {a: v.get(a) for a in ('verdict', 'score', 'numbers')} for k, v in sumr.items()}, open(f'{B}/tri/judge_summary.json', 'w'), indent=1, default=str)
