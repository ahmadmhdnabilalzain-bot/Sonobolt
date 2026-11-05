"""Tempo relations of a set: half/double-time frames and each song's entry and exit tempo (DJAI-053, 076)."""
from __future__ import annotations

from typing import NamedTuple

import numpy as np

from .. import SAMPLE_RATE
from .deck import INTRO_BARS, Deck, bar_beats, bar_bpm, bar_scale, cue_bar, vbar

def join_relation(a: float, b: float, max_gap: float = 10.0, slack: float = 0.05
                  ) -> tuple[float, str]:
    """Best tempo relation of a blend a -> b: (gap, mode). ``direct`` = |a - b|;
    ``double`` = the outgoing a is the slow song, |2a - b| (a played in b's frame);
    ``half`` = the incoming b is the slow song, |a - 2b|. Gaps are measured in the
    fast frame (as ``setplan.bpm_gap``); a direct join within ``max_gap`` always wins."""
    direct = abs(a - b)
    if direct <= max_gap + slack:
        return direct, "direct"
    return min([(direct, "direct"), (abs(2 * a - b), "double"), (abs(a - 2 * b), "half")],
               key=lambda o: (o[0], o[1] != "direct"))


def double_bars(d: "Deck", intro_scale: int, body_scale: int) -> "Deck":
    """Deck ``d`` with its intro (native bars < 8) and/or body (bars >= 8) split into
    half bars, each played as one bar of the fast song (scale 2). The slow song's
    downbeat therefore always starts an (odd-numbered, counted from 1) fast bar: its
    4-bar phrase is the fast song's 8-bar phrase. Every bar splits at its midpoint
    (beat 3 of a 4-beat bar), so each half holds as many fast beats as the native
    bar has slow beats (``bar_beats``). Audio arrays and the ``info`` dict are shared
    with ``d`` (render's info writes reach the caller)."""
    from dataclasses import replace
    bf = [int(b) for b in d.bar_frames]
    frames, scale, bmap = [], [], []
    for k in range(len(bf) - 1):
        s = intro_scale if k < INTRO_BARS else body_scale
        bmap.append(len(frames))
        frames.append(bf[k])
        if s == 2 and bf[k + 1] - bf[k] >= 2:
            frames.append(bf[k] + (bf[k + 1] - bf[k] + 1) // 2)
            scale += [2, 2]
        else:
            scale.append(1)
    bmap.append(len(frames))
    frames.append(bf[-1])
    return replace(d, bar_frames=frames, bar_scale=scale, bar_map=bmap,
                   exit_bar=None if d.exit_bar is None else bmap[min(d.exit_bar, len(bmap) - 1)])


def tempo_frames(decks: list["Deck"], max_gap: float = 10.0,
                 bpms: list[tuple[float, float]] | None = None,
                 allow_cuts: bool = False, short_joins: dict[int, str] | None = None
                 ) -> tuple[list["Deck"], list[dict]]:
    """Decks re-barred for half/double-time joins, plus one record per join.

    The slow side of a ``double``/``half`` join plays in the fast song's frame (its
    beat grid doubled, as a DJ doubles a hip-hop track's grid to mix it with house).
    Frames chain along the set: a slow song blended directly with another slow
    song puts that one in the fast frame too, so the frame never switches inside a
    song and ``tempo`` stays continuous (``whole_deck``). Only if that would need a
    4x frame (a set drifting through two doublings) does each deck switch frame at
    its cue instead (``regions``: a ``double`` join doubles the outgoing deck's body,
    a ``half`` join the incoming deck's intro; tempo is continuous in real time but
    reads as a 2x step in ``tempo``). Raises ValueError for a join > ``max_gap`` in
    every relation. ``bpms``: per deck (entry, exit) native BPM; a join compares the
    outgoing song's exit tempo with the incoming song's entry tempo (default: ``bpm``).

    ``allow_cuts``: a join no relation can blend, across different meters (a 3-beat
    bar cannot lie on a 4-beat bar without a third of stretch), or in ``short_joins``
    (join index -> why: a deck too short to blend, see ``plan``) becomes a tempo cut
    (``mode`` 'cut', see ``plan``) instead of a ValueError or a stretched blend; a cut
    ends the frame chain (each side keeps its own frame)."""
    bpms = bpms or [(d.bpm, d.bpm) for d in decks]
    joins = []
    for k, (a, b) in enumerate(zip(decks, decks[1:])):
        ao, bi = bpms[k][1], bpms[k + 1][0]
        gap, mode = join_relation(ao, bi, max_gap)
        meter = a.beats_per_bar != b.beats_per_bar
        short = (short_joins or {}).get(k)
        if allow_cuts and (gap > max_gap + 0.05 or meter or short):
            joins.append({"from": a.name, "to": b.name, "mode": "cut", "gap_bpm": round(abs(ao - bi), 2),
                          "best_relation": mode, "best_relation_gap_bpm": round(gap, 2),
                          "reason": short or (f"different meters ({a.beats_per_bar} vs {b.beats_per_bar} beats per bar)"
                                              if meter and gap <= max_gap + 0.05 else
                                              f"{abs(ao - bi):.1f} BPM apart (best relation {mode}: {gap:.1f})")})
            continue
        if gap > max_gap + 0.05:
            raise ValueError(f"{a.name}→{b.name}: {abs(ao - bi):.1f} BPM apart (exit {ao:.1f} -> "
                             f"entry {bi:.1f}; half/double: {min(abs(2 * ao - bi), abs(ao - 2 * bi)):.1f}); "
                             f"blending allows at most {max_gap:g} BPM")
        if mode != "direct" and meter:
            # a 3/4 slow bar is 1.5 bars of a 4/4 fast song: no phrase-aligned mapping
            raise ValueError(f"{a.name}→{b.name}: half/double-time blend needs the same meter "
                             f"({a.beats_per_bar} vs {b.beats_per_bar} beats per bar)")
        joins.append({"from": a.name, "to": b.name, "mode": mode, "gap_bpm": round(gap, 2)})
    e = [0]
    for j in joins:
        e.append(e[-1] + (1 if j["mode"] == "half" else -1 if j["mode"] == "double" else 0))
    # a tempo cut ends the frame chain: every blend-connected run is normalised on its own
    seg0 = 0
    for k in range(len(decks)):
        if k == len(decks) - 1 or joins[k]["mode"] == "cut":
            lo = min(e[seg0:k + 1])
            e[seg0:k + 1] = [x - lo for x in e[seg0:k + 1]]
            seg0 = k + 1
    policy = "whole_deck" if max(e) <= 1 else "regions"
    if policy == "whole_deck":
        frames = [(2 ** x, 2 ** x) for x in e]
    else:
        frames = [(2 if i > 0 and joins[i - 1]["mode"] == "half" else 1,
                   2 if i < len(decks) - 1 and joins[i]["mode"] == "double" else 1)
                  for i in range(len(decks))]
    out = []
    for d, (si, sb) in zip(decks, frames):
        d.info.pop("tempo_frame", None)          # stale from an earlier revise round
        if si == sb == 1:
            out.append(d)
            continue
        out.append(double_bars(d, si, sb))
        d.info["tempo_frame"] = {"native_bpm": d.bpm, "policy": policy,
                                 "intro_bars_per_native_bar": si, "body_bars_per_native_bar": sb,
                                 "note": "2 = each native bar plays as 2 bars of the fast frame"}
    for k, j in enumerate(joins):
        fa, fb = frames[k][1], frames[k + 1][0]
        ao, bi = bpms[k][1], bpms[k + 1][0]
        if j["mode"] == "cut":
            j.update({"policy": policy, "exit_entry_bpm": [round(ao, 2), round(bi, 2)],
                      "frame_bpm": [round(ao * fa, 2), round(bi * fb, 2)], "meet_bpm": None,
                      "slow_song": None})
            continue
        j.update({"policy": policy, "exit_entry_bpm": [round(ao, 2), round(bi, 2)],
                  "frame_bpm": [round(ao * fa, 2), round(bi * fb, 2)],
                  "meet_bpm": round((ao * fa + bi * fb) / 2, 3),
                  "slow_song": decks[k].name if j["mode"] == "double" else
                  decks[k + 1].name if j["mode"] == "half" else None})
    return out, joins


def native_tempo(d: "Deck", rate: int = SAMPLE_RATE) -> np.ndarray:
    """Tempo of every bar of ``d`` as recorded (its own length), in that bar's frame
    (x ``bar_scale``), counting a re-barred bar's beats against the deck's typical bar.
    A bar within 2 frames of the length ``d.bpm`` implies reads exactly ``d.bpm`` (a
    steady grid stays steady). If the bars do not fit ``rate`` at all (more than 25 %
    off ``d.bpm``: synthetic decks at another rate), lengths are read relative to the
    deck's median bar instead."""
    bf = np.asarray(d.bar_frames, np.float64)
    L = np.diff(bf)
    if len(L) == 0 or d.bpm <= 0:
        return np.full(len(L), float(d.bpm))
    sc = np.array([bar_scale(d, k) for k in range(len(L))], np.float64)
    nl = np.maximum(L * sc, 1.0)                     # native-bar-equivalent length
    bpb = d.beats_per_bar
    ref = rate * 60.0 * bpb / d.bpm                  # native bar length at d.bpm
    typ = float(np.median(nl[:-1] if len(nl) > 2 else nl))
    if not 0.75 < typ / ref < 1.25:
        ref = typ
    nb = np.clip(np.round(bpb * nl / ref), 1, 2 * bpb)
    per_beat = nl / nb                                # native frames per beat
    t = d.bpm * (ref / bpb) / per_beat
    t[np.abs(per_beat * bpb - ref) <= 2.0] = d.bpm
    return t * sc


def entry_exit_bpm(d: "Deck", overlap: int = 8, rate: int = SAMPLE_RATE) -> tuple[float, float]:
    """(entry, exit) native BPM of a prepared deck: median tempo of the 8 bars after
    the intro (the song at the incoming cue) and of the last ``overlap`` bars before
    its exit (the outgoing overlap of the mix window). ``d.bpm_in``/``bpm_out`` win
    when set. A song that speeds up (Tití Me Preguntó: 103 -> 111 BPM) is joined at
    the tempo actually played at each end."""
    nat = native_tempo(d, rate) / np.array([bar_scale(d, k) for k in range(len(d.bar_frames) - 1)] or [1])
    def med(a, b):
        seg = nat[max(0, a):max(0, min(b, len(nat)))]
        return float(np.median(seg)) if len(seg) else float(d.bpm)
    c = cue_bar(d)
    b_in = d.bpm_in if d.bpm_in is not None else med(c, vbar(d, INTRO_BARS + 8))
    e = d.exit_bar if d.exit_bar is not None else len(d.bar_frames) - 1
    b_out = d.bpm_out if d.bpm_out is not None else med(e - overlap, e)
    return b_in, b_out


class BarMap(NamedTuple):
    """The set's global bars, from the plan."""
    lens: np.ndarray             # frames of every global bar
    gbeats: np.ndarray           # beats of every global bar
    gratio: np.ndarray           # the DJ's pitch per global bar, chained across handovers
    pitch_decks: list[dict]      # per deck: its pitch per bar (1 = native)
    beat_warnings: list[dict]    # bars where two decks disagree on the beat count
    bounds: np.ndarray           # output frame of every global bar line


def build_bar_map(decks: list[Deck], p: dict, cuts: list[bool], bridges: list, overlap: int, rate: int) -> BarMap:
    """Global bar lengths and beats, and the DJ's chained pitch, for ``render``."""
    tempo = p["tempo"]
    # global bar lengths: native bars are copied exactly, others follow the tempo
    lens = np.zeros(len(tempo), dtype=np.int64)
    owner_native = {}
    gbeats = np.zeros(len(tempo), dtype=np.int64)    # beats of every global bar
    gratio = np.zeros(len(tempo))
    beat_warnings = []
    for i, d in enumerate(decks):
        first, _ = p["spans"][i]
        for j in range(p["counts"][i]):
            g = p["starts"][i] + j
            src_len = d.bar_frames[first + j + 1] - d.bar_frames[first + j]
            nbt = bar_beats(d, first + j, rate)
            if gbeats[g] and gbeats[g] != nbt:
                beat_warnings.append({"global_bar": int(g), "deck": d.name, "beats": nbt,
                                      "other_beats": int(gbeats[g])})
            else:
                gbeats[g] = nbt
            rr = p["ratio"][i][j] if "ratio" in p else np.nan
            if np.isfinite(rr):
                # solo bar: its own recorded length / the plan ratio (1 = native copy)
                lens[g] = src_len if rr == 1.0 else int(round(src_len / rr))
            elif abs(tempo[g] - (p["native_tempo"][i][j] if "native_tempo" in p else bar_bpm(d, first + j))) < 1e-9:
                owner_native.setdefault(g, src_len)
            elif not lens[g]:
                # overlap bar at the meet tempo; a 3/5/6-beat bar (re-barred song) is
                # warped as that many beats
                lens[g] = int(round(rate * 60.0 * nbt / tempo[g]))
    for g, L in owner_native.items():
        if lens[g] == 0:
            lens[g] = L
    for k, br in enumerate(bridges):
        if br:
            g = p["starts"][k + 1] - len(br.bar_lens)
            lens[g:g + len(br.bar_lens)] = br.bar_lens
            gbeats[g:g + len(br.bar_lens)] = br.beats
    # DJ pitch per global bar, chained across handovers: each deck's pitch (1 = native,
    # constant in overlaps) scaled so the curve is continuous where the next deck takes
    # over (the tempo is: both decks hold the meet tempo). Steps = the DJ's pitch moves.
    pitch_decks = []
    if "pitch" in p:
        K = 1.0
        for i in range(len(decks)):
            pi = np.asarray(p["pitch"][i], float)
            cut_in = i > 0 and cuts[i - 1]
            ov_in = int(p["join_overlap"][i - 1]) if i > 0 and "join_overlap" in p else overlap
            if i > 0:
                prev_pi = np.asarray(p["pitch"][i - 1], float)
                K *= prev_pi[-1] / pi[0 if cut_in else ov_in - 1]
            g0, n = p["starts"][i], p["counts"][i]
            j0 = ov_in if (i > 0 and not cut_in) else 0   # the overlap belongs to the outgoing deck
            gratio[g0 + j0:g0 + n] = K * pi[j0:n]
            pitch_decks.append({"name": decks[i].name, "global_bar": int(g0),
                                "pitch": [round(float(x), 5) for x in pi]})
        for k, br in enumerate(bridges):
            if br:     # no song's pitch moves in a bridge: the DJ ratio holds, the tempo is the bridge's
                g = p["starts"][k + 1] - len(br.bar_lens)
                gratio[g:g + len(br.bar_lens)] = gratio[g - 1]
    bounds = np.concatenate(([0], np.cumsum(lens)))
    return BarMap(lens, gbeats, gratio, pitch_decks, beat_warnings, bounds)
