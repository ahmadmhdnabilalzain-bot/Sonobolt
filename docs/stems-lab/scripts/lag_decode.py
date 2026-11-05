"""Does demucs' own MP3 reader differ from plain ffmpeg? (no model involved)"""
import os, subprocess, sys, numpy as np
import demucs.audio as A
SR=44100
p=os.environ['DJAI_WORK']+'/inputs/31.mp3'
b=subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout
a=np.frombuffer(b,'<f4').reshape(-1,2).mean(1)
d=A.AudioFile(p).read(streams=0,samplerate=SR,channels=2).numpy().mean(0)
print('plain ffmpeg',len(a),'demucs AudioFile',len(d),'diff',len(d)-len(a))
i=SR*60; r=a[i:i+SR*10]
c=[(np.dot(r,d[i+L:i+L+len(r)]),L) for L in range(-3000,3000)]
print('demucs reader late by', max(c)[1], 'samples; rel corr', max(c)[0]/np.dot(r,r))
