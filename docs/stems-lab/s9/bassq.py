import sys
from lab import *
from drumlab_dec import dec
for k in ('06','19','22'):
    a=int(WIN[k]*SR); mv=dec(f'{W}/mvsep/{k}/bass.mp3')[a:a+60*SR]; bb=rd(f'{B}/bsr4_{k}/bass.wav'); mb=rd(f'{B}/a53_{k}/bass.wav'); n=min(len(mv),len(bb),len(mb)); mv,bb,mb=mv[:n],bb[:n],mb[:n]
    sos=butter(4,120,'lp',fs=SR,output='sos'); low=lambda x:sosfiltfilt(sos,x,axis=0)
    mono=lambda x:(lambda l:(x-l)+l.mean(1,keepdims=True))(low(x))
    print(k,'vs MVSEP (reference, not truth): bsr %.1f mega %.1f avg %.1f mega-mono-low %.1f'%(sdr(bb,mv),sdr(mb,mv),sdr((bb+mb)/2,mv),sdr(mono(mb),mv)),'level db bsr %.1f mega %.1f mv %.1f'%tuple(10*np.log10(np.mean(x**2)) for x in (bb,mb,mv)),flush=True)
