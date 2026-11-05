"""Whole-file ffmpeg decode (gapless honoured), then slice: no -ss seek ambiguity."""
import subprocess, sys, numpy as np, soundfile as sf
p, st, dur, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]; SR = 44100
b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
x = np.frombuffer(b, '<f4').reshape(-1, 2); sf.write(out, x[int(st * SR):int((st + dur) * SR)], SR, subtype='FLOAT')
