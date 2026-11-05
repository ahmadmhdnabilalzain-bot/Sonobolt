# Derives data/mix.js from one real run of the product. Numbers only: no audio, titles or lyrics leave this script.
# Run: <venv python> tools/derive.py <job out dir> <ffmpeg>   (from site-v3/concepts)
import json, base64, subprocess, sys, numpy as np
from pathlib import Path
from scipy.signal import butter, sosfiltfilt

OUT, FF = Path(sys.argv[1]), sys.argv[2]
rep = json.loads((OUT / 'mix_report.json').read_text()); spans = json.loads((OUT / 'deck_spans.json').read_text())
SR = spans['rate']; h = rep['handovers'][0]; bars = np.array(rep['bar_bounds_s'])

# The window: whole bars around the first join, from 3 bars before the overlap to 1 bar after the handover.
i1 = int(np.argmin(abs(bars - h['handover_s']))) + 1; i0 = i1 - 11
t0, t1 = float(bars[i0]), float(bars[i1]); dur = t1 - t0; n = int(round(dur * SR))

def deck(k):
    d = spans['decks'][k]; a = np.zeros(n, 'float32')
    for key in ('track', 'vocal'):
        m = np.load(OUT / d[key], mmap_mode='r'); st = int(t0 * SR) - d['offset_frames']
        lo, hi = max(st, 0), min(st + n, len(m))
        if hi > lo: a[lo - st:hi - st] += np.asarray(m[lo:hi], 'float32')
    return a
A, B = deck(0), deck(1)
pcm = subprocess.run([FF, '-v', 'error', '-ss', str(t0), '-t', str(dur), '-i', str(OUT / 'mix.mp3'), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
MIX = np.frombuffer(pcm, 'float32'); MIX = np.pad(MIX, (0, max(0, n - len(MIX))))[:n]

def bands(x):
    return [sosfiltfilt(butter(4, 180, 'low', fs=SR, output='sos'), x),
            sosfiltfilt(butter(4, [180, 2500], 'band', fs=SR, output='sos'), x),
            sosfiltfilt(butter(4, 2500, 'high', fs=SR, output='sos'), x)]
def peak(x, rate):
    hop = SR / rate; m = int(dur * rate); e = np.floor(np.arange(m + 1) * hop).astype(int)
    return np.array([np.abs(x[e[i]:max(e[i + 1], e[i] + 1)]).max() for i in range(m)])
def rms(x, rate, win):
    w = int(win * SR); c = np.cumsum(x.astype('float64') ** 2); c = np.insert(c, 0, 0)
    m = int(dur * rate); pos = (np.arange(m) + .5) / rate * SR
    a = np.clip((pos - w / 2).astype(int), 0, n); b = np.clip((pos + w / 2).astype(int), 0, n)
    return np.sqrt((c[b] - c[a]) / np.maximum(b - a, 1))
db = lambda v, lo=-60., hi=0.: np.clip((20 * np.log10(np.maximum(v, 1e-6)) - lo) / (hi - lo), 0, 1)
u8 = lambda v: (np.clip(v, 0, 1) * 255 + .5).astype('uint8')
b64 = lambda a: base64.b64encode(a.tobytes()).decode()

WF, LV, RD = 120, 60, 10
BA, BB = bands(A), bands(B); BM = bands(MIX)
bar = float(np.median(np.diff(bars[i0:i1])))
out = {'t0': round(t0, 3), 'dur': round(dur, 3), 'bars': [round(float(b - t0), 3) for b in bars[i0:i1 + 1]], 'wfRate': WF, 'lvRate': LV, 'rdRate': RD,
       'swap': [round(s - t0, 3) for s in h['bass_swap_s']], 'echo': round(h['fade_echo_riser_s'][0] - t0, 3), 'handover': round(h['handover_s'] - t0, 3),
       'overlap': round(next(e['overlap_start_s'] for e in rep['events'] if e.get('event', '').startswith('exit')) - t0, 3),
       'bpmA': rep['tempo_frames'][0]['exit_entry_bpm'][0], 'bpmB': rep['tempo_frames'][0]['exit_entry_bpm'][1], 'meetBpm': rep['tempo_frames'][0]['meet_bpm'],
       'alignMs': h['incoming_beat_align_ms'], 'truePeak': rep['master']['mp3_true_peak_dbtp'], 'spreadLu': rep['song_loudness_lufs']['spread_lu']}

# Waveform columns (3 band peaks): 120 per second, per deck, interleaved low mid high.
for name, b in (('wfA', BA), ('wfB', BB)):
    out[name] = b64(np.stack([u8(db(peak(x, WF), -54, -6)) for x in b], 1))
# Meter level: 60 per second, 30 ms RMS, -60 to 0 dBFS.
out['lvA'] = b64(u8(db(rms(A, LV, .03)))); out['lvB'] = b64(u8(db(rms(B, LV, .03))))
# Ride: 10 per second, one-bar RMS, -60 to 0 dB, per deck: full low mid high. This is what moves faders and EQ knobs.
for name, x, bb in (('rdA', A, BA), ('rdB', B, BB)):
    out[name] = b64(np.stack([u8(db(rms(s, RD, bar))) for s in (x, *bb)], 1))
# Sub: 60 per second. Low-band envelope of the mix (0..1 against its own 99th percentile), and the low-passed signal itself.
lo = sosfiltfilt(butter(4, 120, 'low', fs=SR, output='sos'), MIX)
env = peak(lo, LV); out['subEnv'] = b64(u8(env / np.quantile(env, .99)))
frames = (np.arange(int(dur * LV)) / LV * SR).astype(int); raw = lo[np.clip(frames, 0, n - 1)]
out['subSig'] = b64(u8(.5 + .5 * raw / np.quantile(np.abs(raw), .995)))

# Spectrogram: 30 columns per second, 96 log bands, 30 Hz to 16 kHz. Last 2 s cross-blended into the first for a clean loop.
S_R, NB, FFT = 30, 96, 4096
hop = SR / S_R; m = int(dur * S_R); win = np.hanning(FFT); fr = np.fft.rfftfreq(FFT, 1 / SR)
edges = np.geomspace(30, 16000, NB + 1); idx = [np.where((fr >= edges[i]) & (fr < edges[i + 1]))[0] for i in range(NB)]
sp = np.zeros((m, NB))
for i in range(m):
    st = int(i * hop); seg = MIX[st:st + FFT]
    if len(seg) < FFT: seg = np.pad(seg, (0, FFT - len(seg)))
    mag = np.abs(np.fft.rfft(seg * win))
    for j in range(NB):
        k = idx[j]; sp[i, j] = mag[k].mean() if len(k) else mag[np.argmin(abs(fr - edges[j]))]
tilt = (np.geomspace(30, 16000, NB) / 200.) ** .42  # gentle pink-to-white tilt so highs read as well as lows, as an analyser would show them
sp = 20 * np.log10(np.maximum(sp * tilt, 1e-6)); hi = np.quantile(sp, .995); sp = np.clip((sp - (hi - 58)) / 58, 0, 1)
bl = S_R * 2
for i in range(bl):
    w = (i + 1) / (bl + 1); sp[m - bl + i] = sp[m - bl + i] * (1 - w) + sp[i] * w
out['specRate'] = S_R; out['specBands'] = NB; out['spec'] = b64(u8(sp))

js = '// Generated by tools/derive.py from one real run of the product. Measured numbers only: no audio, titles or lyrics.\nexport const MIX=' + json.dumps(out, separators=(',', ':')) + ';\n'
Path('data/mix.js').write_text(js)
print('bytes', len(js), 't0', t0, 'dur', dur, {k: out[k] for k in ('swap', 'echo', 'handover', 'overlap', 'meetBpm', 'alignMs')})
rd = np.frombuffer(base64.b64decode(out['rdA']), 'uint8').reshape(-1, 4) / 255 * 60 - 60; rb = np.frombuffer(base64.b64decode(out['rdB']), 'uint8').reshape(-1, 4) / 255 * 60 - 60
for s in range(0, len(rd), 25): print(f"{s / RD:5.1f} A full {rd[s, 0]:6.1f} low {rd[s, 1]:6.1f} | B full {rb[s, 0]:6.1f} low {rb[s, 1]:6.1f}")
