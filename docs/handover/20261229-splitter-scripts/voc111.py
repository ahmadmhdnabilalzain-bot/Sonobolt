"""Store 111, song bars 1-20: what sounds on the vocal stem. Numbers only; no word of the song is printed."""
import glob, json
import numpy as np, librosa
S = "/tmp/claude-0/s/838170113327/scratchpad/liwa"; R = 22050; H = 512
q = json.load(open(glob.glob(f"{S}/OUT20/111/*_qa.json")[0])); bar = q["bar_s"]; t0 = 41.44 - 11.552 * bar
st = {n: librosa.load(glob.glob(f"{S}/STEMS/111/{n}.*")[0], sr=R, mono=True)[0] for n in ("vocals", "melody", "drums", "bass")}
words = json.load(open(glob.glob(f"{S}/OUT20/111/111_work/map/words_*.json")[0]))
v = st["vocals"]; db = lambda x: 10 * np.log10(np.mean(np.asarray(x, float) ** 2) + 1e-12)
f0, vflag, vprob = librosa.pyin(v[:int((t0 + 21 * bar) * R)], sr=R, fmin=70, fmax=800, frame_length=2048, hop_length=H)
rms = librosa.feature.rms(y=v, frame_length=2048, hop_length=H)[0]
M = {n: np.abs(librosa.stft(st[n][:int((t0 + 21 * bar) * R)], n_fft=2048, hop_length=H)) for n in ("vocals", "melody")}
sung = [db(v[int((t0 + k * bar) * R):int((t0 + (k + 1) * bar) * R)]) for k in range(12, 36)]; ref = float(np.median(sung))
act = 10 ** ((ref - 20) / 20)
print(f"song bar 1 starts {t0:.2f} s; sung bars (13-36) median level {ref:.1f} dBFS")
print("bar | src s | level vs sung dB | active % | pitched % of active | median Hz | notes held >=0.4 s | likeness to melody stem | words heard (mean p)")
for k in range(20):
    a, b = t0 + k * bar, t0 + (k + 1) * bar
    i, j = int(a * R / H), int(b * R / H)
    on = rms[i:j] > act; pit = vflag[i:j] & on
    st_ = 12 * np.log2(np.where(vflag[i:j], f0[i:j], np.nan) / 55)
    held = 0; run = 0; last = None
    for p, o in zip(st_, pit):
        if o and last is not None and abs(p - last) < 0.5: run += 1
        else:
            held += run >= int(0.4 * R / H); run = 0
        last = p if o else None
    held += run >= int(0.4 * R / H)
    A, B = M["vocals"][:, i:j][:, on[:M["vocals"][:, i:j].shape[1]]], M["melody"][:, i:j][:, on[:M["melody"][:, i:j].shape[1]]]
    like = float(np.median(np.sum(A * B, 0) / (np.linalg.norm(A, axis=0) * np.linalg.norm(B, axis=0) + 1e-9))) if A.shape[1] else float("nan")
    w = [x for x in words if a <= x["start"] < b]
    hz = np.nanmedian(np.where(pit, f0[i:j], np.nan)) if pit.any() else float("nan")
    print(f"{k + 1:3d} | {a:6.2f} | {db(v[int(a * R):int(b * R)]) - ref:+6.1f} | {100 * on.mean():3.0f} | {100 * pit.sum() / max(on.sum(), 1):3.0f} | {hz:4.0f} | {held} | {like:.2f} | {len(w)}" + (f" ({np.mean([x['p'] for x in w]):.2f})" if w else ""))
norm = lambda s: "".join(c for c in s if c.isalnum())
early = [norm(x["word"]) for x in words if x["start"] < 41.0]; later = {norm(x["word"]) for x in words if x["start"] >= 41.0}
print("words before 41 s:", len(early), "| distinct", len(set(early)), "| of them also heard later in the song", sum(w in later for w in set(early)), "| mean p early", round(float(np.mean([x["p"] for x in words if x["start"] < 41.0] or [0])), 2), "later", round(float(np.mean([x["p"] for x in words if x["start"] >= 41.0])), 2))
print("first heard words at s:", [round(x["start"], 2) for x in words[:14]])
