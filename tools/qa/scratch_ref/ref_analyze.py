"""Measure a scratch performance: scratch vs beat loudness, strokes, speed curves, fader edges, timbre, rhythm.
usage: ref_analyze.py MODE OUT.json  (MODE: ref-hpss | ref-bsr4 | ours:<dir>:<name>)"""
import sys, json
import numpy as np, librosa, pyloudnorm, soundfile as sf
from scipy.signal import butter, sosfiltfilt
from djai.lean.audio_io import load
from djai.lean import scratch_demo_v3 as V3
SR = 44100
REF = "/home/user/research/scratching/reference/mr_viktor_daily_thrill.mp3"


def hp(x, hz): return sosfiltfilt(butter(4, hz, btype="high", fs=SR, output="sos"), x, axis=0)
def lp(x, hz): return sosfiltfilt(butter(4, hz, btype="low", fs=SR, output="sos"), x, axis=0)
def mono(x): return x.mean(axis=1) if x.ndim == 2 else x


def layers(mode):
    if mode == "ref-hpss":
        x = load(REF).astype(np.float64)
        m = mono(x)
        D = librosa.stft(m, n_fft=4096, hop_length=1024)
        H, P = librosa.decompose.hpss(D, margin=2.0)
        h = librosa.istft(H, hop_length=1024, length=len(m)); p = librosa.istft(P, hop_length=1024, length=len(m))
        scratch = hp(h, 150.0); beat = p + lp(h, 150.0)
        return np.stack([scratch]*2, 1), np.stack([beat]*2, 1), x, "HPSS (librosa, margin 2): harmonic > 150 Hz = scratch; percussive + harmonic < 150 Hz = beat"
    if mode == "ref-bsr4":
        x = load(REF).astype(np.float64)
        d = np.load("/home/user/research/scratching/reference/work/stems_bsr4.npz")
        dr, vo, me = (d[k].astype(np.float64) for k in ("drums", "vocals", "melody"))
        scratch = vo + hp(me, 150.0); beat = dr + lp(me, 150.0)
        return scratch, beat, x, "engine BS-Roformer 4-stem (bsr4): vocals + (mix - drums - vocals) above 150 Hz = scratch; drums + the rest under 150 Hz = beat"
    _, d, name = mode.split(":")
    mix = load(f"{d}/{name}.mp3").astype(np.float64)
    sc, _ = sf.read(f"{d}/{name}_scratch.wav", always_2d=True)
    n = min(len(mix), len(sc)); mix, sc = mix[:n], sc[:n]
    return sc, mix - sc, mix, "exact stems of our render (scratch layer as heard; music = mix - layer)"


def k_lufs(x):
    if len(x) < int(0.45 * SR) or not np.any(x): return None
    v = pyloudnorm.Meter(SR).integrated_loudness(x if x.ndim == 2 else np.stack([x, x], 1))
    return float(v) if np.isfinite(v) else None


def main(mode, out, t0=None, t1=None, bpm=None, down=None):
    scratch, beat, mix, method = layers(mode)
    if t0 is not None:
        i0, i1 = int(t0 * SR), int(t1 * SR); scratch, beat, mix = scratch[i0:i1], beat[i0:i1], mix[i0:i1]
    res = dict(mode=mode, method=method, seconds=len(mix) / SR)
    res["mix_lufs"] = k_lufs(mix)
    # grid
    if bpm is None:
        g = V3.fit_grid(beat if np.any(beat) else mix)
        bpm, down = g["bpm"], g["downbeat"]
        res["grid"] = dict(bpm=round(bpm, 2), downbeat=round(down, 3), residual_ms=g["residual_ms_median"], phase_strength=g["phase_strength"])
    else:
        res["grid"] = dict(bpm=bpm, downbeat=down, given=True)
    beat_s = 60.0 / bpm
    # (1) loudness over time, 4-beat windows
    win = 4 * beat_s
    rows = []
    t = 0.0
    while t + win <= len(mix) / SR:
        a, b = int(t * SR), int((t + win) * SR)
        ls, lb = k_lufs(scratch[a:b]), k_lufs(beat[a:b])
        rows.append(dict(t=round(t, 2), scratch_lufs=ls, beat_lufs=lb, diff=None if (ls is None or lb is None) else round(ls - lb, 2)))
        t += win
    res["loudness_windows"] = rows
    diffs = np.array([r["diff"] for r in rows if r["diff"] is not None and r["scratch_lufs"] > -45])
    res["scratch_minus_beat_lu"] = dict(median=float(np.median(diffs)) if len(diffs) else None,
                                        p10=float(np.percentile(diffs, 10)) if len(diffs) else None,
                                        p90=float(np.percentile(diffs, 90)) if len(diffs) else None, windows=int(len(diffs)))
    res["scratch_lufs_integrated"], res["beat_lufs_integrated"] = k_lufs(scratch), k_lufs(beat)
    # (2) strokes from the scratch layer: 5 ms frames, relative to a rolling 2 s max
    s = mono(scratch)
    hop = int(0.005 * SR)
    e = np.array([np.mean(s[i:i + hop] ** 2) for i in range(0, len(s) - hop, hop)])
    db = 10 * np.log10(e + 1e-12)
    from scipy.ndimage import maximum_filter1d
    ref = maximum_filter1d(db, size=400)               # 2 s
    on = (db > ref - 25) & (db > -60)
    segs = []
    i = 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]: j += 1
            if j - i >= 3: segs.append((i, j))
            i = j
        else:
            i += 1
    # pitch track for speed
    y22 = librosa.resample(s.astype(np.float32), orig_sr=SR, target_sr=22050)
    f0, vflag, _ = librosa.pyin(y22, fmin=60, fmax=2000, sr=22050, frame_length=1024, hop_length=110)
    tf = np.arange(len(f0)) * 110 / 22050
    voiced = f0[vflag & np.isfinite(f0)]
    rest = float(np.median(voiced)) if voiced.size else None
    strokes = []
    for k, (a, b) in enumerate(segs):
        ta, tb_ = a * 0.005, b * 0.005
        seg_db = db[a:b]
        rise = (np.argmax(seg_db >= seg_db.max() - 3)) * 5.0
        fall = (len(seg_db) - 1 - np.flatnonzero(seg_db >= seg_db.max() - 3)[-1]) * 5.0
        edge_in = float(seg_db[min(1, len(seg_db) - 1)] - (db[a - 2] if a >= 2 else -120))
        edge_out = float(seg_db[-2] - (db[b + 1] if b + 1 < len(db) else -120)) if len(seg_db) >= 2 else 0.0
        sel = (tf >= ta) & (tf < tb_) & vflag & np.isfinite(f0)
        sp = (f0[sel] / rest) if (rest and sel.sum() >= 3) else None
        st = dict(t=round(ta, 3), dur_ms=round((b - a) * 5.0, 1), gap_ms=round((a - segs[k - 1][1]) * 5.0, 1) if k else None,
                  rise_ms=rise, fall_ms=fall, edge_in_db_5ms=round(edge_in, 1), edge_out_db_5ms=round(edge_out, 1),
                  level_db=round(float(seg_db.max()), 1))
        if sp is not None and len(sp):
            st.update(speed_peak=round(float(sp.max()), 2), speed_min=round(float(sp.min()), 2), speed_med=round(float(np.median(sp)), 2),
                      speed_peak_pos=round(float(np.argmax(sp) / max(len(sp) - 1, 1)), 2),
                      pitch_slope=round(float(np.polyfit(np.arange(len(sp)), np.log2(sp), 1)[0] * (22050 / 110) / max(len(sp), 1) * len(sp)), 2))
        strokes.append(st)
    res["strokes"] = strokes
    res["rest_pitch_hz"] = rest
    def q(v):
        v = np.array([x for x in v if x is not None], float)
        return None if not v.size else dict(p10=round(float(np.percentile(v, 10)), 2), median=round(float(np.median(v)), 2), p90=round(float(np.percentile(v, 90)), 2), n=int(v.size))
    res["stroke_stats"] = dict(
        dur_ms=q([x["dur_ms"] for x in strokes]), gap_ms=q([x["gap_ms"] for x in strokes]),
        rise_ms=q([x["rise_ms"] for x in strokes]), fall_ms=q([x["fall_ms"] for x in strokes]),
        sharp_in_share=round(float(np.mean([x["edge_in_db_5ms"] >= 20 for x in strokes])), 2) if strokes else None,
        sharp_out_share=round(float(np.mean([x["edge_out_db_5ms"] >= 20 for x in strokes])), 2) if strokes else None,
        speed_peak=q([x.get("speed_peak") for x in strokes]), speed_min=q([x.get("speed_min") for x in strokes]),
        speed_range_oct=q([np.log2(x["speed_peak"] / x["speed_min"]) if x.get("speed_peak") and x.get("speed_min") else None for x in strokes]),
        peak_pos=q([x.get("speed_peak_pos") for x in strokes]),
        pitched_share=round(float(np.mean([x.get("speed_peak") is not None for x in strokes])), 2) if strokes else None)
    # (3) timbre of the scratch layer
    S = np.abs(librosa.stft(s.astype(np.float32), n_fft=2048, hop_length=512)) ** 2
    cen = librosa.feature.spectral_centroid(S=S, sr=SR)[0]
    lev = 10 * np.log10(S.sum(0) + 1e-12)
    loud = lev > np.percentile(lev, 50)
    roll = librosa.feature.spectral_rolloff(S=S, sr=SR, roll_percent=0.85)[0]
    rolllo = librosa.feature.spectral_rolloff(S=S, sr=SR, roll_percent=0.10)[0]
    flat = librosa.feature.spectral_flatness(S=S)[0]
    res["timbre"] = dict(centroid_hz=q(cen[loud]), rolloff85_hz=q(roll[loud]), rolloff10_hz=q(rolllo[loud]), flatness=q(flat[loud]),
                         voiced_share=round(float(np.mean(vflag)), 2))
    # (4) rhythm: stroke onsets on the 16th grid
    T16 = beat_s / 4
    ph = [((x["t"] + (t0 or 0) - down) / T16) for x in strokes]
    pos = [int(round(p)) % 16 for p in ph]
    dev = [(p - round(p)) * T16 * 1000 for p in ph]
    res["rhythm"] = dict(sixteenth_histogram=np.bincount(pos, minlength=16).tolist() if pos else None,
                         deviation_ms=q(dev), abs_deviation_ms=q([abs(d) for d in dev]),
                         on_8th_share=round(float(np.mean([p % 2 == 0 for p in pos])), 2) if pos else None,
                         on_beat_share=round(float(np.mean([p % 4 == 0 for p in pos])), 2) if pos else None,
                         swing_ms=round(float(np.median([d for p, d in zip(pos, dev) if p % 2 == 1]) - np.median([d for p, d in zip(pos, dev) if p % 2 == 0])), 1)
                         if any(p % 2 for p in pos) and any(p % 2 == 0 for p in pos) else None)
    bar = 4 * beat_s
    dens = {}
    for x in strokes:
        k = int(np.floor((x["t"] + (t0 or 0) - down) / bar)); dens[k] = dens.get(k, 0) + 1
    res["rhythm"]["strokes_per_bar"] = q(list(dens.values()))
    res["rhythm"]["strokes_per_beat"] = round(len(strokes) / max(1e-9, (len(s) / SR) / beat_s), 2)
    json.dump(res, open(out, "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in res.items() if k not in ("strokes", "loudness_windows")}, indent=1, default=float))


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], *(float(v) for v in a[3:7])) if len(a) > 3 else main(a[1], a[2])
