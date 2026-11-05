"""mp3 round-trip of a stem dir (ceiling for comparing WAV to MVSEP's MP3s), and residual 'other' for Mega53.
usage: post.py mp3 SRC DST | post.py mega DIR MIX.wav"""
import os, subprocess, sys, numpy as np, soundfile as sf
if sys.argv[1] == 'mp3':
    s, d = sys.argv[2:4]; os.makedirs(d, exist_ok=True)
    for f in os.listdir(s):
        if f.endswith('.wav'):
            m = os.path.join(d, f[:-4] + '.mp3'); o = os.path.join(d, f)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(s, f), '-c:a', 'libmp3lame', '-b:a', '320k', m], check=True)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', m, '-c:a', 'pcm_f32le', o], check=True); os.remove(m)
else:
    d, mix = sys.argv[2:4]; x, sr = sf.read(mix, dtype='float32'); r = x.copy()
    if os.path.exists(f'{d}/vocal.wav'): os.replace(f'{d}/vocal.wav', f'{d}/vocals.wav')
    for k in ('vocals', 'drums', 'bass', 'guitar', 'piano'):
        y, _ = sf.read(f'{d}/{k}.wav', dtype='float32'); r[:len(y)] -= y
    sf.write(f'{d}/other.wav', r, sr, subtype='FLOAT')
