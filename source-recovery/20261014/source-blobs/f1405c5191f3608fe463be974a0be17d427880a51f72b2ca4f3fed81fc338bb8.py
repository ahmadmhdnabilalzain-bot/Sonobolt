def estimated_transient_position(data,expected,offset=0):
    """Fixed estimator shared by native and transformed owned-waveform controls."""
    import numpy as np
    center=round(expected);lo=max(0,center-882);hi=min(len(data),center+883)
    sample=data[lo:hi,0];assert len(sample)>1500
    spectrum=np.fft.rfft(sample);freq=np.fft.rfftfreq(len(sample),1/44100)
    spectrum[(freq<4500)|(freq>5500)]=0
    band=np.fft.irfft(spectrum,n=len(sample))
    energy=np.convolve(band*band,np.ones(45)/45,mode='same')
    return lo+int(np.argmax(energy))+offset,float(np.max(energy))

