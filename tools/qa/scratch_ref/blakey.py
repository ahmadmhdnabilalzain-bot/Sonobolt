"""DJ Blakey 90s mix: per-transition measurements (research only)."""
import json, numpy as np, librosa, pyloudnorm, matplotlib
from scipy.signal import butter, sosfiltfilt
matplotlib.use("Agg"); import matplotlib.pyplot as plt
F = "/home/user/research/scratching/reference/dj_blakey_90s_16_songs.mp3"
W = "/home/user/research/scratching/reference/work/"
C = [5.6, 29.7, 41.8, 61.3, 79.9, 94.7, 108.7, 147.7, 162.5, 180.2, 206.2, 219.2, 231.3, 246.1, 263.8, 279.6, 299.1]
SR = 22050
y44, _ = librosa.load(F, sr=44100, mono=False); y44 = y44.T
y = librosa.to_mono(y44.T); y = librosa.resample(y, orig_sr=44100, target_sr=SR)
D = librosa.stft(y, n_fft=2048, hop_length=512)
H, P = librosa.decompose.hpss(D, margin=2.0)
h = librosa.istft(H, hop_length=512, length=len(y))
h = sosfiltfilt(butter(4, 150, btype="high", fs=SR, output="sos"), h)
HOP = 256
f0, vf, _ = librosa.pyin(h, fmin=70, fmax=2000, sr=SR, frame_length=1024, hop_length=HOP)
tf = np.arange(len(f0)) * HOP / SR
lf = np.log2(np.where(np.isfinite(f0), f0, np.nan))
slope = np.abs(np.gradient(lf)) / (HOP / SR)                       # octaves per second
glide = vf & np.isfinite(slope) & (slope > 4.0)
# scratch regions: glide frames merged over 300 ms gaps, at least 150 ms long and >= 6 glide frames
idx = np.flatnonzero(glide)
regions = []
if idx.size:
    a = b = idx[0]; cnt = 1
    for i in idx[1:]:
        if (i - b) * HOP / SR <= 0.3: b = i; cnt += 1
        else:
            regions.append((a, b, cnt)); a = b = i; cnt = 1
    regions.append((a, b, cnt))
regions = [(tf[a], tf[b], c) for a, b, c in regions if (tf[b] - tf[a]) >= 0.15 and c >= 6]
json.dump([dict(t0=round(a, 3), t1=round(b, 3), glide_frames=int(c)) for a, b, c in regions], open(W + "blakey_scratch_regions.json", "w"))
meter = pyloudnorm.Meter(44100)
def lufs(t0, t1):
    seg = y44[int(max(0, t0) * 44100):int(t1 * 44100)]
    if len(seg) < 0.45 * 44100: return None
    v = meter.integrated_loudness(seg); return round(float(v), 1) if np.isfinite(v) else None
def band_db(t0, t1, lo, hi):
    seg = y44[int(max(0, t0) * 44100):int(t1 * 44100)].mean(1)
    if len(seg) < 2048: return None
    s = sosfiltfilt(butter(4, [lo, hi], btype="band", fs=44100, output="sos"), seg)
    return round(float(10 * np.log10(np.mean(s ** 2) + 1e-12)), 1)
def tempo(t0, t1):
    seg = y[int(max(0, t0) * SR):int(t1 * SR)]
    if len(seg) < 4 * SR: return None
    tp, _ = librosa.beat.beat_track(y=seg, sr=SR, start_bpm=99)
    return round(float(np.atleast_1d(tp)[0]), 1)
chroma = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=512)
tc = librosa.times_like(chroma, sr=SR, hop_length=512)
def chroma_mean(t0, t1):
    sel = (tc >= t0) & (tc < t1); v = chroma[:, sel].mean(1); return v / (np.linalg.norm(v) + 1e-9)
onset = librosa.onset.onset_strength(y=y, sr=SR, hop_length=256)
to = librosa.times_like(onset, sr=SR, hop_length=256)
rows = []
for c in C:
    tb_, ta_ = tempo(c - 12, c - 0.5), tempo(c + 0.5, c + 12)
    cd = float(1 - chroma_mean(c - 8, c - 0.5) @ chroma_mean(c + 0.5, c + 8))
    # the new song's 1: strongest onset within +-0.6 s of c
    sel = (to >= c - 0.6) & (to <= c + 0.6)
    entry = float(to[sel][np.argmax(onset[sel])])
    bpm_ = ta_ or tb_ or 99.0
    beat = 60.0 / bpm_
    near = [(a, b, n) for a, b, n in regions if b >= entry - 6 * beat and a <= entry + 2 * beat]
    r = dict(cand=c, entry=round(entry, 3), bpm_before=tb_, bpm_after=ta_, chroma_change=round(cd, 3))
    if near:
        a = min(x[0] for x in near); b = max(x[1] for x in near)
        r.update(scratch_start=round(a, 3), scratch_end=round(b, 3), start_beats_rel=round((a - entry) / beat, 2),
                 end_beats_rel=round((b - entry) / beat, 2), length_s=round(b - a, 2), length_beats=round((b - a) / beat, 2),
                 scratch_regions=len(near))
        r["lufs_scratch"] = lufs(a, b + 0.05)
        r["lufs_before"] = lufs(a - 4 * beat, a)
        r["lufs_after"] = lufs(entry + 0.05, entry + 0.05 + 4 * beat)
        r["low_db_before"], r["low_db_during"] = band_db(a - 2 * beat, a, 30, 150), band_db(a, b, 30, 150)
        r["mid_db_before"], r["mid_db_during"] = band_db(a - 2 * beat, a, 300, 3000), band_db(a, b, 300, 3000)
        sel = (tf >= a) & (tf <= b) & vf & np.isfinite(f0)
        if sel.sum() > 5:
            rest = np.median(f0[sel]); sp = f0[sel] / rest
            r.update(f0_median_hz=round(float(rest), 1), speed_p90=round(float(np.percentile(sp, 90)), 2), speed_p10=round(float(np.percentile(sp, 10)), 2),
                     glide_share=round(float(glide[(tf >= a) & (tf <= b)].mean()), 2))
        # strokes: harmonic-layer envelope segments in the region
        seg = h[int(a * SR):int(b * SR)]
        e = 10 * np.log10(np.array([np.mean(seg[i:i + 110] ** 2) for i in range(0, max(len(seg) - 110, 1), 110)]) + 1e-12)
        on = e > e.max() - 20
        r["strokes"] = int(np.sum(np.diff(on.astype(int)) == 1) + (1 if on[0] else 0))
        S = np.abs(librosa.stft(seg, n_fft=1024, hop_length=256)) ** 2
        cen = librosa.feature.spectral_centroid(S=S, sr=SR)[0]
        r["centroid_hz_median"] = round(float(np.median(cen)), 0)
    rows.append(r)
    print(r, flush=True)
json.dump(rows, open(W + "blakey_transitions.json", "w"), indent=1)
# contact sheets: +-8 s around each candidate
for sheet in range(0, len(C), 6):
    cs = C[sheet:sheet + 6]
    fig, axs = plt.subplots(len(cs), 1, figsize=(16, 3.0 * len(cs)))
    for ax, c, r in zip(np.atleast_1d(axs), cs, rows[sheet:sheet + 6]):
        a0 = max(0, c - 8); seg = y[int(a0 * SR):int((c + 6) * SR)]
        ax.specgram(seg, NFFT=1024, Fs=SR, noverlap=768, cmap="magma", vmin=-110, xextent=(a0, a0 + len(seg) / SR))
        ax.set_ylim(0, 5000); ax.axvline(r["entry"], color="white", lw=1.2)
        for a, b, n in regions:
            if b >= a0 and a <= c + 6: ax.axvspan(a, b, ymin=0.92, ymax=1.0, color="cyan", alpha=0.8)
        ax.set_title(f"cand {c}: entry {r['entry']} bpm {r['bpm_before']}->{r['bpm_after']} chroma {r['chroma_change']}", fontsize=9)
    fig.tight_layout(); fig.savefig(W + f"blakey_sheet_{sheet // 6}.png", dpi=60); plt.close(fig)
