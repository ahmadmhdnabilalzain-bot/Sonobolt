"""Which non-drum events could time a song against its written grid. Numbers only: no title or word is read out."""
import glob, json, sys
import numpy as np, librosa
S = "/tmp/claude-0/s/838170113327/scratchpad/liwa"; R = 22050; H = 64          # 2.9 ms frames
n, out = sys.argv[1], sys.argv[2]
q = json.load(open(glob.glob(f"{S}/{out}/{n}/*_qa.json")[0]))
bar, b1, bpm, native = q["bar_s"], q["beat1_s"], q["bpm"], q["one_tempo"]["native_bpm"]
beat = bar / 4; ratio = native / bpm                      # file seconds for one source second
load = lambda p: librosa.load(p, sr=R, mono=True)[0]
env = lambda x: librosa.onset.onset_strength(y=x, sr=R, hop_length=H, center=True)
fin = env(load(glob.glob(f"{S}/{out}/{n}/*.mp3")[0])); src = env(load(f"{S}/IN/{n}.mp3")); FR = R / H
# the map: source envelope on the file's tempo, then one offset per file bar (the song's own bars only)
ts = np.arange(int(len(src) * ratio)) / FR; warped = np.interp(ts / ratio, np.arange(len(src)) / FR, src)
z = lambda v: (v - v.mean()) / (np.linalg.norm(v - v.mean()) + 1e-9)
def best(k, lo, hi):                                      # warped frame = file frame - d
    a = int((b1 + k * bar) * FR); w = int(2 * bar * FR); f = z(fin[max(a - w // 4, 0):a - w // 4 + w]); a = max(a - w // 4, 0)
    r = [(float(f @ z(warped[a - d:a - d + len(f)])) if 0 <= a - d and a - d + len(f) <= len(warped) else -1, d) for d in range(lo, hi)]
    return max(r)
bars = int((len(fin) / FR - b1) / bar)
seed = [best(k, int(-60 * FR), int(60 * FR)) for k in (12, 24, 40, 56) if k < bars - 2]
d0 = max(seed)[1]
table = [(k,) + best(k, d0 - int(.25 * FR), d0 + int(.25 * FR)) for k in range(8, bars - 1)]
good = [(k, d / FR) for k, r, d in table if r > 0.35]
ks, ds = np.array([g[0] for g in good]), np.array([g[1] for g in good])
line = np.median(ds); keep = np.abs(ds - line) < 0.08; ks, ds = ks[keep], ds[keep]
print(f"{n}: {bpm} bpm (native {native}); song bars mapped {len(ks)} of {bars - 9}; offsets spread {1000 * (ds.max() - ds.min()):.0f} ms")
to_file = lambda t: t * ratio + np.interp((t * ratio + line - b1) / bar, ks, ds)
def peaks(x, gap, delta):
    e = env(x); p = librosa.onset.onset_detect(onset_envelope=e, sr=R, hop_length=H, units="frames", backtrack=False,
                                              delta=delta, wait=int(gap * FR), pre_max=10, post_max=10, pre_avg=40, post_avg=40)
    lv = librosa.feature.rms(y=x, frame_length=1024, hop_length=H)[0]; top = np.percentile(lv, 90)
    return np.array([i / FR for i in p if lv[min(i + 8, len(lv) - 1)] > 0.1 * top]), lv, top
stem = {s: load(glob.glob(f"{S}/STEMS/{n}/{s}.*")[0]) for s in ("bass", "melody", "vocals", "instrumental", "drums")}
src_of = {}
src_of["bass note starts"] = peaks(stem["bass"], 0.15, 0.07)[0]
src_of["plucked / melody starts"] = peaks(stem["melody"], 0.12, 0.07)[0]
p, lv, top = peaks(stem["vocals"], 0.12, 0.07)
quiet = lambda t: np.mean(lv[max(int((t - .25) * FR), 0):max(int((t - .03) * FR), 1)] < 0.08 * top) > 0.7
src_of["sung starts after a rest"] = np.array([t for t in p if quiet(t)])
src_of["all sung note starts"] = p
c = librosa.feature.chroma_cqt(y=stem["instrumental"], sr=R, hop_length=512); cf = R / 512; w = int(beat / ratio * cf)
nov = np.array([1 - float(z(c[:, i - w:i].mean(1)) @ z(c[:, i:i + w].mean(1))) if w <= i < c.shape[1] - w else 0 for i in range(c.shape[1])])
src_of["chord changes"] = np.array([i / cf for i in librosa.util.peak_pick(nov, pre_max=w, post_max=w, pre_avg=2 * w, post_avg=2 * w, delta=0.05, wait=w) if nov[i] > 0.2])
src_of["drum hits (for scale)"] = peaks(stem["drums"], 0.12, 0.07)[0]
rng = np.random.default_rng(0)
def row(t, grid):
    d = ((t - b1) + grid / 2) % grid - grid / 2
    ang = 2 * np.pi * d / grid; R_ = np.abs(np.mean(np.exp(1j * ang))); mid = np.angle(np.mean(np.exp(1j * ang))) / (2 * np.pi) * grid
    rel = ((d - mid) + grid / 2) % grid - grid / 2
    return mid, R_, np.median(np.abs(rel)), np.mean(np.abs(rel) < 0.03)
def half_width(t, grid):                                   # 95 % of the circular centre, by resampling
    m = [row(rng.choice(t, len(t)), grid)[0] for _ in range(300)]; c0 = row(t, grid)[0]
    return np.percentile(np.abs((np.array(m) - c0 + grid / 2) % grid - grid / 2), 95)
start = b1 + 8 * bar; end = b1 + (bars - 1) * bar
for name, t in src_of.items():
    f = to_file(t) if len(t) else t; f = f[(f >= start) & (f < end)] if len(f) else f
    blocks = [f[(f >= start + i * 16 * bar) & (f < start + (i + 1) * 16 * bar)] for i in range(int(np.ceil((end - start) / (16 * bar))))]
    blocks = [b for b in blocks if len(b)]
    print(f"\n{name}: {len(f)} events, per 16 bars {[len(b) for b in blocks]}")
    for gname, grid, chance in (("beat", beat, 60 / (beat * 1000)), ("8th", beat / 2, 60 / (beat * 500)), ("16th", beat / 4, 60 / (beat * 250))):
        if len(f) < 8: continue
        mid, R_, mad, hit = row(f, grid)
        cells = [f"{1000 * row(b, grid)[0]:+.0f}±{1000 * half_width(b, grid):.0f}" if len(b) >= 8 else "-" for b in blocks]
        print(f"  {gname:4s}: centre {1000 * mid:+.0f} ms, R {R_:.2f}, median spread {1000 * mad:.0f} ms, within ±30 ms {100 * hit:.0f} % (chance {100 * chance:.0f}) | 16-bar blocks {cells}")
print("\n-- check of the map --")
print("per-bar match r: median", round(float(np.median([r for k, r, d in table])), 2), "| offset", round(float(line), 3), "s")
ft = peaks(load(glob.glob(f"{S}/{out}/{n}/*.mp3")[0]), 0.12, 0.07)[0]; ft = ft[(ft >= start) & (ft < end)]
for name in ("drum hits (for scale)", "bass note starts", "plucked / melody starts"):
    m = to_file(src_of[name]); m = m[(m >= start) & (m < end)]
    d = np.array([ft[np.argmin(np.abs(ft - t))] - t for t in m]); c = d[np.abs(d) < 0.06]
    print(f"  {name}: {100 * len(c) / max(len(m), 1):.0f} % of mapped events have a finished-file onset within 60 ms; median difference {1000 * np.median(c):+.0f} ms")
pos = lambda t: np.round(((t - b1) % beat) / (beat / 4)).astype(int) % 4
for name, t in (("finished file, all onsets", ft), ("mapped drum hits", to_file(src_of["drum hits (for scale)"]))):
    t = t[(t >= start) & (t < end)]; d = ((t - b1) + beat / 8) % (beat / 4) - beat / 8
    print(f"  {name}: share on each 16th of the beat (beat, e, and, a) {[round(float(np.mean(pos(t) == i)), 2) for i in range(4)]}; centre on 16ths {1000 * np.median(d):+.0f} ms")
print("\n-- table --")
for name in ("bass note starts", "plucked / melody starts"):
    f = to_file(src_of[name]); f = f[(f >= start) & (f < end)]; g = beat / 4
    cells = []
    for i in range(int(np.ceil((end - start) / (16 * bar)))):
        b = f[(f >= start + i * 16 * bar) & (f < start + (i + 1) * 16 * bar)]
        if not len(b): continue
        m, R_, _, _ = row(b, g)
        cells.append(f"b{9 + 16 * i}: n={len(b)} R={R_:.2f} {1000 * m:+.0f}" + (f"±{1000 * half_width(b, g):.0f}" if len(b) >= 8 else ""))
    print(f"  {name}: " + " | ".join(cells))
