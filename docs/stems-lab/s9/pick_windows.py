"""Choose the final-evaluation 60 s window per song from the mix and word timings only, before any separation is looked at.
Rule: most seconds covered by sung words, among windows whose mean level is within 3 dB of the song's loudest window. Writes final/windows.json and final/wNN.wav."""
import json, os, subprocess
import numpy as np, soundfile as sf
DJ = os.environ['DJ'].replace('/c/', 'C:/'); W = DJ + '/work'; F = DJ + '/stemlab/s9/final'; SR = 44100
PICKS = {'26': 'rock/metal', '28': 'reggaeton/Latin', '14': 'hip-hop/rap', '18': 'R&B/soul', '07': 'Arabic/Middle Eastern', '30': 'dance/EDM', '05': 'pop ballad', '25': 'funk/pop/world'}
os.makedirs(F, exist_ok=True); out = {}
for nn, genre in PICKS.items():
    x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{W}/inputs/{nn}.mp3', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout, '<f4').reshape(-1, 2)
    asr = f'{W}/tracks/{nn}/asr_mvsep.json'
    if not os.path.exists(asr): asr = f'{W}/tracks/{nn}/asr.json'
    d = json.load(open(asr, encoding='utf8')); ws = d['words'] if isinstance(d, dict) else d
    secs = len(x) // SR; p = np.array([np.mean(x[i * SR:(i + 1) * SR] ** 2) for i in range(secs)])
    sung = np.zeros(secs)
    for w in ws:
        sung[max(int(w['start']), 0):min(int(np.ceil(w['end'])), secs)] = 1
    st = np.arange(0, secs - 60, 5); lvl = np.array([10 * np.log10(p[s:s + 60].mean() + 1e-12) for s in st]); cover = np.array([sung[s:s + 60].sum() for s in st])
    ok = lvl >= lvl.max() - 3.0; s = int(st[ok][np.argmax(cover[ok])])
    sf.write(f'{F}/w{nn}.wav', x[s * SR:(s + 60) * SR], SR, subtype='FLOAT')
    out[nn] = dict(genre=genre, start=s, sung_s=int(sung[s:s + 60].sum()), level_db=round(float(10 * np.log10(p[s:s + 60].mean() + 1e-12)), 1), level_max_db=round(float(lvl.max()), 1), asr=asr, words=len(ws), title=None, dur=secs)
    print(nn, out[nn], flush=True)
json.dump(out, open(f'{F}/windows.json', 'w'), indent=1)
