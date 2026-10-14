import json
import math
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, correlate, correlation_lags
from djai.cache import file_hash

root = Path.cwd()
output = Path(__file__).resolve().parent
result_path = root/'.runtime/el-haraka-intro-20261014/final-local-result.json'
separation_path = root/'.runtime/el-haraka-intro-20261014/final-local-separation.json'
result = json.loads(result_path.read_text())
separation = json.loads(separation_path.read_text())
first,last = result['selection']['source_start_frame'],result['selection']['source_end_frame']
rate = result['sample_rate_hz']
def read(path,start,count):
    with sf.SoundFile(path) as reader:
        assert reader.samplerate == rate
        reader.seek(start)
        data = reader.read(count,dtype='float32',always_2d=True)
        assert len(data)==count and np.isfinite(data).all()
        return data
stems = {}
for row in separation['stems']:
    path = Path(row['path'])
    assert file_hash(path)==row['sha256']
    stems[row['name']] = read(path,first,last-first)
unity = stems['drums']+stems['bass']+stems['other']
intro = read(result['audio']['intro'],0,last-first)
mp3 = read(root/'demo-output/el-haraka-intro-20261014/El Haraka de - smooth eight bar intro.mp3',0,last-first)
def energy(data): return float(np.mean(data.astype(np.float64)**2))
def profile(data):
    total = energy(data)
    rows = {}
    for low,high,label in [(20,160,'20_160Hz'),(160,1000,'160_1000Hz'),
                           (1000,5000,'1000_5000Hz'),(5000,16000,'5000_16000Hz')]:
        band = sosfilt(butter(4,[low,high],btype='bandpass',fs=rate,output='sos'),data,axis=0)
        measured = energy(band)
        rows[label] = {'band_rms_dbfs':10*math.log10(max(measured,1e-30)),
                       'band_relative_to_total_db':10*math.log10(max(measured/total,1e-30))}
    return rows
control,prepared,encoded = profile(unity),profile(intro),profile(mp3)
differences = {key:prepared[key]['band_relative_to_total_db']-control[key]['band_relative_to_total_db']
               for key in control}
codec_differences = {key:encoded[key]['band_relative_to_total_db']-prepared[key]['band_relative_to_total_db']
                     for key in control}
# Decoded first-phrase waveform comparison, with decoder delay considered.
a=intro[:rate*3].mean(axis=1).astype(np.float64)
b=mp3[:rate*3].mean(axis=1).astype(np.float64)
correlation=correlate(a,b,mode='full',method='fft')
lags=correlation_lags(len(a),len(b),mode='full')
allowed=np.abs(lags)<=round(rate*.1)
lag=int(lags[allowed][int(np.argmax(correlation[allowed]))])
if lag>0: a,b=a[lag:],b[:-lag]
elif lag<0: a,b=a[:lag],b[-lag:]
coefficient=float(np.dot(a,b)/np.sqrt(np.dot(a,a)*np.dot(b,b)))
report = {'status':'measured','source_sha256':result['source_sha256'],
    'donor_source_seconds':[first/rate,last/rate],
    'actual_fixed_stem_gains':result['construction']['stem_gains'],
    'other_attenuation_db':20*math.log10(.08),
    'unity_separated_instrumental_control':control,'delivered_intro_first_phrase':prepared,
    'relative_band_change_from_same_stem_control_db':differences,
    'mp3_relative_band_change_from_saved_wav_db':codec_differences,
    'mp3_wav_first_3_seconds_alignment_lag_frames':lag,
    'mp3_wav_first_3_seconds_correlation':coefficient,
    'model_activity_source_seconds':result['selection']['cue_selection']['vocal_onset_frame']/rate,
    'selected_source_bar_seconds':result['cue_source_frame']/rate,
    'actual_first_lyric_verified':False,'user_reports_vocals_late_bars':[4,8],
    'four_to_eight_intro_bars_seconds':[result['cue_output_frame']/rate/2,result['cue_output_frame']/rate],
    'limitations':['Unity control uses the same separated stems, not a clean independent instrumental master.',
                   'Band-energy differences do not certify audible separation artifacts or musical taste.',
                   'Correlation assesses this excerpt, not every possible codec defect.',
                   'Stem amplitude activity is not verified singing or first-word timing.']}
(output/'diagnosis.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
