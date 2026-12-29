"""The known case: store 102's doubled kick at file bar 10, with the old comparison started at the right bar. Numbers only."""
import glob, json
import numpy as np
from djai.lean import audio_io
from djai.lean.song_check import plain as p
S = "/tmp/claude-0/s/838170113327/scratchpad/liwa"; B = S + "/OUT18/102"
q = json.load(open(glob.glob(f"{B}/*_qa.json")[0])); kept = json.load(open(glob.glob(f"{B}/*_work/kept.json")[0]))
src = audio_io.load(f"{S}/IN/102.mp3").mean(axis=1); drums = audio_io.load(glob.glob(f"{S}/STEMS/102/drums.*")[0]).mean(axis=1)
mp3 = glob.glob(f"{B}/*.mp3")[0]; ours_ = p.decode(mp3, trimmed=True)
their = 240.0 / q["one_tempo"]["native_bpm"]; bar = q["bar_s"]
about = float(kept["beats"][0][0]) + (q["entry_bar"] - 2) * their
tries = [(k, p.compare_kicks(ours_, src, drums, entry_s=q["entry_s"], bar_s=bar, their_bar_s=their, about_s=about + k * their, intro_bars=8)) for k in range(-4, 7)]
print("match per start (bars from the first guess):", {k: round(x.like, 2) for k, x in tries})
k, r = max(tries, key=lambda t: t[1].like)
for n, l in ():
    pass
print(f"old comparison: {r.compared} hits, match {r.like:.2f}, blind {len(r.blind)}, missing {list(r.gone)}, weaker {list(r.weak)}, doubled {list(r.extra)}, weak low end {list(r.thin)}")
print("bpm", q["bpm"], "native", q["one_tempo"]["native_bpm"], "beat1", q["beat1_s"], "bar_s", round(bar, 5), "entry_s", round(q["entry_s"], 3), "entry_bar", q["entry_bar"])
ours, theirs = p.level(ours_), p.level(src); kicks, _ = p.low_hits(drums)
print("drum kicks found in the source:", len(kicks), "first at s", [round(float(x), 2) for x in kicks[:6]])
faint, _ = p.rises(theirs, p.GHOST); heard, _ = p.rises(ours, p.STRONG)
co, ct = (p.level(x, p.CLICK_HZ, 0.01) for x in (ours_, src)); struck, _ = p.rises(co, p.GHOST); fs, _ = p.rises(ct, p.GHOST)
for k in (0, 1, 2):
    here, there, long, like = r.walk[k]; st = bar / long
    print(f"file bar {9 + k}: file {here:.3f} s, source {there:.3f} s, source length/usual {long / their:.4f}, like {like:.2f}")
    print("   source drum kicks -> file s:", [round(float(here + (h - there) * st), 3) for h in kicks[(kicks >= there - p.EDGE_S) & (kicks < there + long - p.EDGE_S)]])
    inb = heard[(heard >= here - p.EDGE_S) & (heard < here + bar - p.EDGE_S)]
    print("   strong low rises in the file:", [round(float(h), 3) for h in inb])
    for h in inb:
        stroke = struck[np.abs(struck - h) <= p.NEAR_S]
        if p._none_near(faint, there + (h - here) / st) and any(p._none_near(fs, there + (a - here) / st) for a in stroke):
            print(f"   EXTRA at file {h:.3f} s (source {there + (h - here) / st:.3f} s); beat of the bar {1 + (h - here) / (bar / 4):.2f}")
print("-- the second hit in bar 10 (the 150 ms after each kick)")
rows = []
for n, (here, there, long, like) in enumerate(r.walk):
    st = bar / long
    for h in kicks[(kicks >= there - p.EDGE_S) & (kicks < there + long - p.EDGE_S)]:
        place = p._attack(ours, theirs, here + (h - there) * st, h); rows.append((9 + n, p._peak(ours, place), p._peak(theirs, h), place, h))
gain = float(np.median([g / max(w, 1e-9) for _, g, w, *_ in rows])); strokes = [(p._peak(co, a), p._peak(ct, h)) for *_, a, h in rows]
cg = float(np.median([g / max(w, 1e-9) for g, w in strokes]))
for (n, got, want, place, h), (g2, w2) in zip(rows, strokes):
    if n == 10:
        low, click = p._tail(ours, theirs, place, h, gain) / want, p._tail(co, ct, place, h, cg) / w2
        print(f"kick at file {place:.3f} s (source {h:.3f} s): tail over source, low {low:.2f}, click {click:.2f} (needs both over {p.SECOND}) -> {'DOUBLED' if low > p.SECOND and click > p.SECOND else 'no'}")
        a = int(44100 * place); seg = lambda x, t: round(float(10 * np.log10(np.mean(x[int(44100 * (t + 0.015)):int(44100 * (t + 0.15))] ** 2) + 1e-12)), 1)
        print(f"     full-band level 15-150 ms after: file {seg(ours_ if len(ours_) else src, place)} dB, untouched mix {seg(src, h)} dB, drum stem {seg(drums, h)} dB")
