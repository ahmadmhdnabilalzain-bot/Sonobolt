"""Scratch transitions: a record scratch over the last beats into a join (DJAI-092, 155, 226).

The material is always the songs' own stems: a word onset from the vocal stem, else a hit from the drum stem, chosen by
``scratch.choose_sample`` and refused when the stem leaks. Never a sample library. The rules and every chosen number are in
``docs/transitions/SCRATCH-RESEARCH.md``. Nobody has listened yet: the owner's ear decides.

``mix.render`` imports this only when ``DJAI_SCRATCH_JOINS=1`` (``mix.render.scratch_joins_on``); off, nothing here runs.

* ``plan`` (before the decks are mixed): which joins get one, through ``scratch.scratch_decision`` (no scratch where the
  energy falls, never on two joins running, at most ``scratch.PASSAGES_PER_MIN``), the technique set by tempo here.
  ``without_risers`` takes the riser off a scratched join, so each join keeps one effect.
* ``place`` (after every deck and riser is in): each planned scratch through ``scratch_over``.
* ``scratch_over``: one phrase ending just before a downbeat, on any bed: ``scratch.render`` (hand curves, fader,
  velocity/RIAA chain) with groove noise, a low cut and saturation; the bed's mids ducked and back by the one; levelled by
  ``fills.place_fill`` as every join effect is; reported where the critics look for join effects.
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
                          # it under dominant. Matching the bed by hand read barely audible on two joins, too loud on a third
HIT_MAX_BOOST_DB = 6.0    # chosen: a hit is raised at most to the music's own level. Its last beat is a short released
                          # forward, so the leveller, judging that beat, boosted stabs 8-19 dB until they burst out
HP_HZ = 200.0             # the scratch's low cut: the most repeated EQ rule, no frequency given (research 3)
NOISE_DB = -36.0          # chosen: groove noise under the sample's loudest 100 ms, 2-6 kHz (KTH wear test band)
NOISE_HZ = (2000.0, 6000.0)
NOISE_PAD_S = 1.0         # noise in the blank groove around the sample, so a stroke past it still hisses
DRIVE = 1.6               # chosen: tanh saturation on the phrase's peaks, a hot mixer channel
SINGING_DB = -20.0        # outgoing vocal within this of its own loud moments over the window: still singing
LOUD_PERCENTILE = 99.5    # a vocal's loud moments: this percentile of its |samples| ...
LOUD_STRIDE = 64          # ... read every this many samples (a song's whole vocal, quickly)

_CHOICES: dict[str, S.Choice] = {}     # per song, kept across the revise loop's renders: measuring the stems takes ~20 s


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
    """Per join: the scratch that will play there, a refusal (``use`` False, with the reason), or None where none is asked
    (a bridge, or a song with no track directory)."""
    from .transition_fx import _join_rule
    decks, p, rate = st.decks, st.p, st.rate
    rows: list[dict | None] = []
    last_s = last_k = last_t = None
    for k, (a, b) in enumerate(zip(decks, decks[1:])):
        if st.bridges[k] is not None or not all(d.info.get("track_dir") for d in (a, b)):
            rows.append(None)
            continue
        at_s = float(st.grid.bounds[min(p["starts"][k + 1], len(st.grid.bounds) - 1)]) / rate
        rule, _ = _join_rule(a, b, bool(st.cuts[k]) or bool(p["shapes"][k].no_overlap))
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
        rows.append({"join": k, "from": a.name, "to": b.name, **d, "choice": chosen})
        last_s, last_k, last_t = at_s, k, d["technique"]
    return rows


def without_risers(p: dict, rows: list[dict | None]) -> dict:
    """The plan with the riser taken off every join a scratch plays on: one effect per join. ``p`` itself is unchanged."""
    used = {r["join"] for r in rows if r and r["use"]}
    return {**p, "shapes": [replace(s, effect=False) if k in used else s for k, s in enumerate(p["shapes"])]}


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


def _level(st, y: np.ndarray, one: int, bar_n: int, beats: int, kind: str, depth_db: float) -> dict:
    """Duck the bed, then add the phrase through ``fills.place_fill``, the join effects' own leveller: audible over the groove
    the listener has been hearing (the same window one and two bars back, read before the duck), never dominant."""
    a = one - len(y)
    expect = [np.array(st.out[a - k * bar_n:one - k * bar_n]) for k in (1, 2) if a - k * bar_n >= 0] or None
    duck(st.out, a, one, depth_db, st.rate)
    meta = {"kind": "sweep", "length_beats": beats, "level_db": FLOOR_DB}
    boost = {"max_boost_db": HIT_MAX_BOOST_DB} if kind == "hit" else {}
    return place_fill(st.out, (y, meta), one, rate=st.rate, hp_hz=0.0, expect=expect, **boost)


def _report(st, row: dict, riser_levels: list, between: tuple[str, str]) -> None:
    """Where the critics look for a join effect: an ``echo_out_and_riser`` event (``ears.fxcheck``) and a ``transition_fx``
    row through ``riser_levels`` (the transition judge's ``scratch_shape``)."""
    name = f"scratch:{row['technique']}"
    st.events.append({"deck": between[0], "event": "echo_out_and_riser", "riser": name, "output_s": row["start_s"],
                      "bar_s": row["end_s"] - row["start_s"], "scratch": row})
    riser_levels.append({"end_s": row["end_s"], "preset": name, "gain_db": row["gain_db"], "scratch": row,
                         "effect": {"from": between[0], "to": between[1], "chosen": "scratch", "type": "scratch",
                                    "sound": name, "end_s": row["end_s"], "rule": "scratch_join"}})


def scratch_over(st, one: int, bar_n: int, bpm: float, technique: str, choice: S.Choice, riser_levels: list,
                 between: tuple[str, str], *, beats: int = 4, duck_db: float = DUCK_DB, seed: int = 0) -> dict:
    """One scratch phrase on ``st.out`` (only ``out``, ``rate`` and ``events`` are read), its last frame just before frame
    ``one``, on whatever bed is there: a join's two songs, or a generated bridge's own beat. ``bar_n``: frames of the bar
    before ``one``, where the leveller hears the groove. ``between``: the (outgoing, incoming) names the report carries.
    Returns the report row."""
    y = phrase_audio(parts_for(technique, beats, bpm), choice.sample, bpm, seed)
    lv = _level(st, y, one, bar_n, beats, choice.sample.kind, duck_db)
    row = {"from": between[0], "to": between[1], "technique": technique, "beats": beats, "bpm": round(bpm, 2),
           "start_s": round((one - len(y)) / st.rate, 4), "end_s": round(one / st.rate, 4), "sample_kind": choice.sample.kind,
           "sample": choice.reason, "duck_db": duck_db, "level_limit": lv.get("limit"), "audible": lv.get("audible"),
           "gain_db": round(float(lv["gain_db"]), 2) if np.isfinite(lv["gain_db"]) else None}
    _report(st, row, riser_levels, between)
    return row


# --------------------------------------------------------------------------- the joins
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


def _singing(st, k: int, a: int, one: int) -> bool:
    """The outgoing deck's vocal, as mixed, over [a, one) against its own loud moments."""
    sp = st.spans[k]
    v = np.load(st.out_dir / sp["vocal"], mmap_mode="r")
    lo, hi = a - sp["offset_frames"], one - sp["offset_frames"]
    if hi <= lo or lo < 0:
        return False
    w = np.asarray(v[lo:hi], np.float64)
    loud = float(np.percentile(np.abs(np.asarray(v[::LOUD_STRIDE], np.float64)), LOUD_PERCENTILE)) + 1e-9
    return bool(20 * np.log10(float(np.sqrt(np.mean(w ** 2))) / loud + 1e-12) > SINGING_DB)


def _refuse(st, join: int, because: str) -> None:
    st.events.append({"event": "scratch_refused", "join": join, "because": because})


def place(st, rows: list[dict | None], riser_levels: list) -> list[dict]:
    """Each planned scratch onto ``st.out`` through ``scratch_over``; refusals become ``scratch_refused`` events.
    Returns the placed scratches' report rows."""
    done = []
    for r in filter(None, rows):
        if not r["use"]:
            _refuse(st, r["join"], r["because"])
            continue
        switch = _switch(st, r)
        if switch is None:
            _refuse(st, r["join"], "no handover downbeat inside the mix")
            continue
        one, bar_n, bpm = switch
        sings = _singing(st, r["join"], one - int(r["beats"] * 60.0 * st.rate / bpm), one)
        row = scratch_over(st, one, bar_n, bpm, r["technique"], r["choice"], riser_levels, (r["from"], r["to"]),
                           beats=int(r["beats"]), duck_db=DUCK_SINGING_DB if sings else DUCK_DB, seed=r["join"])
        row.update(join=r["join"], sample_from=r["sample_from"], outgoing_singing=sings, because=r["because"])
        done.append(row)
    return done
