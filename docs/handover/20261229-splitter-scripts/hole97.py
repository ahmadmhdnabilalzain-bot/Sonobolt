"""Store 97, bars 24 and 65, beat 2.4: file against the untouched song, and what the build did there. Numbers only."""
import glob, json
import numpy as np
from scipy.signal import butter, sosfiltfilt, fftconvolve
from djai.lean import audio_io
S = "/tmp/claude-0/s/838170113327/scratchpad/liwa"; B = f"{S}/OUT20/97"; R = audio_io.SAMPLE_RATE
q = json.load(open(glob.glob(f"{B}/*_qa.json")[0])); kept = json.load(open(f"{B}/97_work/kept.json")); o = q["one_tempo"]
bar, b1, e = q["bar_s"], q["beat1_s"], q["entry_s"]; six = bar / 16; ratio = o["native_bpm"] / o["bpm"]
fin = audio_io.load(glob.glob(f"{B}/*.mp3")[0]).mean(axis=1); src = audio_io.load(f"{S}/IN/97.mp3").mean(axis=1)
st = {n: audio_io.load(glob.glob(f"{S}/STEMS/97/{n}.*")[0]).mean(axis=1) for n in ("drums", "bass", "melody", "vocals")}
low = butter(4, 150, "lowpass", fs=R, output="sos"); FL, SL = sosfiltfilt(low, fin), sosfiltfilt(low, src)
db = lambda x: int(round(10 * np.log10(np.mean(np.asarray(x, float) ** 2) + 1e-12)))
def locate(barno):                       # source second that the file bar (from 1) starts at, by correlating the whole bar
    a = int((b1 + (barno - 1) * bar) * R); seg = fin[a:a + int(bar * R)]
    guess = float(q["entry_source_s"]) + (barno - 9) * bar * ratio
    lo = max(int((guess - 3) * R), 0); hay = src[lo:int((guess + 3) * R) + len(seg)]
    num = fftconvolve(hay, seg[::-1], mode="valid"); c = np.concatenate([[0], np.cumsum(hay.astype(float) ** 2)])
    r = num / np.sqrt((c[len(seg):] - c[:-len(seg)]) * np.sum(seg ** 2) + 1e-9); i = int(np.argmax(r))
    return (lo + i) / R, float(r[i]), guess
W = 0.02
for barno in (23, 24, 25, 64, 65, 66):
    s0, r, guess = locate(barno); print(f"file bar {barno}: file {b1 + (barno - 1) * bar:.3f} s <- source {s0:.3f} s (match {r:.3f}; clock says {guess:.3f}, {1000 * (s0 - guess):+.0f} ms)")
    if barno in (24, 65):
        a = b1 + (barno - 1) * bar + 7 * six; sa = s0 + 7 * six * ratio
        for name, x, y in (("all   ", fin, src), ("<150Hz", FL, SL)):
            ts = np.arange(-6 * W, six + 6 * W, W)
            print(f"  {name} file  :", [db(x[int((a + t) * R):int((a + t + W) * R)]) for t in ts])
            print(f"  {name} source:", [db(y[int((sa + t) * R):int((sa + t + W) * R)]) for t in ts])
        print("  stems in that sixteenth, source (dBFS, <150 Hz):", {n: db(sosfiltfilt(low, x[int((sa - 0.2) * R):int((sa + six + 0.2) * R)])[int(0.2 * R):int((0.2 + six) * R)]) for n, x in st.items()})
        print(f"  whole sixteenth: file {db(FL[int(a * R):int((a + six) * R)])}, source {db(SL[int(sa * R):int((sa + six) * R)])} (low band); all-band file {db(fin[int(a * R):int((a + six) * R)])}, source {db(src[int(sa * R):int((sa + six) * R)])}")
print("steps for bars:", {k: v for k, v in kept["steps"].items() if k in ("23", "24", "25", "64", "65", "66", "all")})
print({k: o.get(k) for k in ("map_kept_from_beat", "half_beat_edits", "bar_shifts", "grid_moved_ms", "slide_followed_ms", "ratio", "quantised", "method", "max_speed_change_pct")})
print("pulse map:", (o.get("pulse") or {}).get("map"), "| hit_damage", o.get("hit_damage"), "| played keys:", [k for k in o if "cut" in k or "mend" in k or "seam" in k or "laid" in k or "tempo_two" in k])
print("-- the same sixteenth, the recording read where the clock puts it")
for barno in (24, 65):
    s0, r, guess = locate(barno); a = b1 + (barno - 1) * bar + 7 * six
    for name, base in (("by the audio", s0), ("by the clock", guess)):
        sa = base + 7 * six * ratio
        print(f"bar {barno} {name}: recording low band {db(SL[int(sa * R):int((sa + six) * R)])} dBFS | file {db(FL[int(a * R):int((a + six) * R)])}")
print("clock minus audio per bar (ms):", {b: round(1000 * (locate(b)[2] - locate(b)[0])) for b in (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)})
