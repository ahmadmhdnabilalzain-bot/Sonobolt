"""Where the bar line of a finished groove file is: half a bar inserted, or beat 1 on the wrong half or beat (DJAI-523).

    PYTHONPATH=src python tools/qa/bar_proof.py BUILD_DIR [BUILD_DIR ...] [--stems DIR] [--split] [--no-tracker]

``BUILD_DIR`` holds the MP3 and ``<NN>_qa.json`` of ``groove_build.build_song``. ``--stems`` reads ``DIR/<NN>/*.flac``
(bass, drums, melody, vocals of the ORIGINAL song) and lines them up with the file by correlation; without it, harmony and
drums are split from the file itself and there is no voice. ``--split`` does that even when stems are given. With stems,
only the part that follows the original is judged: an intro built from looped bars is left out and the line says from which
second; run ``--split`` as well to cover it. One line per file, numbers only, no titles, two answers on the file's own grid
(beat 1 at ``beat1_s``, one beat every 60 / bpm):

INSERTED no / yes at X s / not settled. At every split point, each 2-bar window before it looks for its best repeat after
it, at a lag of 4n beats and of 4n+2. ``margin`` is the median of (4n minus 4n+2) over the windows that repeat at all; it
turns negative across 2 extra beats.

HALF ok / off / not settled. Independent kinds of evidence vote for beat 1 or beat 3:
  chords   beat-to-beat chroma changes by beat of the bar; changes on beat 4 count as a pushed beat 1 (on 2, a pushed 3)
           when the beat they push to has changes of its own. Otherwise a lead on 2 or 4 is "off by one beat".
  phrases  where sung phrases start after a pause (vocal stem); from 1 beat before a line to 1 beat after counts for it.
           Phrase ENDS are not used: they have no fixed place in the bar.
  arrangement  drums entering or stopping, changes of the drum pattern, long high hits (crashes), on beat 1 or beat 3.
  tracker  beat_this' downbeats in the file (``--no-tracker`` leaves it out).
ok needs two kinds for beat 1 and none for beat 3; off needs the reverse.

``--beat`` (needs ``--stems``) asks another question instead, BEAT ok / half off / not settled: do the grid's lines sit on
the beats or half a beat off them? Every bar is cut into 8 eighths (slots 0 to 7, the lines are 0 2 4 6) and counted: kick
(40-110 Hz), snare or clap (1.5-5 kHz), hats (7-10 kHz, open above ``OPEN_S``), bass notes, chord changes, where phrases
start and where drums or melody enter or stop. Snare on 2 and 4 (slots 2 and 6), chord changes, phrase and section starts
and bass notes vote "on the line" or "half a beat off"; two kinds must agree and no snare, chord or section vote may
contradict. The kick is shown, not counted: it is what is in doubt. ``--detail`` adds the counts per 8 bars. Hats on
eighths cannot tell the two apart, and a song whose clap really sits between the beats reads as half off.

``--shift`` (needs ``--stems``) looks for a jump of whole beats that the half-bar test cannot see. On the ORIGINAL drum
stem, on one grid at the song's own tempo, each 4-bar block's kick and snare accents per eighth are matched against those
of the first half, rotated by 0, 1, 2 or 3 beats: SHIFT none / +N beat(s) between X and Y s / not settled, in seconds of
the original. A block speaks when one rotation is clearly its best; blocks that match no rotation are a changed pattern, and "none"
needs speaking blocks up to both ends of the song.
A song whose tempo moves, whose drum pattern changes, or repeats every beat or two, is not settled; a jump and back within
a few blocks, or two jumps, reads not settled too.

Limits: every threshold below is a heuristic read on synthetic songs and a few real ones, not a probability, and there is no
real song with a known fault among them. A song without drums (or a silent drum or harmony stem) is not settled on both;
harmony that does not change leaves INSERTED not settled. Only 2 extra beats are looked for: 1 or 3 extra beats are not tested.
Two insertions a few bars apart that cancel can be missed, and a half bar in the first or last 4 bars has no far side to compare with. Nobody listens, and this is not rekordbox.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

SR, HOP, DRUM_HOP = 22050, 512, 256
WINDOW, EDGE = 8, 16                # beats in a compared window; a split leaves at least 4 bars on each side
MARGIN = 0.10                       # heuristic: clean songs measured 0.29 (drums) and 0.51 (chroma) at the smallest split
REPEAT, REPEATS = 0.5, 4            # heuristic: likeness that counts as a repeat, and how many a split needs
LEAD = 0.65                         # heuristic: the leading beat's share against the next one that names it
BLOCK, BLOCK_CHANGES = 32, 4        # 8 bars, and the chord changes a block needs before it says anything
MIN_CHANGE = 0.05                   # heuristic: 90th percentile of beat-to-beat chroma distance below this is one chord
SAME_S = 0.1                        # an offset this near the song's own is the song running on
DRUM_BANDS = {"kick": (40, 110), "snare": (1500, 5000), "hat": (7000, 10000)}
BASS_BAND = (40, 300)
OPEN_S = 0.12                       # heuristic: a hat still ringing after this long is open
SLOT_SURE = 0.35                    # an attack this near a slot, in eighths, is counted in it
MIN_HITS_SLOT = 16                  # fewer attacks, changes or starts than this say little (starts: MIN_EVENTS)
SHIFT_BLOCK = 16                    # beats in a compared block
SHIFT_MATCH, SHIFT_MARGIN = 0.6, 0.15   # heuristic: correlation that is the same pattern, and by how much one rotation wins
SHIFT_HITS, SHIFT_SIDE, SHIFT_AGREE, SHIFT_SAME = 12, 3, 0.9, 0.6   # hits a block needs; blocks a side needs; shares
SHIFT_ON_GRID = 0.6                 # share of a block's attacks near the grid's eighths; below, the grid does not hold there
SILENT = 1e-4                       # a stem this quiet (RMS) holds nothing
PUSH = 0.5                          # a beat takes the changes just before it if it has this share of them itself
STEPS = 8                           # envelope steps per beat for voice and crashes
MIN_PHRASES, MIN_EVENTS, MIN_DOWNBEATS = 6, 4, 8
JUMP_DB, CRASH_DB = 6.0, 9.0        # heuristic: a drum entry or stop, a crash against the bar before it
MIN_DRUM_DB = -30.0                 # heuristic: drums this far under the whole file count as no drums


def _unit(x):
    return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)


def _rms(y):
    return float(np.sqrt(np.mean(np.square(y)) + 1e-20))


def features(harm, drums, bass, bpm: float, beat1_s: float, n: int, at=lambda t: t, sr: int = SR) -> dict:
    """Per beat of the file's grid: chroma, drum pattern (8 steps), low-band attack. ``at`` maps file time to audio time."""
    import librosa

    per = 60.0 / bpm
    edges = np.array([at(beat1_s + i * per / 8) for i in range(8 * n + 1)])
    chroma = librosa.feature.chroma_cqt(y=harm, sr=sr, hop_length=HOP)

    def attacks(y):
        mel = librosa.power_to_db(librosa.feature.melspectrogram(y=y, sr=sr, hop_length=DRUM_HOP, n_mels=64), ref=np.max)
        return np.maximum(np.diff(mel, axis=1, prepend=mel[:, :1]), 0)

    def near(env, t, reach=4):
        c = int(t * sr / DRUM_HOP)
        part = env[:, max(c - reach, 0):max(c + reach + 1, 0)]
        return part.max(1) if part.shape[1] else np.zeros(len(env))

    on = attacks(drums)
    bands = np.stack([on[:8].mean(0), on[8:36].mean(0), on[36:].mean(0)])
    low = bands[:1] + attacks(bass)[:8].mean(0)[:bands.shape[1]]
    c, d, k = [], [], []
    for i in range(n):
        a, b = (max(int(edges[8 * j] * sr / HOP), 0) for j in (i, i + 1))
        c.append(chroma[:, a:max(b, a + 1)].mean(1) if a < chroma.shape[1] else np.zeros(12))
        d.append(np.concatenate([near(bands, edges[8 * i + s]) for s in range(8)]))
        k.append(float(near(low, edges[8 * i])[0]))
    return {"chroma": np.array(c), "drums": np.array(d), "low": np.array(k)}


def split_margins(x) -> dict[int, float]:
    """``{split beat: median of (best repeat at 4n minus at 4n+2)}`` over the windows before it that repeat after it."""
    x = _unit(x - x.mean(0))
    sim, n = x @ x.T, len(x)
    starts = range(n - WINDOW + 1)
    win = np.array([[np.mean(np.diagonal(sim[i:i + WINDOW, j:j + WINDOW])) for j in starts] for i in starts])
    out = {}
    for s in range(EDGE, n - EDGE + 1, 2):
        before = np.arange(0, s - WINDOW + 1, 4)
        best = [win[np.ix_(before, np.arange(s + (phase - s) % 4, n - WINDOW + 1, 4))].max(1) for phase in (0, 2)]
        real = np.maximum(*best) >= REPEAT      # a window with no repeat on the far side says nothing
        if real.sum() >= REPEATS:
            out[s] = float(np.median((best[0] - best[1])[real]))
    return out


def repeat_shares(x, gain: float = 0.03) -> tuple[float, float]:
    """Shares of 2-bar windows whose best repeat anywhere is clearly at 4n, and clearly at 4n+2."""
    x = _unit(x - x.mean(0))
    sim, n = x @ x.T, len(x)
    wins = [0, 0]
    starts = range(0, n - WINDOW + 1, 4)
    for i in starts:
        best = [-9.0, -9.0]
        for j in range(i % 2, n - WINDOW + 1, 2):
            if abs(j - i) >= WINDOW:
                phase = (j - i) % 4 // 2
                best[phase] = max(best[phase], float(np.mean(np.diagonal(sim[i:i + WINDOW, j:j + WINDOW]))))
        wins[0] += best[0] > best[1] + gain
        wins[1] += best[1] > best[0] + gain
    return wins[0] / max(len(starts), 1), wins[1] / max(len(starts), 1)


def changes(chroma) -> tuple[np.ndarray, float]:
    """Beats that are chord changes (top quarter of beat-to-beat chroma distance), and how strong changes get."""
    u = _unit(chroma)
    nov = np.r_[0.0, 1 - np.sum(u[1:] * u[:-1], 1)]
    strength = float(np.quantile(nov, 0.9))
    return (nov > max(float(np.quantile(nov, 0.75)), MIN_CHANGE)), strength


def envelope(y, bpm: float, beat1_s: float, n: int, at=lambda t: t, sr: int = SR) -> np.ndarray:
    """RMS of every eighth of a beat of the file's grid, ``STEPS`` to a beat."""
    edges = [max(int(at(beat1_s + i * 60.0 / bpm / STEPS) * sr), 0) for i in range(STEPS * n + 1)]
    return np.array([_rms(y[a:b]) if len(y[a:b]) else 1e-10 for a, b in zip(edges, edges[1:])])


def _db(x):
    return 20 * np.log10(np.asarray(x) + 1e-10)


def phrase_starts(voice) -> list[float]:
    """Beats of the bar (0 to 4) where singing starts after a beat or more of pause."""
    level = _db(voice)
    on = level > max(float(np.quantile(level, 0.95)) - 20, _db(SILENT))
    return [(i / STEPS) % 4 for i in range(STEPS, len(on) - STEPS)
            if on[i] and not on[i - STEPS:i].any() and on[i:i + STEPS].mean() > 0.6]


def _peaks(score, floor: float) -> list[int]:
    return [i for i, v in enumerate(score) if v > floor and v == max(score[max(i - 3, 0):i + 4])]


def arrangement(drums, high, pattern) -> list[int]:
    """Beats of the bar (0 to 3) of drum entries and stops, pattern changes and crashes."""
    n = len(pattern)
    level = _db(np.sqrt(np.mean(np.square(drums).reshape(n, STEPS), 1)))
    level = np.maximum(level, level.max() - 40)
    jump = [abs(level[i:i + 4].mean() - level[i - 4:i].mean()) if 4 <= i <= n - 4 else 0.0 for i in range(n)]
    change = np.array([np.linalg.norm(pattern[i:i + 8].mean(0) - pattern[i - 8:i].mean(0)) if 8 <= i <= n - 8 else 0.0
                       for i in range(n)])
    top = _db(high)
    top = np.maximum(top, top.max() - 50)
    crash = [np.percentile(top[i * STEPS + STEPS // 2:(i + 2) * STEPS], 10) - top[(i - 4) * STEPS:i * STEPS].mean()
             if 4 <= i <= n - 2 else 0.0 for i in range(n)]
    found = _peaks(jump, JUMP_DB) + _peaks(list(change), float(change.mean() + 2 * change.std()) + 1e-6)
    return [i % 4 for i in found + _peaks(crash, CRASH_DB)]


def _vote(one: int, three: int, least: int) -> str | None:
    """"1", "3" or no vote."""
    if one + three < least:
        return None
    return "1" if one >= LEAD * (one + three) else "3" if three >= LEAD * (one + three) else None


def chord_vote(count, blocks) -> tuple[str | None, int | None]:
    """``(vote, beats off by)`` from chord changes on beats 1 to 4; ``blocks`` are (beat, on 1, on 3) per 8 bars."""
    push4, push2 = count[0] >= PUSH * count[3], count[2] >= PUSH * count[1]
    one, three = count[0] + (count[3] if push4 else 0), count[2] + (count[1] if push2 else 0)
    for beat, pushed, off in ((1, push2, 1), (3, push4, -1)):
        others = [c for k, c in enumerate(count) if k != beat]
        if not pushed and count[beat] >= LEAD * (count[beat] + max(others)) and count[beat] >= 2 * BLOCK_CHANGES:
            return None, off
    vote = _vote(one, three, 2 * BLOCK_CHANGES)
    if vote:        # 16 bars in a row for the other half: not the whole song
        against = [s for s, c1, c3 in blocks if (c3 > c1 if vote == "1" else c1 > c3)]
        if any(b - a == BLOCK for a, b in zip(against, against[1:])):
            return None, None
    return vote, None


def judge(f: dict, bpm: float, beat1_s: float, drum_db: float, downbeats=None) -> dict:
    """Both answers and every number behind them. ``f``: ``features`` plus optional ``voice``, ``drum_env``, ``high``."""
    n, per = len(f["chroma"]), 60.0 / bpm
    at = lambda beat: round(beat1_s + beat * per, 1)
    hit, strength = changes(f["chroma"])
    count = [int(hit[k::4].sum()) for k in range(4)]
    low = [float(f["low"][k::4].mean()) for k in range(4)]
    m = {"beats": n, "changes": count, "drum_db": drum_db, "low_on_1": low[0] / (low[0] + low[2] + 1e-9),
         "inserted": "not settled", "inserted_s": None, "half": "not settled", "off_by": None, "why": "", "votes": {}}
    if n < 2 * EDGE + WINDOW:
        return m | {"why": "too short"}
    margins = {}
    for name, x in (("chroma", f["chroma"]), ("drums", f["drums"])):
        pairs = split_margins(x)
        split = min(pairs, key=pairs.get, default=0)
        margins[name] = (pairs.get(split, 0.0), split)
        m[f"margin_{name}"], m[f"margin_{name}_s"] = margins[name][0], at(split)
        m[f"repeats_{name}"] = repeat_shares(x)
    if drum_db < MIN_DRUM_DB:
        return m | {"why": "no drums"}

    harmony = strength >= MIN_CHANGE and sum(count) >= 2 * BLOCK_CHANGES
    worst, split = min(margins.values())
    if harmony and worst < -MARGIN and max(v for v, _ in margins.values()) <= MARGIN:
        m |= {"inserted": "yes", "inserted_s": at(split)}
    elif harmony and margins["chroma"][0] > MARGIN and worst >= -MARGIN:
        m["inserted"] = "no"

    blocks = [(s, int(hit[s:s + BLOCK:4].sum()), int(hit[s + 2:s + BLOCK:4].sum())) for s in range(0, n, BLOCK)]
    blocks = [b for b in blocks if b[1] + b[2] >= BLOCK_CHANGES]
    votes, numbers, off_by = {}, {}, None
    if harmony:
        votes["chords"], off_by = chord_vote(count, blocks)
    if "voice" in f:
        pos = phrase_starts(f["voice"])
        one = sum((p + 1) % 4 < 2 for p in pos)
        votes["phrases"], numbers["phrases"] = _vote(one, len(pos) - one, MIN_PHRASES), (one, len(pos) - one)
    if "high" in f:
        beats = arrangement(f["drum_env"], f["high"], _unit(f["drums"]))
        numbers["arrangement"] = (beats.count(0), beats.count(2))
        votes["arrangement"] = _vote(*numbers["arrangement"], MIN_EVENTS)
    if downbeats is not None:
        place = np.round((np.asarray(downbeats) - beat1_s) / per).astype(int)
        place = place[(place >= 0) & (place < n)] % 4
        numbers["tracker"] = (int((place == 0).sum()), int((place == 2).sum()))
        votes["tracker"] = _vote(*numbers["tracker"], MIN_DOWNBEATS)
    m |= {"votes": votes, "numbers": numbers}
    ones, threes = (sum(v == side for v in votes.values()) for side in "13")
    if off_by is not None:
        if ones < 2:
            m |= {"half": "off", "off_by": off_by}
    elif ones >= 2 and not threes:
        m["half"] = "ok"
    elif threes >= 2 and not ones:
        m |= {"half": "off", "off_by": 2}
    return m


def line(name: str, bpm: float, m: dict, source: str) -> str:
    inserted = m["inserted"] + (f" at {m['inserted_s']:g} s" if m["inserted"] == "yes" else "")
    half = m["half"] + (f" by {m['off_by']} beats" if m["half"] == "off" else "")
    votes = ", ".join(f"{k} {v or '-'}" + (" {}/{}".format(*m["numbers"][k]) if k in m.get("numbers", {}) else "")
                      for k, v in m["votes"].items())
    text = (f"{name} INSERTED {inserted} | HALF {half}" + (f" ({m['why']})" if m["why"] else "")
            + f" | votes: {votes or 'none'} | {bpm:g} BPM, {m['beats']} beats, {source}, chord changes on beat 1-4 {m['changes']}")
    for k in ("chroma", "drums"):
        if f"margin_{k}" in m:
            a, b = m[f"repeats_{k}"]
            text += (f", {k} repeats 4n {a:.0%} / 4n+2 {b:.0%}, smallest split margin {m[f'margin_{k}']:+.2f}"
                     f" at {m[f'margin_{k}_s']:g} s")
    return text + f", low band 1 against 3 {m['low_on_1']:.0%}, drums {m['drum_db']:+.0f} dB"


def band_attacks(y, lo: float, hi: float, sr: int = SR) -> np.ndarray:
    """``(start s, strength, length s)`` of every clear attack in one band."""
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    from scipy.signal import butter, find_peaks, sosfiltfilt

    z = np.abs(sosfiltfilt(butter(4, [lo, hi], "bandpass", fs=sr, output="sos"), np.asarray(y, float)))
    hold = int(sr * 0.012)
    env = uniform_filter1d(maximum_filter1d(z, hold), int(sr * 0.005))
    if not len(env) or env.max() < SILENT:
        return np.zeros((0, 3))
    peaks, _ = find_peaks(env, height=0.25 * np.percentile(env, 99.5), distance=int(sr * 0.1))
    out = []
    for p in peaks:
        a = max(p - int(sr * 0.08), 0)
        part = env[a:p + 1]
        base = part.min()
        below = np.flatnonzero(part < base + 0.2 * (env[p] - base))
        if env[p] - base >= 0.5 * env[p] and len(below):
            after = np.flatnonzero(env[p:p + int(sr * 0.5)] < base + 0.3 * (env[p] - base))
            out.append(((a + below[-1] + hold // 2) / sr, env[p] - base, (after[0] if len(after) else int(sr * 0.5)) / sr))
    return np.array(out).reshape(-1, 3)


def slots(times, bpm: float, beat1_s: float, lo_s: float = 0.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(slot 0 to 7, bar, which times count)``: the eighth of the bar each time sits on."""
    pos = (np.asarray(times, float) - beat1_s) * bpm / 30
    near = np.round(pos).astype(int)
    keep = (np.abs(pos - near) <= SLOT_SURE) & (near >= 0) & (np.asarray(times, float) >= lo_s)
    return near % 8, near // 8, keep


def chord_times(chroma, bpm: float, beat1_s: float) -> np.ndarray:
    """Times of the chord changes, to the eighth: ``chroma`` is one row per eighth of the grid."""
    u = _unit(np.asarray(chroma, float))
    nov = np.zeros(len(u))
    for i in range(2, len(u) - 1):
        a, b = u[i - 2:i].sum(0), u[i:i + 2].sum(0)
        nov[i] = 1 - a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)
    floor = max(float(np.quantile(nov, 0.85)), MIN_CHANGE)
    return np.array([beat1_s + i * 30 / bpm for i in _peaks(list(nov), floor)])


def level_steps(y, bpm: float, beat1_s: float, n8: int, lo_s: float = 0.0, sr: int = SR) -> np.ndarray:
    """Times where a stem enters or stops: the power of the bar after an eighth is ``JUMP_DB`` from the bar before."""
    per = 30 / bpm
    power = np.array([_rms(y[max(int((beat1_s + i * per) * sr), 0):max(int((beat1_s + (i + 1) * per) * sr), 1)]) ** 2
                      for i in range(n8)])
    floor = power.max() * 1e-4
    lo = max(int(np.ceil((lo_s - beat1_s) / per)), 0) + 8
    score = [abs(10 * np.log10((power[i:i + 8].mean() + floor) / (power[i - 8:i].mean() + floor)))
             if lo <= i <= n8 - 8 else 0.0 for i in range(n8)]
    return np.array([beat1_s + i * per for i in _peaks(score, JUMP_DB)])


def _on_off(on: float, off: float, total: float, least: float) -> str | None:
    """"on", "off" (half a beat) or no vote."""
    if total < least or on + off <= 0:
        return None
    return "on" if on >= LEAD * (on + off) else "off" if off >= LEAD * (on + off) else None


def judge_beat(events: dict, bpm: float, beat1_s: float, lo_s: float = 0.0) -> dict:
    """``events``: ``kick snare hat bass`` as ``band_attacks``; ``chords phrases sections`` as times, all in file time."""
    m = {"slots": {}, "blocks": {}, "votes": {}}
    for name, ev in events.items():
        ev = np.asarray(ev, float)
        t = ev[:, 0] if ev.ndim == 2 else ev
        slot, bar, keep = slots(t, bpm, beat1_s, lo_s)
        weight = ev[:, 1] if ev.ndim == 2 else np.ones(len(t))
        m["slots"][name] = {"count": np.bincount(slot[keep], minlength=8), "strength": np.bincount(slot[keep], weight[keep], 8),
                            "off_grid": int((~keep & (t >= lo_s)).sum())}
        m["blocks"][name] = {int(b): np.bincount(slot[keep & (bar // 8 == b)], minlength=8) for b in np.unique(bar[keep] // 8)}
        if name == "hat" and ev.ndim == 2:
            m["open_hats"] = np.bincount(slot[keep & (ev[:, 2] > OPEN_S)], minlength=8)
    for name in ("snare", "chords", "phrases", "sections", "bass"):
        if name not in m["slots"]:
            continue
        v = m["slots"][name]["strength" if name in ("snare", "bass") else "count"]
        total = int(m["slots"][name]["count"].sum())
        if name == "snare":     # backbeat: 2 and 4 on the line, against the same pair half a beat early or late
            on, off = v[2] + v[6], max(v[3] + v[7], v[1] + v[5])
        else:
            on, off = v[0::2].sum(), v[1::2].sum()
        m["votes"][name] = _on_off(on, off, total, MIN_EVENTS if name in ("phrases", "sections") else MIN_HITS_SLOT)
    votes = m["votes"]
    ons, offs = (sum(v == side for v in votes.values()) for side in ("on", "off"))
    hard = [votes.get(k) for k in ("snare", "chords", "sections")]
    m["beat"] = ("ok" if ons >= 2 and "off" not in hard else "half off" if offs >= 2 and "on" not in hard else "not settled")
    return m


def beat_line(name: str, bpm: float, m: dict, source: str, detail: bool = False) -> str:
    fmt = lambda v: "[" + " ".join(str(int(x)) for x in v) + "]"
    share = lambda v: "[" + " ".join(f"{x:.0f}" for x in 100 * v / max(v.sum(), 1e-9)) + "]"
    out = [f"{name} BEAT {m['beat']} | votes: " + ", ".join(f"{k} {v or '-'}" for k, v in m["votes"].items())
           + f" | {bpm:g} BPM, {source}"]
    for k, v in m["slots"].items():
        out.append(f"   {k}: count {fmt(v['count'])}"
                   + (f" strength% {share(v['strength'])}" if k in ("kick", "snare", "hat", "bass") else "")
                   + (f" open {fmt(m['open_hats'])}" if k == "hat" and "open_hats" in m else "")
                   + (f", between slots {v['off_grid']}" if v["off_grid"] else ""))
    if detail:
        for b in sorted({b for k in m["blocks"].values() for b in k}):
            out.append(f"   bars {8 * b + 1}-{8 * b + 8}: " + " ".join(
                f"{k} {fmt(v[b])}" for k, v in m["blocks"].items() if b in v))
    return "\n".join(out)


def check_beat(build: Path, stems: Path, detail: bool = False) -> str:
    import librosa

    load = lambda f: librosa.load(f, sr=SR, mono=True)[0]
    rep = json.loads(next(build.glob("*_qa.json")).read_text(encoding="utf-8"))
    name = build.name
    if rep["status"] == "refused":
        return f"{name} REFUSED {rep['reason']}"
    bpm, first = rep["bpm"], rep["beat1_s"]
    built = load(next(build.glob("*.mp3")))
    parts = {f.stem: load(f) for f in sorted((stems / name).glob("*.flac"))}
    if _rms(parts["drums"]) < SILENT:
        return f"{name} BEAT not settled (drum stem is silent)"
    size = max(len(y) for y in parts.values())
    parts = {k: np.pad(y, (0, size - len(y))) for k, y in parts.items()}
    native = (rep.get("one_tempo") or {}).get("native_bpm") or bpm
    at, start = line_up(built, sum(parts.values()), bpm / native)
    t = np.arange(0.0, len(built) / SR, 0.05)
    src = np.interp(np.arange(len(built)) / SR, t, [at(x) for x in t]) * SR       # the stems on the file's own timeline
    warp = lambda y: np.where(src < len(y), np.interp(src, np.arange(len(y)), y), 0).astype(np.float32)
    drums, bass, melody = (warp(parts[k]) for k in ("drums", "bass", "melody"))
    n8 = int((len(built) / SR - first) * bpm / 30)
    chroma = librosa.feature.chroma_cqt(y=bass + melody, sr=SR, hop_length=HOP)
    edge = lambda i: int((first + i * 30 / bpm) * SR / HOP)
    rows = np.array([chroma[:, edge(i):max(edge(i + 1), edge(i) + 1)].mean(1) if edge(i) < chroma.shape[1] else np.zeros(12)
                     for i in range(n8)])
    events = {k: band_attacks(drums, *band) for k, band in DRUM_BANDS.items()}
    events["bass"] = band_attacks(bass, *BASS_BAND)
    events["chords"] = chord_times(rows, bpm, first)
    if "vocals" in parts and _rms(parts["vocals"]) >= SILENT:
        level = _db(envelope(warp(parts["vocals"]), bpm, first, int(n8 / 2)))     # eighths of a beat
        on = level > max(float(np.quantile(level, 0.95)) - 20, _db(SILENT))
        events["phrases"] = np.array([first + i * 60 / bpm / STEPS for i in range(STEPS, len(on) - STEPS)
                                      if on[i] and not on[i - STEPS:i].any() and on[i:i + STEPS].mean() > 0.6])
    events["sections"] = np.r_[level_steps(drums, bpm, first, n8, start), level_steps(melody, bpm, first, n8, start)]
    return beat_line(name, bpm, judge_beat(events, bpm, first, start), f"stems from {start:.0f} s", detail)


def judge_shift(kick, snare, bpm: float, length_s: float) -> dict:
    """``kick``, ``snare``: ``band_attacks`` of the original drum stem. One grid at ``bpm``, its phase from the attacks."""
    half = 30.0 / bpm
    both = np.vstack([kick, snare]).reshape(-1, 3)
    if len(both) < SHIFT_HITS:
        return {"shift": None, "why": "too few drum attacks"}
    phase = np.angle(np.sum(both[:, 1] * np.exp(2j * np.pi * both[:, 0] / half))) / (2 * np.pi) * half
    size = 2 * SHIFT_BLOCK                                              # eighths in a block
    blocks = int((length_s - phase) / half) // size
    hist, sure, total = np.zeros((blocks, 2, 8)), np.zeros(blocks), np.zeros(blocks)
    for band, ev in enumerate((kick, snare)):
        pos = (np.asarray(ev, float).reshape(-1, 3)[:, 0] - phase) / half
        near = np.round(pos).astype(int)
        for p, i, s in zip(pos, near, np.asarray(ev, float).reshape(-1, 3)[:, 1]):
            b = i // size
            if 0 <= b < blocks:
                total[b] += 1
                if abs(p - i) <= SLOT_SURE:
                    sure[b] += 1
                    hist[b, band, i % 8] += s
    drummed = [b for b in range(blocks) if total[b] >= SHIFT_HITS]
    on_grid = [b for b in drummed if sure[b] >= SHIFT_ON_GRID * total[b]]
    if len(on_grid) < 2 * SHIFT_SIDE or len(on_grid) < SHIFT_SAME * len(drummed):
        return {"shift": None, "why": "the drums do not keep one tempo", "drummed": len(drummed), "used": len(on_grid)}

    def shape(x):
        x = x - x.mean(-1, keepdims=True)
        return x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-12)

    first = [b for b in on_grid if b < on_grid[len(on_grid) // 2]]
    ref = hist[first].sum(0)
    bands = [i for i in range(2) if ref[i].sum() > 0 and np.ptp(ref[i]) > 0.1 * ref[i].max()]
    if not bands:
        return {"shift": None, "why": "the drum pattern is flat", "drummed": len(drummed), "used": 0}
    said = {}                                                           # block: rotation in beats, or None (ties)
    for b in on_grid:
        score = [min(float(shape(hist[b, i]) @ shape(np.roll(ref[i], 2 * r))) for i in bands) for r in range(4)]
        order = np.argsort(score)[::-1]
        if score[order[0]] >= SHIFT_MATCH:
            said[b] = int(order[0]) if score[order[0]] - score[order[1]] >= SHIFT_MARGIN else None
    base = {"drummed": len(drummed), "used": len(said)}
    if len(said) < SHIFT_SAME * len(on_grid):
        return base | {"shift": None, "why": "the drum pattern changes"}
    telling = [(b, r) for b, r in said.items() if r is not None]
    at = lambda b: round(float(phase + b * size * half))
    if len(telling) < 2 * SHIFT_SIDE:
        return base | {"shift": None, "why": "the pattern does not tell the beats apart", "telling": len(telling)}
    same = sum(r == 0 for _, r in telling)
    best = (same, 0, 0)
    for k in range(SHIFT_SIDE, len(telling) - SHIFT_SIDE + 1):
        for r in (1, 2, 3):
            fit = sum(x == 0 for _, x in telling[:k]) + sum(x == r for _, x in telling[k:])
            if fit > best[0]:
                best = (fit, r, k)
    fit, r, k = best
    out = base | {"telling": len(telling), "agree": fit}
    if fit < SHIFT_AGREE * len(telling):
        return out | {"shift": None, "why": "the blocks disagree"}
    if r == 0:      # "none" speaks for the whole song: no long stretch at either end that no block speaks for
        first_b, last_b = telling[0][0], telling[-1][0]
        if max(sum(b < first_b for b in drummed), sum(b > last_b for b in drummed)) >= SHIFT_SIDE:
            quiet = at(0) if sum(b < first_b for b in drummed) >= SHIFT_SIDE else at(last_b + 1)
            return out | {"shift": None, "why": f"no block tells from {quiet} s on one end of the song"}
        return out | {"shift": 0, "why": ""}
    before, after = telling[:k], telling[k:]
    if min(sum(x == 0 for _, x in before), sum(x == r for _, x in after)) < SHIFT_SIDE:
        return out | {"shift": None, "why": "too few blocks on one side"}
    last = max(b for b, x in before if x == 0)
    return out | {"shift": r, "why": "", "from_s": at(last + 1), "to_s": at(min(b for b, x in after if x == r))}


def shift_line(name: str, m: dict) -> str:
    counts = (f" ({m['agree']} of {m['telling']} blocks)" if "agree" in m else "")
    if m["shift"] is None:
        head = f"not settled ({m['why']})"
    elif m["shift"] == 0:
        head = "none" + counts
    else:
        head = f"+{m['shift']} beat{'s' if m['shift'] > 1 else ''} between {m['from_s']} and {m['to_s']} s" + counts
    return f"{name} SHIFT {head}" + (f" | blocks with drums {m['drummed']}, matched {m['used']}" if "drummed" in m else "")


def check_shift(build: Path, stems: Path) -> str:
    import librosa

    rep = json.loads(next(build.glob("*_qa.json")).read_text(encoding="utf-8"))
    name = build.name
    if rep["status"] == "refused":
        return f"{name} REFUSED {rep['reason']}"
    drums = librosa.load(stems / name / "drums.flac", sr=SR, mono=True)[0]
    if _rms(drums) < SILENT:
        return f"{name} SHIFT not settled (drum stem is silent)"
    bpm = (rep.get("one_tempo") or {}).get("native_bpm") or rep["bpm"]
    kick, snare = (band_attacks(drums, *DRUM_BANDS[k]) for k in ("kick", "snare"))
    return shift_line(name, judge_shift(kick, snare, bpm, len(drums) / SR))


def silent_line(name: str, what: str) -> str:
    return f"{name} INSERTED not settled | HALF not settled ({what})"


def line_up(built, original, rate: float, sr: int = SR, win_s: float = 6.0, step_s: float = 4.0):
    """``(map from file time to original time, second the file follows the original from)``.

    The map is ``t * rate`` plus the offset correlation finds. An intro built from looped or moved bars has other offsets
    than the song; the second returned is where the song's own offset begins."""
    import librosa
    from scipy.signal import fftconvolve

    energy = np.cumsum(np.r_[0.0, np.square(original, dtype=float)])
    times, offs = [], []
    for t in np.arange(1.0, len(built) / sr - win_s, step_s):
        part = built[int(t * sr):int((t + win_s) * sr)]
        if abs(rate - 1) > 1e-6:
            part = librosa.resample(part, orig_sr=sr, target_sr=sr * rate)
        if len(part) >= len(original) or _rms(part) < 1e-4:
            continue
        corr = fftconvolve(original, part[::-1], mode="valid")
        norm = np.sqrt(np.maximum(energy[len(part):] - energy[:-len(part)], 1e-9)) * np.linalg.norm(part)
        score = corr / norm
        i = int(np.argmax(score))
        if score[i] > 0.6:
            times.append(t)
            offs.append(i / sr - t * rate)
    if not times:
        raise ValueError("stems do not line up with the file")
    times, offs = np.array(times), np.array(offs)
    main_off = float(np.median(offs))
    own = np.abs(offs - main_off) <= SAME_S
    times, offs = times[own], offs[own]
    start = float(times[0]) if times[0] > 1.0 else 0.0
    return (lambda t: t * rate + float(np.interp(t, times, offs))), start


def check(build: Path, stems: Path | None, split: bool, hear=None) -> str:
    import librosa
    from scipy.signal import butter, sosfilt

    load = lambda f: librosa.load(f, sr=SR, mono=True)[0]
    rep = json.loads(next(build.glob("*_qa.json")).read_text(encoding="utf-8"))
    name = build.name
    if rep["status"] == "refused":
        return f"{name} REFUSED {rep['reason']}"
    bpm, first = rep["bpm"], rep["beat1_s"]
    mp3 = next(build.glob("*.mp3"))
    built = load(mp3)
    n = int((len(built) / SR - first) * bpm / 60)
    at, source, voice = (lambda t: t), "split from the file", None
    if stems and not split:
        parts = {f.stem: load(f) for f in sorted((stems / name).glob("*.flac"))}
        for what, y in (("drum", parts["drums"]), ("bass and melody", parts["bass"] + parts["melody"])):
            if _rms(y) < SILENT:
                return silent_line(name, f"{what} stem is silent")
        size = max(len(y) for y in parts.values())
        whole = sum(np.pad(y, (0, size - len(y))) for y in parts.values())
        native = (rep.get("one_tempo") or {}).get("native_bpm") or bpm
        at, start = line_up(built, whole, bpm / native)
        skip = 4 * int(np.ceil(max(start - first, 0) * bpm / 240))      # whole bars, so the bar phase is kept
        first, n = first + skip * 60 / bpm, n - skip
        source = f"stems from {first:.0f} s" if skip else "stems"
        harm, drums, bass = parts["bass"] + parts["melody"], parts["drums"], parts["bass"]
        voice = parts.get("vocals")
        mix = _rms(whole)
    else:
        harm, drums = librosa.effects.hpss(built, margin=2.0)
        bass, mix = harm, _rms(built)
    f = features(harm, drums, bass, bpm, first, n, at)
    f["drum_env"] = envelope(drums, bpm, first, n, at)
    f["high"] = envelope(sosfilt(butter(4, 6000, "highpass", fs=SR, output="sos"), drums), bpm, first, n, at)
    if voice is not None and _rms(voice) >= SILENT:
        f["voice"] = envelope(voice, bpm, first, n, at)
    downbeats = hear(str(mp3))[1] if hear else None
    return line(name, bpm, judge(f, bpm, first, 20 * np.log10(_rms(drums) / mix), downbeats), source)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("builds", nargs="+", type=Path)
    ap.add_argument("--stems", type=Path)
    ap.add_argument("--split", action="store_true")
    ap.add_argument("--no-tracker", action="store_true")
    ap.add_argument("--beat", action="store_true")
    ap.add_argument("--shift", action="store_true")
    ap.add_argument("--detail", action="store_true")
    args = ap.parse_args()
    hear = None
    if (args.beat or args.shift) and not args.stems:
        ap.error("--beat and --shift need --stems")
    if not args.no_tracker and not (args.beat or args.shift):
        from beat_this.inference import File2Beats      # deferred: torch
        hear = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    for d in args.builds:
        try:
            if args.shift:
                print(check_shift(d, args.stems), flush=True)
            else:
                print(check_beat(d, args.stems, args.detail) if args.beat else check(d, args.stems, args.split, hear), flush=True)
        except (OSError, StopIteration, KeyError, ValueError) as e:
            print(f"{d.name} NO RESULT {type(e).__name__}", flush=True)     # the message can hold a file name


if __name__ == "__main__":
    main()
