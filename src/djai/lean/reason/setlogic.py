"""Set reasoning: why this order, one pairing at a time. Decides from numbers; no audio is read or rendered.

Every pairing costs the sum of named terms in ``RULES``, each with its source and written reason. The
solver in ``setplan`` minimises the sum over the set. Every song plays. Key alone never blocks: it has no
term here. ``explain`` writes the terms, one plain sentence per pairing, the single worst pair, and what
could not be avoided.

Scale: one tempo step at the 8 % line costs 1. A join the mixer can't blend costs 1000, so their number is settled
first. A join over 8 % it could still blend costs 20, about an energy step 0.14 past its limit: that is the one place
tempo and the energy shape really trade. The other terms choose among what is left.

Limits. These are reasons, not measurements of quality: no listener has rated these costs, and the weights
are judgement with the evidence quoted beside them. Study thresholds rest on 5 sets, with no house or
techno. ``chord_clash`` runs ``music.clash`` on saved other + bass chroma of two 8-bar windows chosen before
the join is planned: no roughness (it read under 7 of its 30 points on 9 rendered joins), no vocal or drums in the chroma, and
the real overlap can differ. It reads ``rub``, not the critic's ``clash``, whose chord part saturates. Chord roots read 71 % right on
outside data, and that global figure is the only confidence used, because the per-song margins are uncalibrated.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

from .. import setplan as sp
from .. import timbre
from ..djedit import chorus_two, song_start_bar
from ..music import chords as ch
from ..music.clash import N_FFT, Passage, clash

log = logging.getLogger(__name__)

FLAT_PCT = 3.0          # a step this small holds flat: no cost
BIG_PCT = 8.0           # over this the beat lets go (same line as chooser.BLEND_MAX_GAP_PCT)
BIG_GAP_COST = 20.0     # over the line but the mixer could still blend it: as dear as an energy step 0.14 past its limit
BIG_PCT_SLOPE = 0.5     # per % past the line: the same move, but a shorter way to fall
CLASH_WEIGHT = 3.0      # a total rub costs three full tempo steps: it settles orders, and rarely buys a big gap
HIGH_CLASH = 50.0       # the same line as music.clash.HIGH_CLASH: at or over this, say the chords rub
CHORD_ROOT = 0.71       # reason.song.CHORD_ROOT: root right on GuitarSet players 03-05, solo guitar. Per-song margins are uncalibrated and refine nothing
CHORD_TRUST = 0.5       # first guess (reason.predict.TRUST_MIN agrees): under this the chords are not used at all
ENERGY_STEP_WEIGHT = 1.0 # the worst small-step reading costs one full tempo step: a preference under the hard limits
TUNING_COST = 1.5       # two songs tuned apart (setplan.TUNING_GAP_CENTS) cost as much as chords that rub at HIGH_CLASH: half a total rub
WORD_BONUS = 0.5        # a preference: worth a sixth of a total rub, so it only settles near-ties
TIMBRE_BONUS = 0.5      # a pair that sounds alike (timbre.similarity 1) costs this much less: same size as a word link, so it
                        # only settles near-ties. No embedding on either song = 0. Author's judgement, not fitted
WINDOW_BARS = 8         # the last 8 bars of the mix chorus and the first 8 of the chorus that opens the song

RULES = {
    "tempo_step": {
        "source": "Transition study 4.8 and 5: 106 of 141 steady seams gap 3 % or less, 14 of 141 over 8 %; "
                  "curators blamed misaligned beats most (Bittner 2017, Knowledge 11).",
        "reason": "Long play climbs in small steps. Up to 3 % holds flat and costs nothing, 3-8 % can be walked. "
                  "Over 8 %, or a join the mixer can't blend, DJs pull the drums and let the beat go, so these "
                  "are kept as few as the songs allow: first the joins the mixer can't blend, then the rest."},
    "chord_clash": {
        "source": "music.clash chord part; Knowledge 2 and 11: pairing outranks the fade and a bass swap does not "
                  "cure a clash; engine plan rule: chords rub, choose another pairing first.",
        "reason": "A clash can't be repaired later, so it is avoided in the order. It weighs less than a big gap: "
                  "key clash drew 0 % of curator complaints where misalignment drew 15 %. Chords under the trust "
                  "line are ignored, so a bad reading can't force an order."},
    "tuning": {
        "source": "Measured on the 52 test songs: most sit within 10 cents of standard pitch, two are over 35 off. The line "
                  "(setplan.TUNING_GAP_CENTS) and the cost are judgement, not heard yet.",
        "reason": "A song tuned between the keys sounds sour over any normally tuned one, even in the same key, and the chords "
                  "above are read in whole semitones, so they can't show it. Such a song costs the same beside every normally "
                  "tuned song: what this buys is that two songs tuned alike are put together, or the odd one opens or closes."},
    "energy_role": {
        "source": "Knowledge 3: small steps, large moves only with a reason; DJAI-071: no calm song right after a "
                  "peak; the client's shape (opening, build, peak, close).",
        "reason": "Each song should sit where the shape needs its energy. A step past the allowed drop or jump costs "
                  "more because a big unprepared step can sound as if another DJ took over."},
    "word_link": {
        "source": "Transition study 6: a shared word across the seam in 6 of 21 3Style seams against chance 0 %; "
                  "long play 1 of 16.",
        "reason": "The same word ending A and starting B links the songs. It is a preference and never a cost: "
                  "little sign of it in long play, and transcripts are noisy."},
    "timbre": {
        "source": "docs/research/deep/tagging-similarity.md: mean Cnn14 embedding cosine as a soft 'sounds like' term. "
                  "Implemented and unit-tested on synthetic vectors; not measured on real songs.",
        "reason": "Songs that sound alike (cosine of mean Cnn14 embeddings, rescaled) blend with less of a jolt, so the "
                  "order prefers them when tempo, chords and energy are otherwise equal. It is a preference only, "
                  "never a block, and songs with no embedding are not affected. The score is heuristic, not a probability."},
}


def _term(name: str, cost: float, says: str, **measured) -> dict:
    return {"name": name, "cost": round(cost, 3), "says": says, **measured}


# ---------------------------------------------------------------- saved analysis

def chord_window(chroma, level_db, beats_per_bar: int) -> dict:
    """One window as plain numbers: other + bass chroma per beat (beats x 12), its level against the song's 95th
    percentile, and the chords ``music.chords`` decodes from them."""
    harm = np.asarray(chroma, float).T
    level = np.asarray(level_db, float)
    dec = ch.decode_chords({"treble": np.log1p(ch.LOG_GAMMA * harm / (harm.max() + 1e-12)),
                            "bass": harm / (harm.max(axis=0, keepdims=True) + 1e-9), "level_db": level},
                           np.arange(harm.shape[1]) % beats_per_bar, beats_per_bar)
    sq = harm ** 2
    return {"states": dec["states"].tolist(), "chroma": np.round(sq / (sq.sum(axis=0, keepdims=True) + 1e-12), 4).T.tolist(),
            "level_db": np.round(level, 1).tolist(), "beats_per_bar": beats_per_bar}


def saved_harmony(track_dir: str | Path) -> dict | None:
    """What the chords do where this song leaves and arrives, from saved analysis; None when there is none.

    The one place that reads it, so ``reason.song.understand`` can replace the body when it merges. Exit: the last
    ``WINDOW_BARS`` of chorus 2. Entry: the first of verse 1, or of chorus 1 when the song opens with it (``djedit``).
    ``structure_features.json`` is written by the structure step; its chroma is other + bass, so no vocal is in it."""
    t = Path(track_dir)
    try:
        f = json.loads((t / "structure_features.json").read_text(encoding="utf-8"))
        st = json.loads((t / "structure.json").read_text(encoding="utf-8"))
        choruses = sorted(st["choruses"], key=lambda c: c["start_bar"])
        end = int(chorus_two(st.get("verse1"), choruses)[0]["end_bar"])
        start = int(song_start_bar(st.get("verse1"), choruses))
        bpb, beat0 = int(f["beats_per_bar"]), f["downbeat_index"]
        harm_db = 10 * np.log10(10 ** (np.asarray(f["beat_db"]["other"], float) / 10) + 10 ** (np.asarray(f["beat_db"]["bass"], float) / 10) + 1e-12)
        harm_db -= np.percentile(harm_db, 95)

        def window(b0: int, b1: int) -> dict:
            bars = range(max(b0, 0), min(b1, int(f["nbars"])))
            chroma = [np.asarray(f["chroma"][b], float).reshape(bpb, 12) for b in bars]
            return chord_window(np.concatenate(chroma), np.concatenate([harm_db[beat0[b]:beat0[b] + bpb] for b in bars]), bpb)
        try:
            from .words import edge_words      # deferred: bound at call time, so a patched words.* is the one used
            exit_words, entry_words = edge_words(t, end, start)
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            log.info("no words for %s: %s", t.name, type(exc).__name__)
            exit_words, entry_words = [], []
        return {"exit": window(end - WINDOW_BARS, end), "entry": window(start, start + WINDOW_BARS), "confidence": CHORD_ROOT,
                "exit_bar": end, "entry_bar": start, "track_dir": str(t), "exit_words": exit_words, "entry_words": entry_words,
                "method": "saved other + bass chroma; chords decoded per beat; confidence is the global root accuracy on outside data"}
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        log.info("no saved harmony for %s: %s", t.name, exc)
        return None


# ---------------------------------------------------------------- terms

def tempo_gap(a: dict, b: dict) -> tuple[float, str]:
    """Gap of A's exit tempo to B's entry tempo as a % of the faster, half and double time counting as one pulse."""
    gap, mode = sp.pair_gap(a, b)
    fa, fb = sp.bpm_out(a) * (2 if mode == "double" else 1), sp.bpm_in(b) * (2 if mode == "half" else 1)
    return 100.0 * gap / max(fa, fb, 1e-9), mode


def tempo_cost(a: dict, b: dict) -> tuple[float, float, str, bool]:
    pct, mode = tempo_gap(a, b)
    big = pct > BIG_PCT or not sp.pair_feasible(a, b)
    if big:
        cost = (BIG_GAP_COST if sp.pair_feasible(a, b) else sp.BREAK_PENALTY) + BIG_PCT_SLOPE * max(0.0, pct - BIG_PCT)
    else:
        cost = max(0.0, pct - FLAT_PCT) / (BIG_PCT - FLAT_PCT)
    return cost + (sp.HALF_DOUBLE_PENALTY if mode != "direct" else 0.0), pct, mode, big


def tempo_term(a: dict, b: dict) -> dict:
    cost, pct, mode, big = tempo_cost(a, b)
    bpms = f"{sp.bpm_out(a):g} to {sp.bpm_in(b):g} BPM" + ("" if mode == "direct" else f", in {mode} time")
    if int(a.get("beats_per_bar") or 4) != int(b.get("beats_per_bar") or 4):
        says = f"the meters differ ({a.get('beats_per_bar') or 4} against {b.get('beats_per_bar') or 4} beats a bar), so the beat has to let go"
    elif big:
        says = f"a {pct:.1f} % tempo gap ({bpms}) too wide to blend, so the beat lets go"
    elif pct <= FLAT_PCT:
        says = f"the tempo holds ({pct:.1f} %, {bpms})"
    else:
        says = f"a small {pct:.1f} % tempo step ({bpms})"
    return _term("tempo_step", cost, says, gap_pct=round(pct, 2), mode=mode, big_gap=big)


def _passage(w: dict, repeat: int, keep: slice):
    states = np.repeat(np.asarray(w["states"], int), repeat)[keep]
    return Passage(states, np.repeat(np.asarray(w["chroma"], float).T, repeat, axis=1)[:, keep], np.zeros((N_FFT // 2 + 1, states.size)),
                   np.repeat(np.asarray(w["level_db"], float), repeat)[keep], np.arange(states.size) // w["beats_per_bar"])


def chord_clash(a: dict, b: dict, memo: dict | None = None) -> dict | None:
    """``music.clash`` of A's exit against B's entry, 0-100, or None when the chords can't be trusted. Beat for beat, A's
    tail on B's head; in half or double time the slower song's beat covers two. No spectrum is saved, so roughness is out,
    which costs little: it read 0.001-0.07 of 1 on 9 rendered joins. Nothing is rescaled for it."""
    # ponytail: every ordered pair once. Measure only pairs under the 8 % line if long sets need it
    key = (a["id"], b["id"])
    if memo is not None and key in memo:
        return memo[key]
    out = None
    ha, hb = a.get("harmony"), b.get("harmony")
    if ha and hb and min(ha["confidence"] or 0.0, hb["confidence"] or 0.0) >= CHORD_TRUST:
        mode = sp.pair_gap(a, b)[1]
        ra, rb = 2 if mode == "double" else 1, 2 if mode == "half" else 1
        na, nb = len(ha["exit"]["states"]) * ra, len(hb["entry"]["states"]) * rb
        n = min(na, nb)
        r = clash(_passage(ha["exit"], ra, slice(na - n, na)), _passage(hb["entry"], rb, slice(0, n))) if n else None
        if r and r["beats_compared"] >= n / 2:
            out = {"clash": r["rub"],
                   "common": [c.replace("/", " against ") for c in r["common_chord_pairs"]]}
    if memo is not None:
        memo[key] = out
    return out


def _why_untrusted(a: dict, b: dict) -> str:
    for song in (a, b):
        h = song.get("harmony")
        if not h:
            return f"{song['id']} has no saved chords"
        if (h["confidence"] or 0.0) < CHORD_TRUST:
            return f"{song['id']}'s chords can't be trusted ({h['confidence'] or 0.0:.2f})"
    return "too few beats have harmony on both sides"


def clash_term(a: dict, b: dict, memo: dict | None = None) -> dict:
    c = chord_clash(a, b, memo)
    if c is None:
        return _term("chord_clash", 0.0, f"the chords were left out because {_why_untrusted(a, b)}", clash=None, trusted=False)
    n = c["clash"]
    mostly = f", mostly {c['common'][0]}" if c["common"] else ""
    says = f"the chords rub ({n:.0f} of 100{mostly})" if n >= HIGH_CLASH else f"the chords sit well enough ({n:.0f} of 100)"
    return _term("chord_clash", CLASH_WEIGHT * n / 100.0, says, clash=round(n, 1), common=c["common"], trusted=True)


def tuning_term(a: dict, b: dict) -> dict | None:
    """The cost of two songs tuned apart; None when they are close enough or a tuning was not measured."""
    gap = sp.tuning_apart(*((s.get("key_detail") or {}).get("tuning_cents") for s in (a, b)))
    if gap is None or gap < sp.TUNING_GAP_CENTS:
        return None
    return _term("tuning", TUNING_COST, f"they are tuned {gap:.0f} cents apart", gap_cents=gap)


def word_linked(a: dict, b: dict, memo: dict | None = None) -> bool:
    """A trusted link (``reason.words``) between where A leaves and where B arrives. Words stay in memory; no report sees one."""
    key = ("word", a.get("id"), b.get("id"))
    if memo is not None and key in memo:
        return memo[key]
    ha, hb = a.get("harmony") or {}, b.get("harmony") or {}
    linked = False
    if ha.get("track_dir") and hb.get("track_dir") and set(ha.get("exit_words") or ()) & set(hb.get("entry_words") or ()):
        from .words import link_at, word_links      # deferred: bound at call time, so a patched words.word_links is the one used
        try:
            linked = link_at(word_links(ha["track_dir"], hb["track_dir"]), ha["exit_bar"], hb["entry_bar"]) is not None
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            log.info("no word links %s -> %s: %s", a.get("id"), b.get("id"), type(exc).__name__)
    if memo is not None:
        memo[key] = linked
    return linked


def energy_step_cost(step: float, direction: int, max_drop, max_jump) -> float:
    """Small steps the shape's way are free, others cost a little, and past the hard limits a lot."""
    return ENERGY_STEP_WEIGHT * (1.0 - sp._energy_term(step, direction)) + sp.energy_rule_cost(step, direction, max_drop, max_jump)


def timbre_bonus(a: dict, b: dict) -> float:
    """Cost taken off a pair that sounds alike (0..TIMBRE_BONUS); 0 when either song has no embedding."""
    sim = timbre.similarity(a, b)
    return TIMBRE_BONUS * sim if sim is not None else 0.0


def pair_cost(a: dict, b: dict, direction: int, cfg: dict) -> float:
    """What this pairing costs before the position terms; ``explain`` breaks the same sum into named terms."""
    memo = cfg.setdefault("clash_memo", {})
    c, tuned = chord_clash(a, b, memo), tuning_term(a, b)
    return (tempo_cost(a, b)[0] + (tuned["cost"] if tuned else 0.0) + (CLASH_WEIGHT * c["clash"] / 100.0 if c else 0.0) - (WORD_BONUS if word_linked(a, b, memo) else 0.0)
            - timbre_bonus(a, b)
            + energy_step_cost(float(b["energy"]) - float(a["energy"]), direction, cfg["max_drop"], cfg["max_jump"]))


# ---------------------------------------------------------------- explaining an order

def roles(targets: list[float], shape: str) -> list[str]:
    """Opening, build, peak, close, by position in the shape's target energies."""
    if shape == "as_given":
        return ["as given"] * len(targets)
    peak = max(range(len(targets)), key=lambda k: (targets[k], -k))
    return ["opening" if k == 0 else "peak" if k == peak else "close" if k > peak else "build" for k in range(len(targets))]


def _energy_says(a: dict, b: dict, role: str, excess: float) -> str:
    ea, eb = float(a["energy"]), float(b["energy"])
    move = f"{b['id']} {'lifts' if eb >= ea else 'eases'} the energy from {ea:.2f} to {eb:.2f} as the {role}"
    return move + (", a bigger step than the shape allows" if excess > 1e-9 else "")


def tempo_islands(songs: list[dict]) -> list[list[str]]:
    """Songs split where no step of 8 % or less connects them, in either direction. Any order needs at
    least one big gap per extra island."""
    left, out = list(songs), []
    while left:
        group, left = [left[0]], left[1:]
        for s in group:
            near = [q for q in left if not tempo_cost(s, q)[3] or not tempo_cost(q, s)[3]]
            group += near
            left = [q for q in left if q not in near]
        out.append([s["id"] for s in group])
    return out


def explain(ordered: list[dict], shape: str, pr, avoid=None) -> dict:
    """Pairing terms and sentences for ``ordered``, priced by ``pr`` (``setplan._Problem`` over this list, in this
    order). ``avoid(a_id, b_id)``: (order, extra cost, big gaps) of the best order without that pair, or None."""
    role = roles(pr.target, shape)
    opening = {"id": ordered[0]["id"], "role": role[0], "cost": round(sum(pr.position_costs(0, 0)), 3)}
    pairs = []
    for k, (a, b) in enumerate(zip(ordered, ordered[1:]), start=1):
        d, step = pr.dirs[k], float(b["energy"]) - float(a["energy"])
        role_cost, arc = pr.position_costs(k, k)
        rule = energy_step_cost(step, d, pr.cfg["max_drop"], pr.cfg["max_jump"])
        excess = sp.energy_rule_excess(step, d, pr.cfg["max_drop"], pr.cfg["max_jump"])
        tempo = tempo_term(a, b)
        tempo["cost"] = round(tempo["cost"] + arc, 3)    # the climb across the set (BPM arc) is tempo's too
        terms = [tempo, clash_term(a, b, pr.cfg.get("clash_memo")), _term("energy_role", role_cost + rule, _energy_says(a, b, role[k], excess),
                                                role=role[k], energy_step=round(step, 3), rule_excess=round(excess, 3))]
        if tuned := tuning_term(a, b):
            terms.append(tuned)
        if word_linked(a, b, pr.cfg.get("clash_memo")):
            terms.append(_term("word_link", -WORD_BONUS, "A's last word is B's first", linked=True))
        sim = timbre.similarity(a, b)
        if sim is not None:
            terms.append(_term("timbre", -TIMBRE_BONUS * sim, f"{a['id']} and {b['id']} sound {timbre.similarity_words(sim)} "
                               f"(heuristic score {sim:.2f}, not a probability)", similarity=round(sim, 3)))
        says = "; ".join(t["says"] for t in sorted(terms, key=lambda t: -abs(t["cost"])))
        pairs.append({"from": a["id"], "to": b["id"], "roles": [role[k - 1], role[k]], "terms": terms,
                      "cost": round(sum(t["cost"] for t in terms), 3), "sentence": f"{a['id']} into {b['id']}: {says}."})
    worst = max(pairs, key=lambda p: p["cost"]) if pairs else None
    return {"opening": opening, "roles": dict(zip((s["id"] for s in ordered), role)), "pairs": pairs,
            "set_cost": round(-pr.objective(list(range(pr.n))), 3), "worst_pair": worst, "rules": RULES,
            "unavoidable": _unavoidable(ordered, pairs, worst, avoid) if pairs else []}


def _unavoidable(ordered: list[dict], pairs: list[dict], worst: dict, avoid) -> list[str]:
    notes = []
    islands = tempo_islands(ordered)
    big = sum(p["terms"][0]["big_gap"] for p in pairs)
    if len(islands) > 1:
        names = " / ".join(", ".join(g) for g in islands)
        notes.append(f"The tempos fall into {len(islands)} groups no step of {BIG_PCT:g} % connects ({names}), so any order "
                     f"has at least {len(islands) - 1} big gaps; this one has {big}.")
    elif big:
        notes.append(f"This order has {big} big gaps though small steps connect every song: the energy shape, the fixed "
                     "songs or the layout of the tempos stop a single walk through them.")
    broke = [f"{p['from']} into {p['to']}" for p in pairs if p["terms"][2]["rule_excess"] > 1e-9]
    if broke:
        notes.append("Energy steps past the shape's limit: " + ", ".join(broke) + ".")
    blind = [f"{p['from']} into {p['to']}" for p in pairs if not p["terms"][1]["trusted"]]
    if blind:
        notes.append("Chords were left out of " + ", ".join(blind) + ", so those rest on tempo and energy alone.")
    alt = avoid(worst["from"], worst["to"]) if avoid else None
    if alt and alt[1] > 0:
        order, extra, big_alt = alt
        more = f"{extra:.1f} more overall" + (f" and {big_alt - big:+d} big gaps" if big_alt != big else "")
        notes.append(f"Avoiding {worst['from']} into {worst['to']}, the worst pair, costs {more}: the next best order is "
                     + " -> ".join(order) + ".")
    return notes
