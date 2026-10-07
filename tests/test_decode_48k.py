import numpy as np
import soundfile as sf
import pytest
from djai.audio import decode_file,AudioError
from djai.cache import file_hash


def test_48k_canonical_preserves_duration_frequency_and_original(tmp_path):
    original=tmp_path/'source.wav';out=tmp_path/'canonical.wav'
    signal=.2*np.sin(2*np.pi*1000*np.arange(88200)/44100)
    sf.write(original,signal,44100,subtype='FLOAT');digest=file_hash(original)
    decode_file(original,out,sample_rate=48000,channels=1)
    data,rate=sf.read(out);info=sf.info(out)
    assert rate==48000 and info.frames==96000 and info.channels==1 and info.subtype=='FLOAT'
    frequency=np.fft.rfftfreq(len(data),1/rate)[np.argmax(np.abs(np.fft.rfft(data)))]
    assert frequency==pytest.approx(1000)
    assert file_hash(original)==digest
    with pytest.raises(AudioError,match='new file'):decode_file(original,out,sample_rate=48000,channels=1)
