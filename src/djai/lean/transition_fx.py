"""Which effect plays over each handover: a senior producer's habits as a small table.

DJAI-090/092: the same sweep on every join gets boring. For each join of a set
``plan_effects`` picks one effect *type* from the rule table below, from what is
known about the join: loudness step (energy up, level, down), tempo cut or blend, BPM
and key clash. The pick is weighted and seeded from the song order, so one set always
gets the same effects, and a type never repeats back to back. The echo-out on the
last bar is not part of this: ``mix.render`` keeps it on every join.

Rendering reuses ``fx.render_fx`` (sweeps), ``fills.make_fill`` (rolls) and
``sounds.scratch``. Every effect ends on its last frame and is placed so that frame
is just before the downbeat (DJAI-058), so an impact, which rings after its hit, is
not in the table; the reversed crash is what swells into the one instead.
``place_join_effect`` levels it: the uplifter, whoosh and tonal risers go through
``mix._place_riser``, the rest through ``_place_effect``, the same ``fills.place_fill``
rule with fallbacks that keep the variety.

Scratches: see ``SCRATCH_*``. The library's ``vinyl_scratch`` files are vari-speed
emulations baked at 124 BPM, so they are never played as they are; ``sounds.scratch``
re-renders the stroke curve on the song's beat. They are still emulations with no
platter or needle sound, so they stay rare.

Limits: energy is each whole song's loudness after its peak trim, not the sections
that meet at the join. Nobody has judged the choices by ear. Each blend also carries
the incoming intro's own cue fill (``djedit``), which this module does not choose; it
only avoids doubling that drum.
"""
from __future__ import annotations

import zlib
from dataclasses import replace
from types import SimpleNamespace

import numpy as np

from . import fills as F
from . import fx as FX
from . import sounds
from .fills import AUDIBLE_TARGET_DB, FULLBAND_MAX_DB, _band_power, burst_db, place_fill
from .fx import CONTEXT_FAMILIES, PRESET_BY_NAME, PRESETS, place_fx, render_fx
from .setplan import camelot_distance

# --- the producer's table -------------------------------------------------- #
# Weights = how readily a producer reaches for it on that kind of handover.
RULES = {
    # energy climbs: drums say "here it comes", a sweep lifts the room with them
    "rise": {"snare_roll": 4, "clap_roll": 3, "roll+sweep": 3, "uplifter": 2, "tom_roll": 1,
             "tonal_riser": 1, "reverse": 1, "scratch": 1},
    # level change: nothing to announce loudly, air and movement are enough
    "level": {"whoosh": 3, "uplifter": 3, "reverse": 2, "sucker": 2, "tonal_riser": 1,
              "snare_roll": 1, "clap_roll": 1, "scratch": 1},
    # energy falls: no build into a quieter song, let the air out instead
    "drop": {"downlifter": 4, "whoosh": 2, "reverse": 1, "sucker": 1},
    # tempo cut: nothing to blend, the switch itself is the event
    "cut": {"reverse": 3, "sucker": 2, "scratch": 2, "downlifter": 1},
}
ENERGY_STEP_LU = 1.5     # song loudness step (after peak trim) that counts as a rise or a drop
KEY_CLASH = 2            # Camelot steps from which keys rub (mix.KEY_CLASH_DISTANCE): no pitched riser
CLASH_DRUM_FACTOR = 1.5  # ... and drums pull the ear off the harmony
HOUSE_BPM = (118.0, 132.0)   # claps lead at house tempo, snares elsewhere (fills.choose_fill's habit)
SAME_FAMILY_FACTOR = 0.25    # a roll right after another roll, a sweep after a sweep: possible, not likely
REV_STOP_REL = 0.5       # a reversed crash stops where it last reaches this share of its peak
REV_END_FADE_S = 0.03    # ... and fades out this fast, gone on the one (DJAI-058)
ROLL_MAX_S = 2.6         # a roll longer than this drags: a slow bar gets its last 2 beats only

SWEEPS = {   # dark presets left out: they cannot reach the target over a full chorus (34 -> 36: -5.9 dB)
    "uplifter": ("up_white_bp_classic", "up_white_bp_tight", "up_white_hp_open", "up_white_bp_late",
                 "up_pink_bp_widen"),
    "whoosh": ("whoosh_pass_by", "whoosh_wide_open", "whoosh_air", "whoosh_circle"),
    "tonal_riser": ("tone_saw_fifth", "tone_supersaw_soft", "combo_white_saw", "combo_hp_tri",
                    "combo_pink_sine"),
    "sucker": ("suck_quick_hp", "suck_bp_zip", "suck_reverse_air"),   # half a bar: leaves room first
}
ROLLS = {"snare_roll": "snare_roll", "clap_roll": "clap_roll", "tom_roll": "tom_fill",
         "roll+sweep": "clap_roll+sweep"}
FAMILY = {**{t: "sweep" for t in SWEEPS}, **{t: "roll" for t in ROLLS},
          "reverse": "reverse", "downlifter": "downlifter", "scratch": "scratch"}
RISER_PATH = ("uplifter", "whoosh", "tonal_riser")   # the types mix._place_riser levels and falls back within
# measured the most reliably audible, same bars: sucker 6/6, uplifter 6/6, snare roll 5/6, reverse
# 5/6 (clap roll 4/6, roll + sweep 4/6, tom fill 1/6: those rely on this list)
FALLBACKS = ("snare_roll", "reverse", "sucker", "uplifter")
PRESET_TYPE = {"uplifter": "uplifter", "whoosh": "whoosh", "tonal_riser": "tonal_riser", "combo": "tonal_riser",
               "sucker": "sucker", "reverse_swell": "reverse", "downlifter": "downlifter", "roll": "snare_roll"}

# Scratch, measured against the other effects over 6 solo bars of songs 34 and 37 at 95 BPM
# (``_place_riser`` settings, last beat): a scratch of a vocal chop passes fills' audible rule
# 2-3/6 (+2.3..3.5 dB in its band, worse of direct and phone), of a clap 5/6 (+4.5), of a snare
# 6/6 (+6.2), and this module's pool of CC0 snares and claps 4/6 (+4.6); uplifter 6/6 (+6.7),
# snare roll 5/6 (+6.8). The library files' strokes measure 2.11 Hz against the 1.58 Hz beat at
# 95 BPM; re-rendered, 1.61 Hz. So: snare and clap sources only, and rare, because audible does
# not establish that it reads as a turntable.
SCRATCH_EVERY = 6                        # at most one scratch per this many joins
SCRATCH_STYLES = ("baby", "tear")        # no fader cut: 'chirp'/'forward' leave the last half beat silent

# a falling sweep that keeps its level to the end: fx's downlifters decay away for just after
# the one; ending on the one they measure 1/6, 0 dB in the last beat, this one 6/6, +6.3 dB
_DOWN = replace(FX.PRESET_BY_NAME["down_white_bp"], name="down_fall_into_one", anchor="end",
                params={**FX.PRESET_BY_NAME["down_white_bp"].params,
                        "f0": 12000, "f1": 3000, "bw": 0.8, "fcurve": 1.0, "env": 0.15})
_REV_FINISH = FX.PRESET_BY_NAME["rev_cymbal"]
_SCRATCH_FINISH = FX.FxPreset("scratch", "scratch", {}, 0.6, hp_hz=200.0)


def effect_type(name: str) -> str:
    """Type of an effect's reported name: 'snare_roll', 'scratch:tear', or an ``fx`` preset."""
    head = str(name).split(":")[0]
    if head in FAMILY:
        return head
    p = FX.PRESET_BY_NAME.get(head)
    return PRESET_TYPE.get(p.family, p.family) if p else head


# --- the choice ------------------------------------------------------------ #

def _key_distance(a, b) -> int | None:
    ka, kb = a.info.get("camelot"), b.info.get("camelot")
    if not ka or not kb:
        return None
    try:
        return int(camelot_distance(ka, kb))
    except (ValueError, TypeError):
        return None


def _cue_fill(d) -> str | None:
    """Kind of the incoming deck's own fill on its cue (the same downbeat as this effect)."""
    for j in (d.info.get("djedit") or {}).get("joins") or []:
        if str(j.get("kind", "")).startswith("intro->"):
            return (j.get("fill") or {}).get("kind")
    return None


def _doubled(fill_kind: str | None) -> set:
    """Roll types that would double the incoming intro's cue fill on the same grid:
    two rolls at once blur even on different drums, so a cue roll rules out every roll."""
    if not fill_kind or not fill_kind.split("+")[0].endswith(("_roll", "_fill")):
        return set()
    return set(ROLLS)


def _join_rule(a, b, cut: bool) -> tuple[str, float | None]:
    la, lb = a.info.get("lufs_after_trim"), b.info.get("lufs_after_trim")
    step = float(lb) - float(la) if la is not None and lb is not None else None
    if cut:
        return "cut", step
    if step is None or abs(step) < ENERGY_STEP_LU:
        return "level", step
    return ("rise" if step > 0 else "drop"), step


def plan_effects(decks, cuts=None) -> list[dict]:
    """One row per join: the effect type and sound, and the context it was chosen from.
    Deterministic for a song order; ``cuts`` = per join, is it a tempo cut."""
    cuts = list(cuts or [False] * (len(decks) - 1))
    seed = zlib.crc32("|".join(d.name for d in decks).encode())
    rows, uses, used_presets, prev = [], {}, set(), None
    for k, (a, b) in enumerate(zip(decks, decks[1:])):
        rule, step = _join_rule(a, b, bool(cuts[k]))
        bpm = float(a.bpm_out or a.bpm)
        dist = _key_distance(a, b)
        cue = _cue_fill(b)
        w = dict(RULES[rule])
        if HOUSE_BPM[0] <= bpm <= HOUSE_BPM[1] and "clap_roll" in w and "snare_roll" in w:
            w["clap_roll"], w["snare_roll"] = w["snare_roll"], w["clap_roll"]
        if dist is None or dist >= KEY_CLASH:          # unknown counts: a wrong pitch is worse than no pitch
            w.pop("tonal_riser", None)
            if dist is not None:
                w = {t: v * (CLASH_DRUM_FACTOR if FAMILY[t] == "roll" else 1.0) for t, v in w.items()}
        if uses.get("scratch", 0) >= (k + SCRATCH_EVERY) // SCRATCH_EVERY:
            w.pop("scratch", None)
        for t in _doubled(cue) | {prev}:
            w.pop(t, None)
        names = sorted(w)
        p = np.array([w[t] / (1.0 + uses.get(t, 0)) ** 2 * (SAME_FAMILY_FACTOR if FAMILY[t] == FAMILY.get(prev) else 1.0)
                      for t in names], np.float64)
        rng = np.random.default_rng([seed, k])
        t = names[int(rng.choice(len(names), p=p / p.sum()))]
        name = t
        if t in SWEEPS:
            pool = [n for n in SWEEPS[t] if n not in used_presets] or list(SWEEPS[t])
            name = pool[int(rng.integers(len(pool)))]
            used_presets.add(name)
        rows.append({"join": k, "from": a.name, "to": b.name, "type": t, "name": name, "rule": rule,
                     "energy_step_lu": None if step is None else round(step, 2), "bpm": round(bpm, 2),
                     "key_distance": dist, "incoming_cue_fill": cue, "seed": int(seed % 100000) + k})
        uses[t] = uses.get(t, 0) + 1
        prev = t
    for k, r in enumerate(rows):                        # placement fallbacks must keep this set's variety
        near = {rows[j]["type"] for j in (k - 1, k + 1) if 0 <= j < len(rows)}
        r["avoid"] = sorted(near | _doubled(r["incoming_cue_fill"]))
    return rows


# --- rendering ------------------------------------------------------------- #

def _cc0(lib, category: str, min_s: float = 0.0, min_hz: float = 0.0, tag: str | None = None,
         not_source: str | None = None) -> list:
    """CC0 sounds of a category (docs/SOUND-LIBRARY.md), never an uncertain file."""
    return [e for e in lib.entries_for(category) if e.license == "CC0-1.0" and not e.uncertain
            and e.duration_s >= min_s and e.centroid_hz >= min_hz and (not tag or tag in e.tags)
            and e.source != not_source]


def _scratch(bar_n: int, bpb: int, rate: int, seed: int, lib) -> tuple:
    style = SCRATCH_STYLES[seed % len(SCRATCH_STYLES)]
    pool = (_cc0(lib, "snare", 0.3, 2000.0) + _cc0(lib, "clap", 0.3, 2000.0)) if lib else []
    rng = np.random.default_rng(seed)
    src = lib.load(pool[int(rng.integers(len(pool)))], rate) if pool else F._synth_hit("snare", rate, rng)
    y = sounds.scratch(src, rate, style, (bar_n / bpb) / rate)      # the song's own beat: tempo-locked
    return FX._finish(np.asarray(y, np.float64)[-bar_n:].T, _SCRATCH_FINISH, rate), f"scratch:{style}"


def _reverse(bar_n: int, bpb: int, rate: int, seed: int, lib) -> tuple:
    pool = _cc0(lib, "reverse", tag="reversed_cymbal", not_source="djai-synth") if lib else []
    if not pool:
        return FX.render_fx("rev_cymbal", bar_n, rate, seed, beats=float(bpb)), "reverse:rev_cymbal"
    e = pool[seed % len(pool)]
    x = np.asarray(lib.load(e, rate), np.float64)
    # the crash's attack, reversed, is a hard stop 20 ms before the file ends (36 -> 37: a click
    # ahead of the bar line): the swell runs up to the one and leaves through a short fade instead
    loud = np.flatnonzero(np.abs(x).max(axis=1) >= REV_STOP_REL * np.abs(x).max())
    x = x[:loud[-1] + 1][-bar_n:].copy()
    q = min(len(x), int(REV_END_FADE_S * rate))
    x[-q:] *= np.cos(0.5 * np.pi * np.arange(1, q + 1) / q)[:, None] ** 2
    x = np.vstack((np.zeros((bar_n - len(x), 2)), x))      # crop: the swell's end lands on the one
    return FX._finish(x.T, _REV_FINISH, rate), f"reverse:{e.name}"


def render_effect(etype: str, name: str, bar_n: int, bpb: int, rate: int, seed: int, music_ref) -> tuple:
    """(pcm, reported name, meta for ``fills.place_fill``): ends on its last frame, at most
    one bar (``bar_n`` frames of ``bpb`` beats, the outgoing song's own, DJAI-073/076)."""
    bpb = max(1, int(bpb))
    beat_s = (bar_n / bpb) / rate
    lib = F.default_library()
    if etype in ROLLS:
        L = 4.0 if bpb >= 4 and 4 * beat_s <= ROLL_MAX_S else (2.0 if bpb >= 2 else 1.0)
        pcm, meta = F.make_fill(ROLLS[etype], beat_s, rate, length_beats=L, seed=seed, library=lib,
                                music_ref=music_ref)
        return pcm, etype, meta
    beats = float(bpb)
    if etype == "scratch":
        pcm, name = _scratch(bar_n, bpb, rate, seed, lib)
        beats = len(pcm) / (bar_n / bpb)
    elif etype == "reverse":
        pcm, name = _reverse(bar_n, bpb, rate, seed, lib)
    elif etype == "downlifter":
        pcm, name = FX.render_fx(_DOWN, bar_n, rate, seed, beats=beats), f"downlifter:{_DOWN.name}"
    else:
        n, beats = (bar_n // 2, bpb / 2) if etype == "sucker" else (bar_n, beats)
        pcm = FX.place_fx(FX.render_fx(name, n, rate, seed, beats=beats), music_ref, rate)
    return pcm, name, {"frames": len(pcm), "length_beats": beats, "kind": "sweep"}


def effect_for(decks, cuts, join: int, bar_n: int, rate: int, music_ref, bpb: int, riser: str = "") -> tuple:
    """The hook at the riser call in ``mix.render``: ``fx.sweep_for``'s (pcm, preset-like
    object with ``.name``), plus the keys ``place_join_effect`` reads from the riser record."""
    row = plan_effects(decks, cuts)[join]
    if riser:       # the shape asks for a riser: never the picker's roll, reverse or scratch
        row = {**row, "type": riser, "name": SWEEPS[riser][row["seed"] % len(SWEEPS[riser])], "rule": "shape"}
    pcm, name, meta = render_effect(row["type"], row["name"], bar_n, bpb, rate, row["seed"], music_ref)
    return pcm, SimpleNamespace(name=name), {"fx": {**row, "name": name}, "fx_meta": meta}


# --- placement ------------------------------------------------------------- #

FX_TARGET_MARGIN_DB = 1.5 # risers/sweeps aimed this far over fills.AUDIBLE_TARGET_DB (limiter/ramps)
RISER_TRIES = 5           # riser presets tried (the chosen one first) until one is audible
FX_BURST_MAX_DB = 8.0     # a placed effect is pulled back to this ``fills.burst_db``; the critic reports from 9
FX_BURST_STEP_DB = 0.5
FX_FULLBAND_MARGIN_DB = 2.0   # the critic's ``fx_dominant`` starts at FULLBAND_MAX_DB + 3
FX_BURST_MAX_CUT_DB = 12.0


def _cap_burst(out: np.ndarray, a0: int, end: int, added: np.ndarray, bar: int, rate: int) -> tuple[np.ndarray, float]:
    """Audible is not enough: pull a placed effect (``added``, already in ``out[a0:end]``) back until it no longer
    bursts out of the bars before it (``fills.burst_db``), nor, with the cue fill already under it, takes the last half
    beat over ``fills.FULLBAND_MAX_DB`` as ``ears.fxcheck`` hears it. Returns the effect as left in ``out`` and the dB taken."""
    def fullband(x: np.ndarray) -> float:
        n = bar // 8
        pw, pr = _band_power(x[-n:], rate), np.mean([_band_power(x[-n - k * bar:-k * bar], rate) for k in (1, 2)], axis=0)
        return 10 * np.log10((np.maximum(pw - pr, 0.0).sum() + 1e-14) / (pr.sum() + 1e-14))
    start = max(0, end - 2 * bar - rate)
    mono = np.asarray(out[start:end], np.float64).mean(axis=1)
    fx = np.zeros(end - start)
    fx[max(0, a0 - start):] = np.asarray(added, np.float64).mean(axis=1)[max(0, start - a0):]
    take = 0.0
    while take < FX_BURST_MAX_CUT_DB:
        x = mono - (1.0 - 10 ** (-take / 20)) * fx
        b = burst_db(x, len(x), bar, rate)
        if b is None or (b <= FX_BURST_MAX_DB and fullband(x) <= FULLBAND_MAX_DB + FX_FULLBAND_MARGIN_DB):
            break
        take += FX_BURST_STEP_DB
    if take:
        out[a0:end] -= ((1.0 - 10 ** (-take / 20)) * added).astype(out.dtype)
    return added * 10 ** (-take / 20), take


def _place_riser(out: np.ndarray, rz: dict, rate: int) -> dict:
    """Place one join riser so it lands audible but not dominant (as ``ears.fxcheck``
    hears it, on the global grid's bars and beats: a slow song's native bar is 2 of
    them): the chosen preset first, then the other ``mix_last_bar`` presets from
    the brightest down (a dark whoosh over a chorus whose mids are thinning cannot
    reach +5 dB in its band under the full-band cap: 34 -> 36 measured -5.9 dB), each
    tried on a copy of the last bars; the first audible one is placed, else the one
    with the best novelty SNR. Returns the riser report row (``added`` = the placed
    pcm, for the lift guard)."""
    end, bpb, rdb = rz["end"], rz["bpb"], rz["rdb"]
    bar_n, beat = rz["grid_bar"], rz["grid_bar"] / rz["grid_beats"]
    n = len(rz["pcm"])
    meta = {"frames": n, "length_beats": n / beat, "kind": "sweep"}
    first = PRESET_BY_NAME.get(rz["preset"])
    fam = CONTEXT_FAMILIES["mix_last_bar"]
    others = sorted((p for p in PRESETS if p.family in fam and p is not first),
                    key=lambda p: (-p.bright, p.name))
    cands = ([first] if first else []) + others[:max(0, RISER_TRIES - 1)]
    a0 = max(0, end - 2 * bar_n - n)
    kw = dict(rate=rate, target_db=float(np.clip(AUDIBLE_TARGET_DB + FX_TARGET_MARGIN_DB + rdb, 0, 12)),
              fullband_max_db=FULLBAND_MAX_DB + min(0.0, rdb))

    def expect_of(buf, e):
        return [np.array(buf[e - k * bar_n - n:e - k * bar_n]) for k in (1, 2) if e - k * bar_n - n >= 0] or None

    def score(r):
        nov = ((r.get("audibility") or {}).get("novelty") or {})
        return min(nov.get("region_snr_db", -99.0), nov.get("phone_region_snr_db", -99.0))
    best = None
    for k, pr in enumerate(cands):
        pcm = rz["pcm"] if k == 0 else place_fx(render_fx(pr, n, rate, rz["seed"], beats=float(bpb)),
                                                 rz["ref"], rate)
        scratch = np.array(out[a0:end], np.float32)
        r = place_fill(scratch, (pcm, meta),
                       end - a0, -15.0 + rdb, None, expect=expect_of(scratch, end - a0), **kw)
        cand = (bool(r.get("audible")), score(r), -k, pr.name, pcm)
        if best is None or cand[:3] > best[:3]:
            best = cand
        if r.get("audible"):
            break
    _, _, _, name, pcm = best
    before = np.array(out[a0:end], np.float32)
    r = place_fill(out, (pcm, meta), end,
                   -15.0 + rdb, None, expect=expect_of(out, end), **kw)
    added, burst_cut = _cap_burst(out, a0, end, np.array(out[a0:end], np.float32) - before, bar_n, rate)
    return {"end_s": round(end / rate, 2), "preset": name, "gain_db": r.get("gain_db"),
            "limit": r.get("limit"), "audible": r.get("audible"), "tried": k + 1, "burst_cut_db": burst_cut,
            "novelty_snr_db": score(r), **({"override_db": rdb} if rdb else {}),
            "added": (a0, added)}


def _place_effect(out: np.ndarray, rz: dict, rate: int) -> dict:
    """``_place_riser``'s rule for the effects outside its preset families: the chosen
    effect, then ``FALLBACKS`` that do not repeat a neighbour, each tried on a copy of the
    last bars; the first audible one is placed, else the one with the best novelty SNR."""
    end, bar_n, bpb, rdb, row = rz["end"], rz["bar_n"], rz["bpb"], rz["rdb"], rz["fx"]
    kw = dict(rate=rate, target_db=float(np.clip(AUDIBLE_TARGET_DB + FX_TARGET_MARGIN_DB + rdb, 0, 12)),
              fullband_max_db=FULLBAND_MAX_DB + min(0.0, rdb))
    cands = [row["type"]] + [t for t in FALLBACKS if t != row["type"] and t not in row["avoid"]]

    def place(buf, e, pcm, meta):
        n = len(pcm)
        # compare on the global grid, as the critic hears it (a slow song's native bar is 2 of them)
        grid = rz.get("grid_bar", bar_n)
        exp = [np.array(buf[e - k * grid - n:e - k * grid]) for k in (1, 2) if e - k * grid - n >= 0] or None
        return place_fill(buf, (pcm, meta), e, float(meta.get("level_db", -15.0)) + rdb, None, expect=exp, **kw)

    def score(r):
        nov = (r.get("audibility") or {}).get("novelty") or {}
        return min(nov.get("region_snr_db", -99.0), nov.get("phone_region_snr_db", -99.0))
    best = None
    a0 = max(0, end - 3 * bar_n)
    for k, t in enumerate(cands[:RISER_TRIES]):
        if k == 0:
            pcm, name, meta = rz["pcm"], rz["preset"], rz["fx_meta"]
        else:
            pick = SWEEPS[t][row["join"] % len(SWEEPS[t])] if t in SWEEPS else t
            pcm, name, meta = render_effect(t, pick, bar_n, bpb, rate, row["seed"], rz["ref"])
        r = place(np.array(out[a0:end], np.float32), end - a0, pcm, meta)
        cand = (bool(r.get("audible")), score(r), -k, pcm, name, meta)
        if best is None or cand[:3] > best[:3]:
            best = cand
        if r.get("audible"):
            break
    _, _, _, pcm, name, meta = best
    before = np.array(out[a0:end], np.float32)
    r = place(out, end, pcm, meta)
    added, burst_cut = _cap_burst(out, a0, end, np.array(out[a0:end], np.float32) - before, rz.get("grid_bar", bar_n), rate)
    return {"end_s": round(end / rate, 2), "preset": name, "gain_db": r.get("gain_db"), "limit": r.get("limit"),
            "audible": r.get("audible"), "tried": k + 1, "burst_cut_db": burst_cut, "novelty_snr_db": score(r),
            **({"override_db": rdb} if rdb else {}), "added": (a0, added)}


def place_join_effect(out: np.ndarray, rz: dict, rate: int) -> dict:
    """Level one chosen effect under the music and record it (``row['effect']``)."""
    if rz["fx"]["type"] in RISER_PATH:
        row = _place_riser(out, rz, rate)
    else:
        row = _place_effect(out, rz, rate)
    fx = rz["fx"]
    row["effect"] = {**{k: v for k, v in fx.items() if k not in ("avoid", "seed", "name", "type")},
                     "chosen": fx["type"], "type": effect_type(row["preset"]), "sound": row["preset"],
                     "end_s": row["end_s"], "audible": row.get("audible"), "novelty_snr_db": row["novelty_snr_db"]}
    return row
