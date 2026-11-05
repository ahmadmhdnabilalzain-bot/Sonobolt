"""Lag of already-stored demucs-CLI stems (MP3 input) against ffmpeg-decoded mix."""
import os, subprocess, sys, numpy as np
from scipy.signal import correlate
SR=44100
def dec(p):
    b=subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout
    return np.frombuffer(b,'<f4').reshape(-1,2).mean(1)
W=os.environ['DJAI_WORK']
for nn in sys.argv[1:]:
    d=f'{W}/tracks/{nn}/stems/htdemucs/{nn}'; print(nn, os.listdir(d)[:6])
    m=dec(f'{W}/inputs/{nn}.mp3'); s=sum(dec(f'{d}/{f}') for f in os.listdir(d) if f.endswith(('.wav','.mp3','.flac')))
    a=len(m)//3; w=30*SR; r=m[a:a+w]; y=s[a:a+w]
    c=correlate(y,r,mode='same',method='fft'); mid=len(c)//2; L=int(np.argmax(c[mid-4410:mid+4411]))-4410
    print(nn,'lag samples',L, len(m), len(s), 'len diff', len(s)-len(m))
