"""Drums-by-subtraction experiments on the all-heads Mega53 dumps. No model run; numpy/scipy only.
usage: -I drumlab.py NN   Prints head energies and SI-SDR of drum variants against MVSEP drums (a reference, not truth)."""
import json, os, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import stft, istft
DJ = os.environ['DJ'].replace('/c/', 'C:/'); W = DJ + '/work'; L = DJ + '/stemlab/out'; SR = 44100
WIN = {'06': 170., '19': 175., '22': 190.}
DRUMS = {'drums', 'kick', 'snare', 'toms', 'hh', 'percussion', 'tambourine', 'congas', 'triangle', 'timpani', 'wind-chimes'}
CHILD = {'lead-vocal', 'back-vocal', 'electric-guitar', 'acoustic-guitar', 'trumpet', 'trombone', 'tuba', 'french-horn', 'violin', 'viola', 'cello', 'double-bass',
         'flute', 'clarinet', 'oboe', 'bassoon', 'saxophone', 'digital-piano', 'bowed_strings'}
def dec(p):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(b, '<f4').reshape(-1, 2).astype(np.float64)
def si_sdr(e, r):
    e, r = e.ravel(), r.ravel(); a = np.dot(e, r) / (np.dot(r, r) + 1e-20); t = a * r; d = e - t
    return round(float(10 * np.log10(np.dot(t, t) / (np.dot(d, d) + 1e-20) + 1e-20)), 2)
def rd(d, k): return sf.read(f'{d}/{k}.wav', dtype='float64', always_2d=True)[0]
def wiener(mix, target, rest, nfft=2048, hop=512, p=2.0, floor=0.0):
    """Soft mask |T|^p/(|T|^p+|R|^p) from the estimates, applied to the mix. Sums to the mix with its complement."""
    out = np.zeros_like(mix)
    for c in range(2):
        _, _, M = stft(mix[:, c], nperseg=nfft, noverlap=nfft - hop); _, _, T = stft(target[:, c], nperseg=nfft, noverlap=nfft - hop); _, _, R = stft(rest[:, c], nperseg=nfft, noverlap=nfft - hop)
        A = np.abs(T) ** p; B = np.abs(R) ** p
        G = np.maximum(A / (A + B + 1e-20), floor)
        out[:, c] = istft(G * M, nperseg=nfft, noverlap=nfft - hop)[1][:len(mix)]
    return out

if __name__ == '__main__':
    nn = sys.argv[1]; d = f'{L}/build/a53_{nn}'; a0 = int(WIN[nn] * SR); a1 = a0 + 60 * SR
    mix = sf.read(f'{L}/w{nn}.wav', dtype='float64', always_2d=True)[0]
    mv = {k: dec(f'{W}/mvsep/{nn}/{k}.mp3')[a0:a1] for k in ('drums', 'vocals', 'bass', 'guitar', 'piano', 'other')}
    heads = {f[:-4]: rd(d, f[:-4]) for f in os.listdir(d) if f.endswith('.wav')}
    db = lambda x: round(float(10 * np.log10(np.mean(x ** 2) + 1e-20)), 1)
    print('mix', db(mix), 'identity vs earlier run, vocal SI-SDR', si_sdr(heads['vocal'], rd(f'{L}/mega_{nn}', 'vocals')))
    print('heads by level:', sorted(((db(v), k) for k, v in heads.items()), reverse=True)[:30])
    print('mvsep levels:', {k: db(v) for k, v in mv.items()})
    D = mv['drums']; res = {}
    res['drums_head'] = heads['drums']
    kit = sum(heads[k] for k in ('kick', 'snare', 'toms', 'hh', 'percussion', 'tambourine', 'congas')); res['kit_sum'] = kit
    s1 = mix - heads['vocal'] - heads['bass'] - heads['guitar'] - heads['piano']; res['sub_vbgp'] = s1
    nond = [k for k in heads if k not in DRUMS and k not in CHILD]
    print('non-drum set', nond)
    # greedy: add each non-drum head in level order only while it lowers the residual energy (overlapping heads over-subtract)
    r = mix.copy(); used = []
    for lv, k in sorted(((db(heads[k]), k) for k in nond), reverse=True):
        t = r - heads[k]
        if np.mean(t ** 2) < np.mean(r ** 2): r = t; used.append(k)
    print('greedy kept', used); res['sub_greedy'] = r
    rest = sum(heads[k] for k in used)
    res['sub_all_parents'] = mix - sum(heads[k] for k in nond)
    for name, target, nonT in (('w_sub_greedy', r, rest), ('w_head_vs_rest', heads['drums'], rest), ('w_kit_vs_rest', kit, rest), ('w_sub_vbgp', s1, heads['vocal'] + heads['bass'] + heads['guitar'] + heads['piano'])):
        for p in (1.0, 2.0):
            res[f'{name}_p{p:.0f}'] = wiener(mix, target, nonT, p=p)
    print(json.dumps({k: si_sdr(v, D) for k, v in res.items()}, indent=0))
    # how much of MVSEP's guitar+piano+other the rest set explains (other3 metric)
    mv3 = mv['guitar'] + mv['piano'] + mv['other']
    print('other3 candidates', {'mega_gp': si_sdr(heads['guitar'] + heads['piano'], mv3), 'rest_minus_vb': si_sdr(rest - heads['vocal'] - heads['bass'], mv3), 'mix-v-b-Dgreedy': si_sdr(mix - heads['vocal'] - heads['bass'] - r, mv3), 'mix-v-b-head': si_sdr(mix - heads['vocal'] - heads['bass'] - heads['drums'], mv3)})
    print('vocals vs mvsep', si_sdr(heads['vocal'], mv['vocals']), 'bass', si_sdr(heads['bass'], mv['bass']))
