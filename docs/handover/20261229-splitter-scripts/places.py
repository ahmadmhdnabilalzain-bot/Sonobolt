"""Every place low_sixteenths names on 111 and 113, with what the song's own drum stem does there. Numbers only."""
import glob, re, sys, tempfile
import numpy as np
from djai.lean import audio_io, bar_mend
from djai.lean.song_check import sheet, plain, __main__ as cli
S = "/tmp/claude-0/s/838170113327/scratchpad/liwa"
sheet.NAMED = 999
kept = {}
real = sheet._low_sixteenths
def grab(report, source, file, walk):
    line = real(report, source, file, walk); kept.update(walk=walk, says=line.says, report=report); return line
sheet._low_sixteenths = grab
for n, d in (("111", "ROUND20/111/build"), ("113", "OUT20/113")):
    sys.argv = ["song_check", f"{S}/{d}", "--out", tempfile.mkdtemp(dir=S), "--no-tracker"]
    try: cli.main()
    except SystemExit: pass
    walk, says = kept["walk"], kept["says"]
    drums = audio_io.load(glob.glob(f"{S}/STEMS/{n}/drums.*")[0]).mean(axis=1); R = audio_io.SAMPLE_RATE
    lev = plain.level(drums); hits, _ = plain.low_hits(drums)
    peak = lambda t: 20 * np.log10(max(float(lev[int(max(t - 0.02, 0) / plain.HOP_S):int((t + 0.08) / plain.HOP_S) + 1].max()), 1e-9))
    usual = float(np.median([peak(h) for h in hits]))
    head = says.split(". Beat 2.3")[0]
    clear = head.split("; ")[0] if "clearly" in head.split("; ")[0] else ""
    named = re.findall(r"bar (\d+) beat (\d)\.(\d) ([+-]\d+) dB \((-?\d+), the song (-?\d+)\)( laid)?", clear)
    laid = sheet._laid_bars(kept["report"])
    print(f"== {n}: clearly off: {len(named)}; in intro bars 1-8: {sum(int(x[0]) <= 8 for x in named)}; in laid bars: {sum(bool(x[6]) for x in named)}; laid bars after entry: {bar_mend.bar_names(sorted(b for b in laid if b > 8))}")
    print("bar | place: file-over-song dB | drum stem there (dB under its usual kick) | drum hits in that bar")
    rows = {}
    for b, beat, q, over, f, song, _ in named:
        here, there, long, like = walk[int(b) - 9]
        place = (int(beat) - 1) * 4 + int(q) - 1; t = there + place * long / 16
        inbar = hits[(hits >= there - 0.03) & (hits < there + long - 0.03)]
        rows.setdefault(int(b), []).append(f"{beat}.{q} {over} (drums {peak(t) - usual:+.0f})")
        rows[int(b)] and None
    for b, r in rows.items():
        here, there, long, like = walk[b - 9]
        inbar = hits[(hits >= there - 0.03) & (hits < there + long - 0.03)]
        strong = sum(peak(h) - usual > -12 for h in inbar)
        print(f"{b:3d} | {'; '.join(r)} | {len(inbar)} hits, {strong} within 12 dB of usual")
    print("usual kick of the drum stem:", round(usual), "dB; bars 9-24 drum hits per bar:", [int(((hits >= walk[k][1] - 0.03) & (hits < walk[k][1] + walk[k][2] - 0.03)).sum()) for k in range(16)])
