"""Private: a song by NUMBER through the customer's build; where the intro's and the song's low hits sit, bar by bar."""
import sys, json
from pathlib import Path
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt
from djai.lean import audio_io, groove_build, bar_mend
from djai.lean.one_tempo import attacks
S = Path("GRID_WORK"); n = sys.argv[1]
kept = {}
real = bar_mend.remake_mended
def mended(*a, **k):
    s = real(*a, **k); kept["song"] = s; return s
bar_mend.remake_mended = mended
out = S / "seam" / n; out.mkdir(parents=True, exist_ok=True)
rep = groove_build.build_song(S / "private" / n / "song.mp3", S / "private" / n / "new", out, listen=False, sections=False, deck=True)
song = kept["song"]
def bars(mono, rate, b0, bpm, count):
    low = sosfiltfilt(butter(4, 150, "low", fs=rate, output="sos"), mono).astype(np.float32)
    t, s = attacks(np.stack([low, low], 1), rate)
    t = t[s > np.median(s)]
    u = (t - b0) * bpm / 60
    d = (u - np.round(u)) * 60000 / bpm
    return [round(float(np.median(d[(u >= 4*i - .5) & (u < 4*i+3.5) & (np.abs(d) < 80)]))) if ((u >= 4*i - .5) & (u < 4*i+3.5) & (np.abs(d) < 80)).any() else None for i in range(count)]
print("status", rep.get("status"), rep.get("reason"), "bpm", song.bpm, "map", song.report["pulse"]["map"], "song beat0", round(song.beat0 / song.rate, 4))
print("remade song drums, bars 1-16 ms late:", bars(song.stems["drums"].mean(axis=1), song.rate, song.beat0 / song.rate, song.bpm, 16))
print("remade song mix,   bars 1-16 ms late:", bars(song.mix.mean(axis=1), song.rate, song.beat0 / song.rate, song.bpm, 16))
mp3 = sorted(out.glob("*.mp3"))[0]
x = audio_io.load(mp3).mean(axis=1)
print("mp3 bars 1-20 ms late (grid from 0.010 s):", bars(x, audio_io.SAMPLE_RATE, 0.010, song.bpm, 20))
g = rep.get("groove") or {}
print("entry", {k: rep.get(k) for k in ("entry_bar", "entry_s", "bar_s", "intro_from", "grid_moved_ms")})
for c in (rep.get("checks") or []):
    if c.get("name") in ("one_tempo", "grid_switch", "switch_timing", "grid_offset"):
        print(c.get("name"), c.get("value"), c.get("why"))
