"""Known-drums test: a CC0 kit from the sound library sequenced on the song's beats + the song's MVSEP vocals + MVSEP melody = a mix whose drums are exactly known.
usage: -I chimera.py make NN; scored by chimera_score.py
Pass mark (declared before scoring, = intro.CLEAN_VOCAL_REL_DB): leak <= -30 dB re the drums. Limits: the MVSEP vocal/melody are not drum-free, so leak is slightly overstated; a dry sequenced kit is easier or harder than a produced drum bus, unknown which."""
import glob, json, os, sys
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import dec, si_sdr, rd, W, L, SR, WIN
LIB = W + '/sounds/lib'; DUR = 30; B = L + '/build'

def sample(cat, seed, fade):
    fs = sorted(glob.glob(f'{LIB}/{cat}/*.wav')); x, sr = sf.read(fs[seed % len(fs)], dtype='float64', always_2d=True); assert sr == SR
    x = x[:int(fade * SR)] * 1.0; x *= np.linspace(1, 0, len(x))[:, None] ** 2; return x / (np.max(np.abs(x)) + 1e-9)

def make(nn):
    a0 = int((WIN[nn] + 10) * SR); a1 = a0 + DUR * SR; V = dec(f'{W}/mvsep/{nn}/vocals.mp3')[a0:a1]
    D0 = dec(f'{W}/mvsep/{nn}/drums.mp3')[a0:a1]; mix0 = dec(f'{W}/inputs/{nn}.mp3')[a0:a1]; Mel = mix0 - V - D0
    beats = np.array(json.load(open(f'{W}/tracks/{nn}/beats.json'))['beats']); b = beats[(beats >= (a0 / SR)) & (beats < (a1 / SR))] - a0 / SR
    kick, snare, hat, clap = sample('kick', int(nn), .28), sample('snare', int(nn), .18), sample('hat_closed', int(nn), .07), sample('clap', int(nn), .16)
    D = np.zeros((a1 - a0, 2))
    def put(x, t, g):
        i = int(t * SR); j = min(i + len(x), len(D))
        if 0 <= i < len(D): D[i:j] += g * x[:j - i]
    for k, t in enumerate(b):
        put(kick, t, 1.); put(hat, t, .3)
        if k % 2 == 1: put(snare, t, .8); put(clap, t, .35)
        if k + 1 < len(b): put(hat, (t + b[k + 1]) / 2, .22)
    D *= np.sqrt(np.mean(D0 ** 2) / np.mean(D ** 2))  # same level as the song's own drums
    d = f'{B}/ch_{nn}'; os.makedirs(d, exist_ok=True)
    for k, x in (('mix', D + V + Mel), ('drums', D), ('vocals', V), ('melody', Mel)): sf.write(f'{d}/{k}.wav', x, SR, subtype='FLOAT')
    print(nn, 'beats', len(b), 'peak', round(float(np.abs(D + V + Mel).max()), 2))

if __name__ == '__main__':
    if sys.argv[1] == 'make': make(sys.argv[2])
