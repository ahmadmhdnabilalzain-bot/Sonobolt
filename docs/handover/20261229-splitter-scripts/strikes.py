"""plain.strikes_in per bar for 111 (bars 9-16) and 113 (bars 9-12), with the strokes it finds. Numbers only."""
import sys, tempfile
import numpy as np
from djai.lean.song_check import sheet, plain, __main__ as cli
S = "/tmp/claude-0/s/838170113327/scratchpad/liwa"; got = {}
real = sheet._drums_play
def grab(drums, walk):
    got.update(drums=drums, walk=walk); return real(drums, walk)
sheet._drums_play = grab
for n, d, last in (("111", "ROUND24/111/build", 16), ("113", "OUT20/113", 12)):
    got.clear(); sys.argv = ["song_check", f"{S}/{d}", "--out", tempfile.mkdtemp(dir=S), "--no-tracker"]
    try: cli.main()
    except SystemExit: pass
    D, W = got["drums"], got["walk"]; yes = plain.strikes_in(D, [(t, t + l) for _, t, l, _ in W])
    lv = plain.level(D); hits, _ = plain.low_hits(D)
    pk = lambda h: 20 * np.log10(max(float(lv[int(max(h - 0.02, 0) / plain.HOP_S):int((h + 0.08) / plain.HOP_S) + 1].max()), 1e-9))
    usual = float(np.median([pk(h) for h in hits]))
    for k in range(last - 8):
        _, t, l, _ = W[k]; inside = hits[(hits >= t - plain.EDGE_S) & (hits < t + l - plain.EDGE_S)]
        rms = 10 * np.log10(np.mean(D[int(t * plain.RATE):int((t + l) * plain.RATE)] ** 2) + 1e-12)
        print(f"STRIKE {n} bar {9 + k}: {'yes' if yes.get(k) else 'no'} | strokes (beat, dB vs usual) {[(round(float((h - t) / l * 4) + 1, 1), int(round(pk(h) - usual))) for h in inside]} | drum part {rms:.0f} dBFS")
