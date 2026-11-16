"""The plan: every deck bar on a global bar and a tempo; which joins blend, cut or bridge."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .. import SAMPLE_RATE
from ..fills import AUDIBLE_TARGET_DB, JOIN_FULLBAND_MAX_DB, SWEEP_LEVEL_DB, place_fill
from ..fx import sweep_for
from ..intro import source_bar_to_prepared
from ..loudness import rms_db
from ..transition_fx import FX_TARGET_MARGIN_DB
from .deck import FIXED_BLEND, INTRO_BARS, TEMPO_CUT, Deck, Shape, bar_beats, bar_scale, cue_bar, vbar
from .tempo import entry_exit_bpm, native_tempo, tempo_frames

FLAT_GAP_PCT = 3.0     # up to this tempo gap the incoming song is simply native from its line on
FLAT_RAMP_BARS = 8     # over it, its first bars ease back to native


def add_outro(deck: Deck, timeline: dict, chorus3_end_source_bar: int, rate: int) -> None:
    """Cut after chorus 3 and append the intro bed as an 8-bar outro (DJAI-022..024)."""
    cut_bar = source_bar_to_prepared(timeline, chorus3_end_source_bar)
    cut = deck.bar_frames[cut_bar]
    bar_len = deck.bar_frames[cut_bar] - deck.bar_frames[cut_bar - 1]
    body = deck.mix[:cut].copy()
    vocals = deck.vocals[:cut].copy()
    # sweep in the second half of chorus 3's final bar, from the song's own drums
    # half-bar sweep from the FX bank ending exactly at the cut (DJAI-022/058)
    lift, preset = sweep_for("outro_start", bar_len, rate, body[cut - bar_len:cut],
                             seed=len(deck.name), half_bar=True,
                             beats_per_bar=deck.beats_per_bar)
    # levelled like the fills: audible over what the groove led the ear to expect
    # (the same half bar 1-2 bars earlier), under the music overall
    n = len(lift)
    expect = [np.array(body[cut - k * bar_len - n:cut - k * bar_len]) for k in (1, 2)
              if cut - k * bar_len - n >= 0]
    sweep_info = place_fill(body, (lift, {"frames": n, "length_beats": deck.beats_per_bar / 2,
                                          "kind": "sweep"}), cut, SWEEP_LEVEL_DB, None, rate=rate,
                            hp_hz=0.0, expect=expect or None, target_db=AUDIBLE_TARGET_DB + FX_TARGET_MARGIN_DB,
                            fullband_max_db=JOIN_FULLBAND_MAX_DB)
    bed = timeline["bed"].astype(np.float32).copy()
    effect = timeline["bed_effect"].astype(np.float32)
    # level-match the outro bed to the last two bars before the cut, without vocals
    # match the outro to the song as heard (full mix of the last 2 bars) minus 3 dB:
    # the vocal leaves, the groove keeps its energy
    ref = deck.mix[cut - 2 * bar_len:cut]
    out_gain_db = float(np.clip(rms_db(ref) - 3.0 - rms_db(bed), -15.0, 9.0))
    song_peak = float(np.abs(deck.mix[:cut]).max())
    bed_peak = float(np.abs(bed + effect).max())
    if bed_peak > 0:   # the loop may not peak above the original song
        out_gain_db = min(out_gain_db, 20 * np.log10(song_peak / bed_peak) - 1.5)
    g = np.float32(10 ** (out_gain_db / 20))
    bed, effect = bed * g, effect * g
    outro = bed + effect
    # bed enters with a 10 ms fade; the last bar fades to silence inside bar 8
    n_in = int(0.01 * rate)
    outro[:n_in] *= np.linspace(0, 1, n_in)[:, None]
    final_bar = len(bed) - (timeline["bed_offsets"][-1] - timeline["bed_offsets"][-2])
    w = len(bed) - final_bar
    outro[final_bar:] *= np.cos(np.linspace(0, np.pi / 2, w))[:, None]
    # body instruments release over the last 1/8 beat before the cut so the bed's
    # first hit is not summed with the song's; the vocal tail fades over 60 ms
    beat = bar_len // bar_beats(deck, cut_bar - 1, rate)
    r = beat // 8
    inst_tail = body[cut - r:cut] - vocals[cut - r:cut]
    body[cut - r:cut] = vocals[cut - r:cut] + inst_tail * (
        0.5 + 0.5 * np.cos(np.linspace(0, np.pi, r)))[:, None]
    vt = deck.vocals[cut:cut + int(0.06 * rate)]
    vt = vt * np.linspace(1, 0, len(vt))[:, None]
    outro[:len(vt)] += vt
    bed_bars = [cut + o for o in timeline["bed_offsets"][:4]] + \
               [cut + timeline["bed_offsets"][-1] + o for o in timeline["bed_offsets"][:4]]
    deck.mix = np.concatenate((body, outro)).astype(np.float32)
    deck.vocals = np.concatenate((vocals, np.zeros_like(outro)))
    deck.vocals[cut:cut + len(vt)] = vt
    deck.bar_frames = deck.bar_frames[:cut_bar] + bed_bars + [cut + len(bed)]
    deck.vocals = deck.vocals[:len(deck.mix)]
    deck.exit_bar = cut_bar + 8
    deck.info["outro"] = {"cut_prepared_bar": cut_bar, "cut_frame": cut,
                          "bars": 8, "bed_gain_db": out_gain_db, "sweep": preset.name,
                          "sweep_gain_db": sweep_info.get("gain_db"), "sweep_limit": sweep_info.get("limit")}


def _span(i: int, d: Deck, overlap: int, cut_intro: int | None = None) -> tuple[int, int]:
    """Prepared bars [first, end) a deck renders. Incoming decks start so that
    the overlap is always the *last* ``overlap`` intro bars (cue = native bar 8;
    a half-time intro has 16 fast bars, so the overlap is its last 4 native bars).
    ``cut_intro``: it enters with nothing overlapping, this many native intro bars before its line."""
    first = 0 if i == 0 else cue_bar(d) - overlap if cut_intro is None else vbar(d, INTRO_BARS - cut_intro)
    end = d.exit_bar if d.exit_bar is not None else len(d.bar_frames) - 1
    return first, end


def _join_units(out_d: Deck, out_span: tuple[int, int], in_d: Deck, in_span: tuple[int, int],
                overlap: int) -> dict:
    """Bar-line units of one join (DJAI-076), in global (fast) bars: ``out`` = one
    native bar of the outgoing song at its exit (2 for a slow song in the fast
    frame), ``join`` = the slower side's bar (both songs' downbeats fall on it), and
    the bass-knob points ``k4``/``k6`` (overlap-relative bar indices, DJAI-055's
    bars 5 and 7) snapped to ``join`` multiples."""
    uo = bar_scale(out_d, out_span[1] - 1)
    u = max(uo, bar_scale(in_d, in_span[0]))
    r4, r6 = 4 * overlap / 8, round(6 * overlap / 8)
    k4 = int(round(r4)) if u == 1 else int(u * np.floor(r4 / u + 1e-9))
    k6 = int(min(overlap, max(k4 + u, u * np.ceil(r6 / u - 1e-9))))
    return {"out": int(uo), "join": int(u), "k4": max(0, k4), "k6": k6}


def chorus_end_native(d: Deck) -> tuple[int | None, str]:
    """Native prepared bar where the outgoing mix chorus ends, from the edit / exit
    record (independent of ``exit_bar``), and the handover rule: ``chorus_end`` (the
    next song takes over on it) or ``outro`` (an outro bed follows the chorus)."""
    if d.info.get("outro"):
        return int(d.info["outro"]["cut_prepared_bar"]), "outro"
    ex = d.info.get("exit") or {}
    if ex.get("prepared_bar") is not None:
        return int(ex["prepared_bar"]), "chorus_end"
    if d.bar_map and d.exit_bar is not None:
        return (d.bar_map.index(d.exit_bar) if d.exit_bar in d.bar_map else None), "chorus_end"
    return d.exit_bar, "chorus_end"


def _shapes_of(decks: list[Deck], techniques: list[Shape] | None, cuts: list[bool], overlap: int) -> list[Shape]:
    """Each join's shape as the plan can play it: a blend the tempo or a short deck turned into a cut is a tempo cut."""
    wanted = techniques or [FIXED_BLEND] * (len(decks) - 1)
    return [TEMPO_CUT if c and not s.no_overlap else s if s.overlap == 0 or s.overlap else replace(s, overlap=overlap)
            for s, c in zip(wanted, cuts)]


def _deck_curve(i: int, decks: list[Deck], spans: list, cuts: list[bool], jov: list[int], joins: list[dict],
                bpms: list[tuple[float, float]], n: int, ramp: int, flat: bool, rate: int) -> tuple:
    """One deck through the plan: (ratio per bar, NaN in overlaps; the DJ's pitch per bar; reported tempo per bar;
    recorded tempo per bar; its ramps). Fills in the join's ``meet_bpm``."""
    d, first = decks[i], spans[i][0]
    # blend joins only: a tempo cut leaves both songs at their own tempo
    incoming, outgoing = i > 0 and not cuts[i - 1], i < len(decks) - 1 and not cuts[i]
    ov_in, ov_out = jov[i - 1] if incoming else 0, jov[i] if outgoing else 0
    need = max(1, ov_in + ov_out)
    if n < need:
        raise ValueError(f"{d.name}: only {n} bars between entry and exit; needs at least {need}")
    nat_all = native_tempo(d, rate)
    nat = nat_all[first:first + n]
    if len(nat) < n:
        nat = np.concatenate((nat, np.full(n - len(nat), nat[-1] if len(nat) else d.bpm)))
    sc = np.array([bar_scale(d, first + j) for j in range(n)], dtype=np.float64)
    r = np.ones(n)
    fixed = np.full(n, np.nan)                   # overlap bars: one meet tempo
    in_end = ov_in                               # first bar after the incoming overlap
    info = {"in": 0, "out": 0, "hold_from": None}
    if incoming:
        prev = decks[i - 1]
        pl = spans[i - 1][1] - 1                  # previous deck's last overlap bar
        out_bpm = bpms[i - 1][1] * bar_scale(prev, pl)
        meet = out_bpm if flat else (out_bpm + bpms[i][0] * sc[0]) / 2   # fast frame
        fixed[:ov_in] = meet
        r_in = meet / (bpms[i][0] * sc[min(ov_in, n - 1)])   # ratio leaving the overlap
        joins[i - 1]["meet_bpm"] = round(meet, 3)
    if outgoing and not flat:
        nxt = decks[i + 1]
        meet_out = (bpms[i][1] * sc[n - 1] + bpms[i + 1][0] * bar_scale(nxt, spans[i + 1][0])) / 2
        fixed[n - ov_out:] = meet_out
        r_out = meet_out / (bpms[i][1] * sc[n - 1])
        hold = d.info.get("tempo_hold_bar")
        hold = n - ov_out if hold is None else min(max(vbar(d, hold) - first, in_end), n - ov_out)
        r[hold:] = r_out
        info["hold_from"] = int(hold)
    # incoming return ramp, then outgoing approach ramp; split the room if both
    room_end = info["hold_from"] if info["hold_from"] is not None else n - ov_out
    room = max(0, room_end - in_end)
    if flat:          # no ride: the song is native from its line on, a short ramp only over a real gap
        in_r = min(FLAT_RAMP_BARS, room) if incoming and abs(r_in - 1.0) > FLAT_GAP_PCT / 100 else 0
        out_r = 0
    else:
        in_r = min(ramp, room // 2 if outgoing else room) if incoming else 0
        out_r = min(ramp, room - in_r) if outgoing else 0
    if incoming and in_r:
        r[in_end:in_end + in_r] = r_in + (1.0 - r_in) * (np.arange(1, in_r + 1) / (in_r + 1))
    if outgoing and out_r:
        r0 = info["hold_from"] - out_r
        r[r0:info["hold_from"]] = 1.0 + (r_out - 1.0) * (np.arange(1, out_r + 1) / (out_r + 1))
    info.update(**{"in": int(in_r), "out": int(out_r)})
    if d.bar_scale:
        info["bar_scale"] = {"intro": bar_scale(d, 0), "body": bar_scale(d, cue_bar(d))}
    # the DJ's pitch on this deck per bar (1 = native), constant through each overlap
    pitch = r.copy()
    if incoming:
        pitch[:ov_in] = meet / (bpms[i][0] * sc[:ov_in])
    if outgoing and not flat:
        pitch[n - ov_out:] = meet_out / (bpms[i][1] * sc[n - ov_out:])
    r = np.where(np.isnan(fixed), r, np.nan)
    # reported tempo: the song's recorded tempo (5-bar median: no grid jitter) x ratio
    pad = np.pad(nat, 2, mode="edge")
    smooth = np.median(np.lib.stride_tricks.sliding_window_view(pad, 5), axis=1)
    t = np.where(np.isnan(fixed), smooth * np.nan_to_num(r, nan=1.0), fixed)
    return r, pitch, t, nat, info


def plan(decks: list[Deck], overlap: int = 8, ramp: int = 16,
         max_tempo_gap_bpm: float = 10.0, rate: int = SAMPLE_RATE, allow_cuts: bool = False,
         use_bridges: bool = False, techniques: list[Shape] | None = None, use_bridge_beat: bool = False) -> dict:
    """Assign every deck bar to a global output bar and a tempo (DJAI-053).

    The outgoing song ramps slowly (``ramp`` bars) to the midpoint BPM, arriving
    exactly at the start of its 2nd chorus (``info['tempo_hold_bar']``, prepared
    bar) and holding it through the overlap. The incoming song plays the overlap
    at the midpoint, then ramps slowly back to its own BPM after the transition.

    Entry/exit tempos (``entry_exit_bpm``): a join compares and meets the outgoing
    song's exit tempo (its last ``overlap`` bars) with the incoming song's entry tempo
    (the 8 bars after its intro). Outside the overlaps every bar keeps its own
    recorded tempo times a ratio (``p['ratio']``, NaN in overlap bars): 1 = the bar is
    copied natively; the ramps and the hold move that ratio, so a song's own tempo
    change is carried through (never flattened). Overlap bars play at the meet tempo.

    Half/double time (``tempo_frames``): a join whose best relation is |2a - b| (or
    |a - 2b|) <= ``max_tempo_gap_bpm`` is blended in the fast song's frame. The slow
    song's bars are split in half bars, so one slow bar spans two fast bars, its
    downbeat on a fast downbeat; the midpoint, the overlap (``overlap`` fast bars =
    overlap/2 slow bars), the ramps and every bar-based effect count fast bars.
    ``tempo`` is per global bar in that bar's frame (a 72 BPM song read as 144),
    each song's recorded tempo median-smoothed over 5 bars (the report value; bar
    lengths come from ``ratio``). The re-barred decks are in ``p['decks']``.

    Tempo cut (``allow_cuts``, DJAI-064: every client song plays): a join no tempo
    relation can blend (> ``max_tempo_gap_bpm`` even in half/double time), between
    different meters, or next to a deck too short for its overlaps (a 4-bar hook as
    mix chorus: its outgoing join first, then its incoming one) is not
    beat-matched. Nothing overlaps: the outgoing song plays at its own tempo to its
    mix-out chorus end with a high-pass sweep over its last ``CUT_SWEEP_BARS`` native
    bars, the echo-out and riser on its last bar (all silent at the cut), and the
    incoming song starts exactly there, on the one, at its own tempo, from native
    intro bar ``8 - CUT_INTRO_BARS`` (the last 4-bar phrase of its intro). Neither
    song ramps toward the other; two beats never play at once. ``p['cuts']`` flags
    each join, ``p['join_overlap']`` is its overlap in bars (0 for a cut).

    Bridge (DJAI-091, ``bridge.py``, off by default): with ``use_bridges`` such a join gets a
    generated instrumental bridge in its own global bars, between the same outgoing exit and
    incoming drop (``p['bridges'][k]``); a deck with no stem to build it from keeps the tempo cut.
    Off because the owner heard one as "horrible ... extremely random" (5 Nov 2026): the echo-out
    and drop is the default until a bridge earns its place by ear.

    Bridge beat (DJAI-285/297, ``bridge_beat.py``, off by default): with ``use_bridge_beat`` each tempo cut whose gap the
    bridge beat's design table covers (``bridge_beat.choose_method``) is marked ``joins[k]['bridge_beat']`` with the method
    it would play. The mix renderer does not play it yet: the join renders as the tempo cut and says so (``renders_as``),
    until the owner approves the bridge by ear and its render is wired in.

    ``techniques`` (``lean.chooser``, one ``Shape`` per join): each join gets its own overlap, or none, and no
    deck rides: the outgoing song keeps its own bars to the end, the incoming intro is stretched to them (pitch
    natural, ``p['keep_pitch']``), and the incoming song is native from its line on, after a short ramp
    (``FLAT_RAMP_BARS``) only when the gap is over ``FLAT_GAP_PCT``. ``p['shapes']`` holds the shapes as played.
    """
    if not 4 <= overlap <= 8:
        raise ValueError("overlap must be 4..8 bars")
    # 0.05 BPM slack: the planner works on rounded profile tempos, the decks on
    # the fitted grid tempo (e.g. 97.98 vs 98.0), so a planned 10.0 gap may read 10.02
    bpms = [entry_exit_bpm(d, overlap, rate) for d in decks]
    for d, (bi, bo) in zip(decks, bpms):
        d.info["tempo_in_out"] = {"bpm": round(float(d.bpm), 3), "in": round(bi, 3), "out": round(bo, 3)}
    flat = techniques is not None
    src, short_joins = decks, {k: f"technique {s.technique}" for k, s in enumerate(techniques or []) if s.no_overlap}
    while True:
        decks, joins = tempo_frames(src, max_tempo_gap_bpm, bpms, allow_cuts=allow_cuts, short_joins=short_joins)
        cuts = [j["mode"] == "cut" for j in joins]
        shapes = _shapes_of(src, techniques, cuts, overlap)
        jov = [0 if c else int(s.overlap) for s, c in zip(shapes, cuts)]     # overlap bars per join
        spans = [_span(i, d, jov[i - 1] if i else 0, shapes[i - 1].intro_bars if i and cuts[i - 1] else None)
                 for i, d in enumerate(decks)]
        if not allow_cuts:
            break
        for i, (f, e) in enumerate(spans):
            ov_in, ov_out = jov[i - 1] if i else 0, jov[i] if i < len(jov) else 0
            if e - f < ov_in + ov_out:
                short_joins[i if ov_out else i - 1] = f"{decks[i].name}: {e - f} bars, too short to blend"
                break
        else:
            break
    if any(ov % 2 and j["mode"] not in ("direct", "cut") for ov, j in zip(jov, joins)):
        # a slow bar is 2 fast bars: an odd overlap would start the slow song on beat 3
        raise ValueError(f"half/double-time joins need an even overlap (got {overlap} bars)")
    for d in decks[:-1]:
        if d.exit_bar is None:
            raise ValueError(f"{d.name} has no exit bar")
    for k, j in enumerate(joins):
        # the overlap in each song's own bars (DJAI-076): 8 fast bars = 4 slow bars
        so = bar_scale(decks[k], spans[k][1] - 1)
        si = bar_scale(decks[k + 1], spans[k + 1][0])
        j.update({"transition": "cut" if cuts[k] else "blend",
                  "overlap_fast_bars": jov[k], "overlap_native_bars_out": int(jov[k] // so),
                  "overlap_native_bars_in": int(jov[k] // si),
                  "incoming_intro_native_bars": shapes[k].intro_bars if cuts[k] else INTRO_BARS})
    counts = [e - f for f, e in spans]
    if use_bridge_beat:
        from ..bridge_beat import choose_method      # deferred: the bridge beat imports scipy and its judge
        for k, j in enumerate(joins):
            if cuts[k]:
                m = choose_method(bpms[k][1], bpms[k + 1][0])
                if m.get("bridge"):
                    j["bridge_beat"] = {**m, "renders_as": "tempo_cut",
                                        "why": "bridge_beat.render_bridge is not wired into mix.render yet"}
    # DJAI-091: a tempo cut becomes a generated bridge in its own global bars (bridge.py);
    # a bridge that can't be built leaves the tempo cut, with the reason on the join
    bridges: list = [None] * len(cuts)
    if use_bridges and any(cuts):
        from ..bridge import plan_bridges      # deferred: bridge imports mix.deck, so importing it at module level is a cycle
        bridges = plan_bridges(decks, joins, [c and s.bridge for c, s in zip(cuts, shapes)], bpms, rate)
    starts = [0]
    for k, n in enumerate(counts[:-1]):
        starts.append(starts[-1] + n - jov[k] + (len(bridges[k].bar_lens) if bridges[k] else 0))
    total_bars = starts[-1] + counts[-1]
    tempo = np.zeros(total_bars)
    ramps, ratios, nats, pitches = [], [], [], []
    for i, (d, n) in enumerate(zip(decks, counts)):
        r, pitch, t, nat, info = _deck_curve(i, decks, spans, cuts, jov, joins, bpms, n, ramp, flat, rate)
        ramps.append(info)
        pitches.append(pitch)
        ratios.append(r)
        nats.append(nat)
        g = starts[i]
        seg = tempo[g:g + n]
        # in overlaps both decks agree on the meet tempo by construction
        tempo[g:g + n] = np.where(seg > 0, seg, t[:len(seg)])
    for k, br in enumerate(bridges):
        if br:
            tempo[starts[k + 1] - len(br.tempo):starts[k + 1]] = br.tempo
    return {"starts": starts, "spans": spans, "counts": counts, "tempo": tempo,
            "overlap": overlap, "cuts": cuts, "join_overlap": jov, "bridges": bridges,
            "ramp": ramp, "ramps": ramps, "total_bars": int(total_bars),
            "joins": joins, "decks": decks, "ratio": ratios, "native_tempo": nats,
            "pitch": pitches, "shapes": shapes, "keep_pitch": flat}
