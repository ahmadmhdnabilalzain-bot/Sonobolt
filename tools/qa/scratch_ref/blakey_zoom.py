import json, numpy as np, librosa, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
F = "/home/user/research/scratching/reference/dj_blakey_90s_16_songs.mp3"; W = "/home/user/research/scratching/reference/work/"
rows = json.load(open(W + "blakey_transitions.json"))
y, sr = librosa.load(F, sr=22050, mono=True)
for sheet in range(0, len(rows), 4):
    rs = rows[sheet:sheet + 4]
    fig, axs = plt.subplots(len(rs), 1, figsize=(16, 3.3 * len(rs)))
    for ax, r in zip(np.atleast_1d(axs), rs):
        e = r["entry"]; a0 = max(0, e - 5.0); seg = y[int(a0 * sr):int((e + 2.5) * sr)]
        ax.specgram(seg, NFFT=1024, Fs=sr, noverlap=960, cmap="magma", vmin=-100, xextent=(a0 - e, a0 - e + len(seg) / sr))
        ax.set_ylim(0, 3500)
        beat = 60 / 99.4
        for k in range(-8, 5): ax.axvline(k * beat, color="cyan", lw=0.4, alpha=0.6)
        ax.axvline(0, color="white", lw=1.2)
        ax.set_title(f"cand {r['cand']}  (x = seconds from the onset at {e}; cyan = beats at 99.4 BPM)", fontsize=9)
    fig.tight_layout(); fig.savefig(W + f"blakey_zoom_{sheet // 4}.png", dpi=62); plt.close(fig)
