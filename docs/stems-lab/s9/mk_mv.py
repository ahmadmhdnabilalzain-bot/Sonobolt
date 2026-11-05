"""Local stems -> the MVSEP-import layout for a test render. 19: lab full-song runs + the module's clean-up, no blend (BS-Roformer vocals were not kept for the full song). 06: stems_local output."""
import os, subprocess, sys
import numpy as np, soundfile as sf
from djai.lean import stems_local as L
DJ = os.environ['DJ'].replace('/c/', 'C:/'); B = DJ + '/stemlab/out/build'; S9 = DJ + '/stemlab/s9'; SR = 44100
rd = lambda p: sf.read(p, dtype='float32', always_2d=True)[0]
X = rd(f'{B}/full_19.wav'); n = len(X); d0 = rd(f'{B}/fullb_19/drums.wav')[:n]; v = rd(f'{B}/fullm_19/vocal.wav')[:n]; b = rd(f'{B}/fullm_19/bass.wav')[:n]
d = L.deecho(L.tonal_cut(d0, X - d0 - v, SR, **L.SETTINGS['tonal']), SR, **L.SETTINGS['deecho'])
songs = {'19': (d, v, b, X - d - v), '06': tuple(rd(f'{S9}/full/06/{k}.wav') for k in ('drums', 'vocals', 'bass', 'melody'))}
for nn, (d, v, b, m) in songs.items():
    o = f'{S9}/mv_local/{nn}'; os.makedirs(o, exist_ok=True)
    for k, y in (('drums', d), ('vocals', v), ('bass', b), ('other', m - b), ('guitar', 0 * v), ('piano', 0 * v)):
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'libmp3lame', '-b:a', '320k', f'{o}/{k}.mp3'], stdin=subprocess.PIPE)
        p.communicate(y.astype('<f4').tobytes()); assert p.returncode == 0
    print(nn, 'done', flush=True)
