import json, numpy as np, librosa, pyloudnorm
from scipy.signal import butter, sosfiltfilt, find_peaks
F = "/home/user/research/scratching/reference/dj_blakey_90s_16_songs.mp3"; W = "/home/user/research/scratching/reference/work/"
y, sr = librosa.load(F, sr=44100, mono=False); y = y.T; m = y.mean(1)
M = pyloudnorm.Meter(sr); BEAT = 60 / 99.4
# (entry s, scratch start, end rel. to entry, label, after-scratch note) -- windows read from the zoomed spectrograms
CASES = [(2.57, -2.57, -0.05, "intro: scratch alone before the beat starts", "beat starts on the 1"),
         (60.987, -2.1, -0.2, "8th-note up-down sweeps on a tonal hit, A thinned", "hard cut on the 1"),
         (94.169, -4.0, -0.4, "zig-zag sweeps on every beat, then a spin-back", "falling sweep 0..+1.2 s, B at +1.4 s"),
         (206.727, -4.0, -0.3, "zig-zag sweeps over A's last bar", "short gap, B on the 1"),
         (245.574, -1.3, 0.0, "fast cuts/transform for 2 beats", "A cut, B on the 1"),
         (30.105, -2.4, -0.6, "uncertain: curved sweeps (scratch or vocal)", "cut on the 1"),
         (42.33, -2.2, -0.3, "uncertain: small sweeps", "change on the 1")]
def lufs(a, b):
    s = y[int(a * sr):int(b * sr)]
    if len(s) < 0.45 * sr: return None
    v = M.integrated_loudness(s); return round(float(v), 1) if np.isfinite(v) else None
def band(a, b, lo, hi):
    s = sosfiltfilt(butter(4, [lo, hi], btype="band", fs=sr, output="sos"), m[int(a * sr):int(b * sr)])
    return float(10 * np.log10(np.mean(s ** 2) + 1e-12))
out = []
for e, s0, s1, label, after in CASES:
    a, b = e + s0, e + s1
    seg = m[int(a * sr):int(b * sr)]
    bp = sosfiltfilt(butter(4, [200, 3000], btype="band", fs=sr, output="sos"), seg)
    y22 = librosa.resample(bp.astype(np.float32), orig_sr=sr, target_sr=22050)
    f0, vf, _ = librosa.pyin(y22, fmin=80, fmax=1500, sr=22050, frame_length=1024, hop_length=128)
    ok = vf & np.isfinite(f0)
    lf = np.log2(np.where(ok, f0, np.nan))
    sl = np.abs(np.gradient(lf)) * 22050 / 128
    peaks, _ = find_peaks(np.nan_to_num(lf, nan=-9), prominence=0.25)
    S = np.abs(librosa.stft(seg.astype(np.float32), n_fft=2048, hop_length=512)) ** 2
    cen = float(np.median(librosa.feature.spectral_centroid(S=S, sr=sr)[0]))
    pre = m[int((a - 4 * BEAT) * sr):int(a * sr)]
    Sp = np.abs(librosa.stft(pre.astype(np.float32), n_fft=2048, hop_length=512)) ** 2
    cen_pre = float(np.median(librosa.feature.spectral_centroid(S=Sp, sr=sr)[0]))
    r = dict(entry_s=e, label=label, after=after, start_beats=round(s0 / BEAT, 2), end_beats=round(s1 / BEAT, 2),
             length_s=round(s1 - s0, 2), length_beats=round((s1 - s0) / BEAT, 2),
             lufs_during=lufs(a, b), lufs_4beats_before=lufs(a - 4 * BEAT, a) if a - 4 * BEAT > 0 else None,
             lufs_4beats_after=lufs(e + 0.05, e + 0.05 + 4 * BEAT),
             low_change_db=round(band(a, b, 30, 150) - band(max(0, a - 2 * BEAT), max(a, 0.5), 30, 150), 1) if a > 0.5 else None,
             mid_change_db=round(band(a, b, 1000, 4000) - band(max(0, a - 2 * BEAT), max(a, 0.5), 1000, 4000), 1) if a > 0.5 else None,
             centroid_hz=round(cen), centroid_hz_before=round(cen_pre) if len(pre) > 2048 else None,
             pitched_share=round(float(ok.mean()), 2),
             f0_p10_p90_hz=[round(float(np.nanpercentile(f0[ok], 10)), 1), round(float(np.nanpercentile(f0[ok], 90)), 1)] if ok.sum() > 5 else None,
             sweep_octaves_p90=round(float(np.nanpercentile(lf[ok], 95) - np.nanpercentile(lf[ok], 5)), 2) if ok.sum() > 5 else None,
             glide_oct_per_s_median=round(float(np.nanmedian(sl[ok])), 2) if ok.sum() > 5 else None,
             glide_oct_per_s_p90=round(float(np.nanpercentile(sl[ok], 90)), 2) if ok.sum() > 5 else None,
             pitch_peaks_per_beat=round(len(peaks) / ((s1 - s0) / BEAT), 2))
    out.append(r); print(r, flush=True)
json.dump(out, open(W + "blakey_cases.json", "w"), indent=1)
