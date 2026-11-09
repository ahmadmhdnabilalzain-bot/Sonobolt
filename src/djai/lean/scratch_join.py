"""Scratch transitions: a record scratch cut from the songs' own stems, over the last beats into a join (DJAI-092, 155).

Off unless ``DJAI_SCRATCH_JOINS=1``. Off, nothing here runs and the render is the old one, byte for byte. On:

* ``plan`` (before the decks are mixed): which joins get one, through ``scratch.scratch_decision`` (no scratch where the
  energy falls, never on two joins running, at most ``scratch.PASSAGES_PER_MIN``), with the technique set by tempo here.
  A scratched join drops its riser: one event per join.
* ``place`` (after every deck and riser is in): the phrase from ``scratch.render`` (hand curves, fader, velocity/RIAA
  chain) with a little groove noise and saturation, high-passed, its last frame just before the switch's downbeat. Under
  it the bed's mids are ducked and back by the one; the drums' low end and hats stay for the hands to sit on.

The rules and every chosen number: ``docs/transitions/SCRATCH-RESEARCH.md``. Samples: ``scratch.choose_sample`` on the
song's stems (a word onset, else a drum hit), never a sample library. Nobody has listened yet: the owner's ear decides.
"""
from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

from . import scratch as S
from .fills import place_fill
from .fx import loudest_window_rms

FLAG = "DJAI_SCRATCH_JOINS"
STYLE_FLAG = "DJAI_SCRATCH_STYLE"      # demos only: force one technique where it fits the tempo
FAST_BPM = 110.0          # from here the body runs in 8ths: 16th chirps at 128 BPM are 8.5 sounds a second (research 4)
SLOW_WORD = ("chirp", "transformer", "flare_1", "baby")
FAST_WORD = ("chirp", "baby")
HIT = ("stab", "chirp", "forward")
DUCK_DB = 6.0             # chosen: the bed's mids under the scratch. No source gives a number (research 3)
DUCK_SINGING_DB = 10.0    # chosen: deeper when the outgoing voice is still singing there
DUCK_BAND_HZ = (250.0, 5000.0)     # where a word and a scratch live; kick and hats stay
EASE_S = 0.01             # the duck eases in over this ...
EASE_OUT_S = 0.002        # ... and holds to the one, back within a fader ramp: a 10 ms rise read as a flam before the downbeat
FLOOR_DB = -6.0           # chosen: the scratch's floor under the music; ``fills.place_fill`` raises it until audible and caps
                          # it under dominant, as every join effect. Matching the bed by hand read barely audible on two joins
                          # and too loud on a third (research 3)
HIT_MAX_BOOST_DB = 6.0    # chosen: a hit is raised at most to the music's own level. Its last beat is a short released forward, so the
                          # leveller, judging that beat, boosted stabs 8-19 dB until they burst out (17 -> 39, 13 -> 04)
HP_HZ = 200.0             # the scratch's low cut: the most repeated EQ rule, no frequency given (research 3)
NOISE_DB = -36.0          # chosen: groove noise under the sample's loudest 100 ms, 2-6 kHz (KTH wear test band)
NOISE_HZ = (2000.0, 6000.0)
NOISE_PAD_S = 1.0         # noise in the blank groove around the sample, so a stroke past it still hisses
DRIVE = 1.6               # chosen: tanh saturation on the phrase's peaks, a hot mixer channel
SINGING_DB = -20.0        # outgoing vocal within this of its own loud moments over the window: still singing

_CHOICES: dict[str, S.Choice] = {}     # per song, kept across the revise loop's renders: measuring the stems takes ~20 s


def enabled() -> bool:
    return os.environ.get(FLAG) == "1"


# --------------------------------------------------------------------------- what plays
def parts_for(technique: str, beats: int, bpm: float) -> tuple[S.Part, ...]:
    """The phrase: ``technique`` for all but the last beat, then a released forward that is shut on the one.
    At ``FAST_BPM`` and over, half time where the cycle fits the beats."""
    if bpm >= FAST_BPM:
        try:
            return S.phrase(technique, beats, scale=2.0)
        except ValueError:
            pass
    return S.phrase(technique, beats)


def technique(kind: str, bpm: float, last: str | None, beats: int) -> str:
    """The first of the tempo's techniques that isn't the last one used and fills the beats."""
    forced = os.environ.get(STYLE_FLAG)
    order = HIT if kind == "hit" else FAST_WORD if bpm >= FAST_BPM else SLOW_WORD
    if forced in S.TECHNIQUES:
        order = (forced,) + order
    for t in order:
        if t == last and t != forced:
            continue
        try:
            parts_for(t, beats, bpm)
        except ValueError:
            continue
        return t
    return order[0]


def song_choice(track_dir: str | Path) -> S.Choice:
    """The song's scratch sample: a clean word onset, else a clean hit, else the refusal. Word timings reach the chooser,
    never the words. Also what ``reason.explain`` reports the rule would choose."""
    key = str(Path(track_dir).resolve())
    if key not in _CHOICES:
        from .audio_io import load
        from .ears.stemcheck import hits_of, measure
        from .music.track import Track      # deferred: music pulls librosa
        t = Track.open(track_dir)
        stems = {n: load(t.stem_path(n)).astype(np.float32) for n in ("vocals", "drums", "bass", "other")}
        n = min(len(v) for v in stems.values())
        mono = {k: v[:n].mean(axis=1) for k, v in stems.items()}
        words = [{"start": w.get("start"), "end": w.get("end")} for w in t.words()]     # timings only, never a word
        numbers = measure(sum(mono.values()), mono["drums"], mono["vocals"], mono["bass"] + mono["other"], words=words)
        word = S.choose_sample(stems["vocals"], "word", numbers, words=words, drum_hits_s=hits_of(mono["drums"], S.SR) / S.SR)
        _CHOICES[key] = word if word.ok else S.choose_sample(stems["drums"], "hit", numbers)
    return _CHOICES[key]


def plan(st) -> list[dict | None]:
    """Per join, the scratch that will play there or None; scratched joins lose their riser (``st.p['shapes']`` copied)."""
    from .transition_fx import _join_rule
    decks, p, rate = st.decks, st.p, st.rate
    rows: list[dict | None] = []
    last_s = last_k = last_t = None
    shapes = list(p["shapes"])
    for k, (a, b) in enumerate(zip(decks, decks[1:])):
        if st.bridges[k] is not None or not all(d.info.get("track_dir") for d in (a, b)):
            rows.append(None)
            continue
        at_s = float(st.grid.bounds[min(p["starts"][k + 1], len(st.grid.bounds) - 1)]) / rate
        rule, _ = _join_rule(a, b, bool(st.cuts[k]) or bool(shapes[k].no_overlap))
        bpm = float(a.bpm_out or a.bpm)
        # the duck pulls a singing voice down under the scratch (``place``), so singing doesn't refuse the join here
        d = S.scratch_decision(bpm, rule, a_sings=False, b_sings=False, vocals_cuttable=True,
                               seconds_since_last=None if last_s is None else at_s - last_s,
                               joins_since_last=None if last_k is None else k - last_k, last_technique=last_t,
                               sample_a=song_choice(a.info["track_dir"]), sample_b=song_choice(b.info["track_dir"]))
        if not d["use"]:
            rows.append({"join": k, "use": False, "because": d["because"]})
            continue
        chosen = song_choice((b if d["sample_from"] == "incoming" else a).info["track_dir"])
        d["technique"] = technique(chosen.sample.kind, bpm, last_t, d["beats"])
        rows.append({"join": k, "from": a.name, "to": b.name, **d, "kind": chosen.sample.kind, "choice": chosen})
        shapes[k] = replace(shapes[k], effect=False)
        last_s, last_k, last_t = at_s, k, d["technique"]
    st.p = {**p, "shapes": shapes}
    return rows


# --------------------------------------------------------------------------- the sound
def vinyl(sample: S.Sample, seed: int) -> S.Sample:
    """The sample pressed into a groove with surface noise around and under it, so the needle reads noise at its own speed."""
    rate, rng = sample.rate, np.random.default_rng(seed)
    pad = int(NOISE_PAD_S * rate)
    audio = np.concatenate((np.zeros((pad, 2)), np.asarray(sample.audio, np.float64), np.zeros((pad, 2))))
    noise = sosfilt(butter(2, NOISE_HZ, "bandpass", fs=rate, output="sos"), rng.standard_normal(audio.shape), axis=0)
    noise *= loudest_window_rms(sample.audio, rate, 0.1) * 10 ** (NOISE_DB / 20) / max(float(np.sqrt(np.mean(noise ** 2))), 1e-12)
    return replace(sample, audio=audio + noise, attack=sample.attack + pad)


def phrase_audio(parts: tuple[S.Part, ...], sample: S.Sample, bpm: float, seed: int = 0) -> np.ndarray:
    """The rendered phrase, peak 1 or less: vinyl, the hands, the low cut, a hot channel's saturation. Its last frame is the
    frame before the one."""
    y = sosfilt(butter(2, HP_HZ, "high", fs=sample.rate, output="sos"), S.render(parts, vinyl(sample, seed), bpm), axis=0)
    peak = float(np.abs(y).max())
    return np.tanh(DRIVE * y / peak) / np.tanh(DRIVE) if peak > 0 else y


def duck(out: np.ndarray, a: int, one: int, depth_db: float, rate: int) -> None:
    """The bed's mids down by ``depth_db`` over [a, one): eased in, and back to full exactly on ``one``."""
    n = one - a
    ctx = min(a, int(0.05 * rate))
    seg = np.asarray(out[a - ctx:one], np.float64)
    mids = sosfiltfilt(butter(2, DUCK_BAND_HZ, "bandpass", fs=rate, output="sos"), seg, axis=0)[ctx:]
    e, q = min(n // 2, int(EASE_S * rate)), min(n // 2, int(EASE_OUT_S * rate))
    g = np.full(n, 1.0 - 10 ** (-depth_db / 20))
    g[:e] *= np.linspace(0.0, 1.0, e)
    g[n - q:] *= np.linspace(1.0, 0.0, q)
    out[a:one] -= (mids * g[:, None]).astype(out.dtype)


def _singing(st, k: int, a: int, one: int) -> bool:
    """The outgoing deck's vocal, as mixed, over the window against its own loud moments."""
    sp = st.spans[k]
    v = np.load(st.out_dir / sp["vocal"], mmap_mode="r")
    lo, hi = a - sp["offset_frames"], one - sp["offset_frames"]
    if hi <= lo or lo < 0:
        return False
    w = np.asarray(v[lo:hi], np.float64)
    loud = float(np.percentile(np.abs(np.asarray(v[::64], np.float64)), 99.5)) + 1e-9
    return bool(20 * np.log10(float(np.sqrt(np.mean(w ** 2))) / loud + 1e-12) > SINGING_DB)


def _switch(st, r: dict) -> tuple[int, int, float] | None:
    """The join's downbeat (where the incoming song lands), the bar before it in frames and its tempo; None if not in the mix."""
    h = next((x for x in st.handovers if x["from"] == r["from"] and x["to"] == r["to"]), None)
    if h is None:
        return None
    bounds = np.asarray(st.grid.bounds)
    one = int(round(h["handover_s"] * st.rate))
    j = int(np.argmin(np.abs(bounds - one)))
    if j < 1 or one > len(st.out):
        return None
    bar_n = int(bounds[j] - bounds[j - 1])
    return one, bar_n, 60.0 * st.rate * int(st.grid.gbeats[j - 1]) / bar_n


def _level(st, y: np.ndarray, one: int, bar_n: int, r: dict, depth_db: float) -> dict:
    """Duck the bed, then add the phrase through ``fills.place_fill``, the join effects' own leveller: audible over the groove
    the listener has been hearing (the same window one and two bars back, read before the duck), never dominant."""
    a = one - len(y)
    expect = [np.array(st.out[a - k * bar_n:one - k * bar_n]) for k in (1, 2) if a - k * bar_n >= 0] or None
    duck(st.out, a, one, depth_db, st.rate)
    meta = {"kind": "sweep", "length_beats": int(r["beats"]), "level_db": FLOOR_DB}
    boost = {"max_boost_db": HIT_MAX_BOOST_DB} if r["kind"] == "hit" else {}
    return place_fill(st.out, (y, meta), one, rate=st.rate, hp_hz=0.0, expect=expect, **boost)


def _report(st, r: dict, row: dict, riser_levels: list) -> None:
    """Where the critics look for a join effect: an ``echo_out_and_riser`` event (``ears.fxcheck``) and a ``transition_fx``
    row through ``riser_levels`` (the transition judge's ``scratch_shape``)."""
    name = f"scratch:{r['technique']}"
    st.events.append({"deck": r["from"], "event": "echo_out_and_riser", "riser": name, "output_s": row["start_s"],
                      "bar_s": row["end_s"] - row["start_s"], "scratch": row})
    riser_levels.append({"end_s": row["end_s"], "preset": name, "gain_db": row["gain_db"], "scratch": row,
                         "effect": {"from": r["from"], "to": r["to"], "chosen": "scratch", "type": "scratch",
                                    "sound": name, "end_s": row["end_s"], "rule": "scratch_join"}})


def place(st, rows: list[dict | None], riser_levels: list) -> list[dict]:
    """Each planned scratch onto ``st.out``, its last frame just before its join's downbeat; refusals become
    ``scratch_refused`` events. Returns the placed scratches' report rows."""
    done = []
    for r in filter(None, rows):
        switch = _switch(st, r) if r["use"] else None
        if switch is None:
            st.events.append({"event": "scratch_refused", "join": r["join"],
                              "because": r["because"] if not r["use"] else "no handover downbeat inside the mix"})
            continue
        one, bar_n, bpm = switch
        y = phrase_audio(parts_for(r["technique"], int(r["beats"]), bpm), r["choice"].sample, bpm, seed=r["join"])
        a = one - len(y)
        sings = _singing(st, r["join"], a, one)
        depth = DUCK_SINGING_DB if sings else DUCK_DB
        lv = _level(st, y, one, bar_n, r, depth)
        row = {"join": r["join"], "from": r["from"], "to": r["to"], "technique": r["technique"], "beats": int(r["beats"]),
               "bpm": round(bpm, 2), "start_s": round(a / st.rate, 4), "end_s": round(one / st.rate, 4),
               "sample_from": r["sample_from"], "sample_kind": r["kind"], "sample": r["sample"], "duck_db": depth,
               "outgoing_singing": sings, "gain_db": round(float(lv["gain_db"]), 2) if np.isfinite(lv["gain_db"]) else None,
               "level_limit": lv.get("limit"), "audible": lv.get("audible"), "because": r["because"]}
        _report(st, r, row, riser_levels)
        done.append(row)
    return done
