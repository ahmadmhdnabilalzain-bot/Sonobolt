import numpy as np
import soundfile as sf
from scipy.signal import find_peaks
from djai.deck import prepare_deck


def test_stretched_transients_follow_time_mapping(tmp_path):
    sr = 44100
    audio = np.zeros(sr*5)
    click = .5*np.hanning(441)
    for second in (1,2,3,4):
        first = second*sr-220
        audio[first:first+len(click)] += click
    source, output = tmp_path/'clicks.wav',tmp_path/'stretched.wav'
    sf.write(source,audio,sr,subtype='FLOAT')
    prepare_deck(source,output,duration_seconds=5,tempo=1.2)
    result, rate = sf.read(output)
    peaks, _ = find_peaks(abs(result[:,0]),height=.05,distance=int(.5*sr))
    assert len(peaks) == 4
    assert np.max(abs(peaks/rate-np.asarray([1,2,3,4])/1.2)) < .03
