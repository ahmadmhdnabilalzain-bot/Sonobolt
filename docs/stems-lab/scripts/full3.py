"""Full song: separator outputs -> the mvsep-import layout (6 MP3s, melody = bass + other, guitar/piano silent) + 3-stem WAVs for the judge.
usage: -I full3.py NN VARIANT   VARIANT = bsr4 (drums head of BS-Roformer 4-stem) | sub (Mega53 subtraction). Vocals and bass always Mega53."""
import os, subprocess, sys
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drumlab import rd, L, SR
from assemble import greedy_residual
nn, var = sys.argv[1:3]; B = L + '/build'; P9 = 'vocal bass guitar piano keys synth strings accordion organ'.split()
mix = sf.read(f'{B}/full_{nn}.wav', dtype='float64', always_2d=True)[0]; n = len(mix)
h = {k: rd(f'{B}/fullm_{nn}', k)[:n] for k in P9}
d = rd(f'{B}/fullb_{nn}', 'drums')[:n] if var == 'bsr4' else greedy_residual(mix, h)[0]
if var == 'sub': print('kept', greedy_residual(mix, h)[1])
v, b = h['vocal'], h['bass']; mel = mix - d - v; other = mel - b
o = f'{B}/tri_full/{var}_{nn}'; os.makedirs(o, exist_ok=True)
for k, x in (('drums', d), ('vocals', v), ('melody', mel), ('bass', b)): sf.write(f'{o}/{k}.wav', x, SR, subtype='FLOAT')
m = f'{B}/mv_{var}/{nn}'; os.makedirs(m, exist_ok=True)
for k, x in (('drums', d), ('vocals', v), ('bass', b), ('other', other), ('guitar', np.zeros_like(v)), ('piano', np.zeros_like(v))):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'libmp3lame', '-b:a', '320k', f'{m}/{k}.mp3'], stdin=subprocess.PIPE)
    p.communicate(x.astype('<f4').tobytes()); assert p.returncode == 0
print('sum err db', round(float(10 * np.log10(np.mean((d + v + b + other - mix) ** 2) / np.mean(mix ** 2) + 1e-30)), 1), 'peak', {k: round(float(np.abs(x).max()), 2) for k, x in (('drums', d), ('vocals', v), ('bass', b), ('other', other))})
