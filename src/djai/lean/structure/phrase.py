"""Phrase-consistent section starts and chorus ends (DJAI-063, DJAI-077b)."""
from __future__ import annotations

from collections import Counter

import numpy as np

from .bars import PICKUP_BEATS, _bar_of_end, _beat, bar_position

LEADIN_MAX_BARS = 2.5     # a chorus lead-in (one short line) starts at most this far before the chorus line
LEADIN_MAX_TOKENS = 5     # ... on ASR lines: longer is a pre-chorus line, not a lead-in (real lyric lines may be: 12)
LATTICE_WEIGHT = 1.0      # score for a start on the phrase lattice
STRENGTH_WEIGHT = 0.3     # x boundary strength (0..1.5) at the start
LEADIN_COST = 0.35        # prior cost of starting a chorus at a lead-in line
REPEAT_WEIGHT = 0.6       # max total consistency bonus per chorus (shared over its pairs)
CHORUS_LEN_COST = {8: 0.0, 16: 0.0, 12: 0.5, 4: 0.8, 24: 0.7, 20: 0.9}
PHASE_WINDOW = 12         # bars each side for the local phrase-phase evidence
CLARITY_FULL = 0.2        # lattice phase margin at which the lattice term reaches full weight
EARLY_COSTS = {1: 0.45, 2: 0.6}   # a phrase that starts 1-2 bars before its first word (instrumental bars)
EARLY_MIN_PEAK = 0.1      # ... only at a real band boundary (peak strength)
MAX_PICKUP_BEATS = 1.5    # a first word at most this early counts as a pickup into the next bar
MAX_PICKUP_STRONG = 1.5   # ... up to this with a strong band boundary on that bar (= cap: no extension)
STRONG_PEAK = 0.3         # peak strength that counts as a strong boundary
CHORUS_TAIL_PICKUP = 2.5  # ... but a lead into the bar that completes the chorus before it to 8/16 bars
MAX_LATE_BEATS = 3.0      # a first word this late in its bar (beat 4) is a pickup to the next bar, not a late entry
CHORUS_SPILL_BEATS = 2.0  # a held last chorus note may run this far into the next section's bar
SPLIT_REST_BARS = None    # DJAI-077b: no length split (16 + rest) - a chorus ends where the next section starts


def phase_clarity(strength: np.ndarray, unit: int = 4, window: int = PHASE_WINDOW) -> np.ndarray:
    """For every bar c: (E(c's phase) - best other phase) / E(c's phase), where
    E(p) = triangular-weighted boundary strength at bars = p (mod unit) within
    ``window`` bars of c. > 0: c lies on the locally strongest phrase phase;
    ~0: no clear phrase phase here; < 0: another phase is stronger."""
    s = np.asarray(strength, float)
    n = len(s)
    out = np.zeros(n)
    for c in range(n):
        lo, hi = max(0, c - window), min(n, c + window + 1)
        b = np.arange(lo, hi)
        w = 1.0 - np.abs(b - c) / (window + 1.0)
        E = np.array([np.sum((s[b] * w)[(b - c) % unit == q]) for q in range(unit)])   # q = offset from c
        mine, other = E[0], E[1:].max()
        out[c] = (mine - other) / (mine + 1e-9) if mine > 0 else -1.0
    return out


def peak_strength(strength: np.ndarray, width: int = 9) -> np.ndarray:
    """Boundary strength above its running median (``width`` bars): the steady
    bar-to-bar novelty of a busy arrangement carries no phrase information."""
    s = np.asarray(strength, float)
    h = width // 2
    med = np.array([np.median(s[max(0, i - h):i + h + 1]) for i in range(len(s))])
    return np.clip(s - med, 0.0, None)


def lattice_clarity(strength: np.ndarray, lattice_bars: list[int], unit: int = 4, pad: int = 8) -> np.ndarray:
    """Per bar c: how clearly the phrase lattice's phase holds where c is, signed.
    The lattice is split into runs of constant phase (between shifts); for the run
    containing c, E(q) = boundary strength summed over the run (+-``pad`` bars) at
    bars = q (mod unit); clarity = (E(run phase) - best other) / E(run phase).
    Bars on the run's phase get +clarity, other bars -max(clarity, 0.05)."""
    s = np.asarray(strength, float)
    n = len(s)
    lb = sorted(set(int(b) for b in lattice_bars))
    runs, start = [], lb[0] if lb else 0
    for a, b in zip(lb, lb[1:]):
        if (b - a) % unit:
            runs.append((start, b))
            start = b
    runs.append((start, n))
    out = np.zeros(n)
    for r0, r1 in runs:
        lo, hi = max(0, r0 - pad), min(n, r1 + pad)
        b = np.arange(lo, hi)
        ph = r0 % unit
        E = np.array([s[b][(b % unit) == q].sum() for q in range(unit)])
        other = max(E[q] for q in range(unit) if q != ph)
        cl = (E[ph] - other) / (E[ph] + 1e-9) if E[ph] > 0 else 0.0
        for c in range(max(0, r0 if r0 != runs[0][0] else 0), min(n, r1)):
            out[c] = cl if c % unit == ph else -max(cl, 0.05)
    return out


def _late_cost(x: float) -> float:
    """Prior cost of a start whose first word comes ``x`` beats after its downbeat."""
    return 0.0 if x < 1.0 else 0.12 * (x - 1.0)


def _pickup_cost(y: float) -> float:
    """Prior cost of a start whose first word comes ``y`` beats before its downbeat."""
    return 0.0 if y <= PICKUP_BEATS else 0.1 * (y - PICKUP_BEATS)


def _word_relation(t: float, bar: int, bars: np.ndarray, bpb: int) -> tuple[str, float]:
    """(relation, beats from the downbeat of ``bar``) for a first word at ``t``."""
    nb = len(bars) - 1
    d = (t - bars[min(max(bar, 0), nb)]) / _beat(bars, min(max(bar, 0), nb - 1), bpb)
    if -PICKUP_BEATS - 0.05 <= d < 1.0:
        return ("pickup" if d < 0 else "beat1"), d
    if d < 0:
        return ("long_pickup" if d >= -bpb else "early"), d
    return ("late_entry" if d < bpb else "late"), d


def start_candidates(t: float, bars: np.ndarray, bpb: int, *, extra_cost: float = 0.0, tag: str = "first_line",
                     max_pickup: float | None = None, strong=None):
    """Possible section starts for a first word at ``t``: the bar it falls in
    (late entry) and the next bar (pickup), with the prior cost of each.

    ``max_pickup`` (beats): the next bar is offered only when the word comes at
    most this early (``MAX_PICKUP_BEATS``; up to ``MAX_PICKUP_STRONG`` when
    ``strong(bar)`` says the band has a strong boundary there) -- a longer lead
    means the line starts in the earlier bar, which is then the section start."""
    nb = len(bars) - 1
    k, x = bar_position(t, bars, bpb)
    out = {}
    if 0 <= k < nb and (max_pickup is None or x < MAX_LATE_BEATS or k + 1 >= nb):
        out[k] = (_late_cost(x) + extra_cost, tag)          # late entry: first word on beat 1..3
    if k + 1 < nb:
        y = bpb - x if k >= 0 else 0.0
        ok = max_pickup is None or y <= max_pickup or (
            strong is not None and y <= MAX_PICKUP_STRONG and strong(k + 1))
        if ok or k < 0:
            c = _pickup_cost(y) + extra_cost if k >= 0 else extra_cost
            if k + 1 not in out or c < out[k + 1][0]:
                out[max(k + 1, 0)] = (c, tag)
    return out


def _diag_sim(S: np.ndarray, a: int, b: int, L: int) -> float:
    n = len(S)
    m = min(L, n - a, n - b)
    if m <= 0 or a < 0 or b < 0:
        return float("nan")
    return float(np.mean(S[np.arange(a, a + m), np.arange(b, b + m)]))


def _choose_joint(cands: list[dict], S: np.ndarray | None, L: int) -> list[int]:
    """Pick one start per chorus occurrence: own score + similarity consistency
    with the other occurrences (exhaustive when small, else coordinate ascent)."""
    import itertools

    keys = [sorted(c) for c in cands]
    own = [np.array([cands[i][k] for k in keys[i]]) for i in range(len(cands))]
    n = len(cands)
    if S is None or n < 2:
        return [keys[i][int(np.argmax(own[i]))] for i in range(n)]
    lam = REPEAT_WEIGHT / (n - 1)
    pair = {}
    for i in range(n):
        for j in range(i + 1, n):
            M = np.array([[_diag_sim(S, a, b, L) for b in keys[j]] for a in keys[i]])
            M = np.nan_to_num(M, nan=np.nanmin(M) if np.isfinite(M).any() else 0.0)
            # 0 at the best-matching pair of starts, down to -1 when >= 0.1 less similar:
            # small similarity differences (loops, noise) do not move a start
            pair[i, j] = np.clip((M - float(M.max())) / 0.1, -1.0, 0.0)

    def total(ch):
        v = sum(own[i][ch[i]] for i in range(n))
        return v + lam * sum(pair[i, j][ch[i], ch[j]] for i in range(n) for j in range(i + 1, n))

    sizes = [len(k) for k in keys]
    if np.prod(sizes, dtype=float) <= 20000:
        best = max(itertools.product(*[range(m) for m in sizes]), key=total)
    else:
        best = [int(np.argmax(o)) for o in own]
        for _ in range(10):
            changed = False
            for i in range(n):
                cur = total(best)
                for v in range(sizes[i]):
                    trial = list(best)
                    trial[i] = v
                    if total(trial) > cur + 1e-9:
                        best, cur, changed = trial, total(trial), True
            if not changed:
                break
    return [keys[i][best[i]] for i in range(n)]


def repeat_consistency(starts: list[int], S: np.ndarray, L: int = 8, span: int = 3) -> list[dict]:
    """For each chorus start: the shift (bars, |d| <= span) that best matches the
    other occurrences' starts on the bar self-similarity diagonal; 0 = the
    occurrences share the same internal alignment. ``margin`` = similarity at
    the chosen alignment minus the best other shift."""
    out = []
    for i, a in enumerate(starts):
        others = [b for j, b in enumerate(starts) if j != i]
        if not others:
            out.append({"best_shift": 0, "margin": None, "similarity": None})
            continue
        sims = {}
        for d in range(-span, span + 1):
            v = [_diag_sim(S, a + d, b, L) for b in others]
            v = [x for x in v if np.isfinite(x)]
            if v:
                sims[d] = float(np.mean(v))
        if 0 not in sims:
            out.append({"best_shift": 0, "margin": None, "similarity": None})
            continue
        best = max(sims, key=lambda d: (sims[d], -abs(d)))
        rest = [v for d, v in sims.items() if d != 0]
        out.append({"best_shift": int(best), "similarity": round(sims[0], 3),
                    "margin": round(sims[0] - max(rest), 3) if rest else None})
    return out


def _chorus_end(start: int, need: int, nxt: int, lattice: set) -> tuple[int, str]:
    """Chorus end: 8 or 16 bars (12 / 4 / 20 / 24 at a cost) covering its sung bars
    ``need``, never past the next section ``nxt``."""
    best, why = None, ""
    for L, base in CHORUS_LEN_COST.items():
        if start + L > nxt:
            continue
        c = base + 0.6 * max(0, need - L) + 0.08 * max(0, L - need) - (0.2 if start + L in lattice else 0.0)
        if best is None or c < best[0]:
            best = (c, L)
    if best is None:
        return nxt, "next_section"
    return start + best[1], f"{best[1]}_bars"


def chorus_end(start: int, need: int, nxt: int, strength, lattice: set) -> tuple[int, str]:
    """Chorus end for mixing (DJAI-077b): the downbeat where the next section starts.

    * next lyric section right after the words (``nxt <= start + need + 1``): its
      start, whatever the length (4/8/9/12/16 ... bars, no forced rounding);
    * an instrumental follows: the first 4-bar phrase end (from the chorus start)
      covering the words whose band boundary strength is >= half the strongest of
      those candidates - the band change after the last line's phrase;
    * no band evidence (flat strength): ``_chorus_end`` (8/16 preference)."""
    e = start + need
    if nxt <= e + 1:
        return nxt, "next_section"
    cands = [c for c in range(start + 4, min(nxt, start + 32) + 1, 4) if c >= e]
    if not cands:
        return nxt, "next_section"
    vals = [float(strength[c]) if 0 <= c < len(strength) else 0.0 for c in cands]
    mx = max(vals)
    if mx <= 1e-6:
        return _chorus_end(start, need, nxt, lattice)
    c = next(c for c, v in zip(cands, vals) if v >= 0.5 * mx)
    return c, "band_change"


def _add_lead_ins(s: dict, lyr: list[dict], tl: list[dict], cand: dict, bars: np.ndarray, bpb: int, nb: int, strong) -> None:
    """Chorus lead-in: the line(s) right before it, <= ``LEADIN_MAX_BARS``, are start candidates too."""
    f0 = s["lines"][0]
    t0 = s["first_word_s"]
    bar_s = _beat(bars, max(0, min(bar_position(t0, bars, bpb)[0], nb - 1)), bpb) * bpb
    j = f0 - 1
    extra = LEADIN_COST
    while j >= 0 and tl[j]["onset"] >= t0 - LEADIN_MAX_BARS * bar_s and tl[j]["onset"] < t0 - 0.3 * bar_s:
        owner = next((p for p in lyr if p is not s and p["lines"][0] <= j <= p["lines"][1]), None)
        if owner is not None and (owner["label"] == "chorus" or (
                j <= owner["lines"][0] and (owner["label"] == "verse" or
                                            owner["lines"][1] - owner["lines"][0] >= 2))):
            break           # never take a line from a chorus, nor empty a verse / a long block
        end_j = tl[j].get("end") or tl[j]["onset"]
        if t0 - end_j > 1.5 * bar_s or (tl[j].get("calibrated") and len(tl[j]["tokens"]) > LEADIN_MAX_TOKENS):
            break                               # a gap / a whole ASR line (cut by guess): not a lead-in
        heard = tl[j].get("source") in ("asr", None)     # else timed from LRCLIB only
        for c, (cost, _) in start_candidates(tl[j]["onset"], bars, bpb, max_pickup=MAX_PICKUP_BEATS,
                                             strong=strong, extra_cost=extra + (0.0 if heard else 0.15),
                                             tag=f"lead_in:{j}").items():
            if c not in cand or cost < cand[c][0]:
                cand[c] = (cost, f"lead_in:{j}")
        extra += 0.1
        j -= 1


def _section_candidates(si: int, lyr: list[dict], tl: list[dict], bars: np.ndarray, bpb: int, nb: int,
                        peaks: np.ndarray, strong) -> dict:
    """Possible starts of section ``si``: {bar: (prior cost, tag)}."""
    s = lyr[si]
    cand = start_candidates(s["first_word_s"], bars, bpb, max_pickup=MAX_PICKUP_BEATS, strong=strong)
    prev_ch = lyr[si - 1] if si > 0 and lyr[si - 1]["label"] == "chorus" else None
    if prev_ch is not None and s["label"] != "chorus":
        # a long lead (<= CHORUS_TAIL_PICKUP beats) into the bar that completes the preceding
        # chorus to 8/16 bars is that chorus' tail, not the start of this section
        k_fw, x_fw = bar_position(s["first_word_s"], bars, bpb)
        if (k_fw + 1 < nb and bpb - x_fw <= CHORUS_TAIL_PICKUP and k_fw + 1 not in cand
                and (k_fw + 1 - prev_ch["start_bar"]) in (8, 16) and (k_fw - prev_ch["start_bar"]) not in (8, 16)):
            cand[k_fw + 1] = (_pickup_cost(bpb - x_fw), "chorus_tail_pickup")
    if s["label"] == "chorus" and s.get("last_word_end_s") is not None:
        # a long lead (<= CHORUS_TAIL_PICKUP beats) is still a pickup when starting a bar
        # earlier would cut the chorus' last sung line out of its 8/16 bars
        k_fw, x_fw = bar_position(s["first_word_s"], bars, bpb)
        half = 0.5 * _beat(bars, max(0, min(k_fw, nb - 1)), bpb)
        end_bar = bar_position(s["last_word_end_s"] - half, bars, bpb)[0]
        if (k_fw + 1 < nb and k_fw + 1 not in cand and bpb - x_fw <= CHORUS_TAIL_PICKUP
                and any(k_fw + L <= end_bar < k_fw + 1 + L for L in (8, 16))):
            cand[k_fw + 1] = (_pickup_cost(bpb - x_fw), "pickup_keeps_last_line")
    if s["label"] == "chorus":
        _add_lead_ins(s, lyr, tl, cand, bars, bpb, nb, strong)
    # early phrase start: 1-2 instrumental bars before the first word (no earlier words in them)
    k0 = min(cand)
    prev_end = max((p.get("last_word_end_s") or 0.0 for p in lyr[:si]), default=0.0)
    for back, cost in EARLY_COSTS.items():
        c = k0 - back
        if c > 0 and c not in cand and bars[c] >= prev_end - 0.1 and peaks[c] >= EARLY_MIN_PEAK:
            cand[c] = (cost, f"early_{back}")
    k_fw, x_fw = bar_position(s["first_word_s"], bars, bpb)
    # the original start stays possible, never later than the first word's bar, and not a bar
    # whose beat 4 holds the first word (that is a pickup: MAX_LATE_BEATS)
    if s["start_bar"] not in cand and (s["start_bar"] < k_fw or (s["start_bar"] == k_fw and x_fw < MAX_LATE_BEATS)):
        cand[s["start_bar"]] = (0.25, "original")
    lo = lyr[si - 1]["start_bar"] if si > 0 else -1           # keep the neighbours' order
    lo2 = lyr[si - 2]["start_bar"] if si > 1 else -1          # ... unless the previous one is absorbed
    hi = lyr[si + 1]["start_bar"] if si + 1 < len(lyr) else nb

    def keeps_order(c, tag):
        if tag.startswith("lead_in:") and si > 0 and int(tag.split(":")[1]) <= lyr[si - 1]["lines"][0]:
            return lo2 < c < hi
        return lo < c < hi
    if k_fw + 1 in cand and k_fw in cand and prev_end > bars[k_fw] + _beat(bars, k_fw, bpb):
        del cand[k_fw]                  # the line before is still sung in this bar: the word is a pickup to the next
    return {c: v for c, v in cand.items() if keeps_order(c, v[1])} or {s["start_bar"]: (0.0, "original")}


def _choose_starts(lyr: list[dict], cand_info: dict, score, S: np.ndarray | None) -> dict[int, int]:
    """Best start per section; chorus occurrences are chosen jointly."""
    choice: dict[int, int] = {}
    for si, s in enumerate(lyr):
        if s["label"] != "chorus":
            cand = cand_info[si]
            choice[si] = max(cand, key=lambda c: (score(c, cand[c][0]), -abs(c - s["start_bar"])))
    ch_idx = [si for si, s in enumerate(lyr) if s["label"] == "chorus"]
    if ch_idx:
        own = [{c: score(c, cost) for c, (cost, _) in cand_info[si].items()} for si in ch_idx]
        picks = _choose_joint(own, S, 8)
        for si, c in zip(ch_idx, picks):
            choice[si] = c
    return choice


def _apply_starts(lyr: list[dict], choice: dict, cand_info: dict, tl: list[dict],
                  warnings: list[str]) -> tuple[list[dict], list[str]]:
    """Set the chosen starts, merge lead-ins, keep starts monotonic. Returns (sections, moved)."""
    moved = []
    drop = set()
    for si, s in enumerate(lyr):
        c = choice[si]
        cost, tag = cand_info[si][c]
        s["moved_from"] = int(s["start_bar"]) if c != s["start_bar"] else None
        s["start_rule"] = tag
        if tag.startswith("lead_in:"):
            j = int(tag.split(":")[1])
            prev = next((p for p in reversed(lyr[:si]) if p.get("lines")), None)
            if prev is not None and prev["lines"][1] >= j:
                if prev["lines"][0] >= j:            # the previous section was only the lead-in
                    drop.add(id(prev))
                    warnings.append(f"{prev['label']} line(s) {prev['lines']} merged into chorus as lead-in")
                else:
                    prev["lines"] = [prev["lines"][0], j - 1]
                    prev["last_word_end_s"] = float(max(tl[i]["end"] or tl[i]["onset"]
                                                        for i in range(prev["lines"][0], j)))
            s["lines"] = [j, s["lines"][1]]
            s["first_word_s"] = float(tl[j]["onset"])
            s["lead_in_text"] = tl[j]["text"]
        if s["moved_from"] is not None:
            moved.append(f"{s['label']} {s['moved_from']}->{c} ({tag})")
        s["start_bar"] = int(c)
    lyr = [s for s in lyr if id(s) not in drop]
    lyr.sort(key=lambda s: (s["start_bar"], s["lines"][0]))
    kept = []
    for s in lyr:                                    # monotonic starts
        if kept and s["start_bar"] <= kept[-1]["start_bar"]:
            warnings.append(f"{s['label']} snapped onto bar {s['start_bar']} of {kept[-1]['label']} "
                            f"({s.get('start_rule')}, from {s.get('moved_from')}): merged")
            kept[-1]["lines"][1] = max(kept[-1]["lines"][1], s["lines"][1])
            kept[-1]["last_word_end_s"] = max(kept[-1].get("last_word_end_s") or 0, s.get("last_word_end_s") or 0)
            continue
        kept.append(s)
    return kept, moved


def _derive_ends(lyr: list[dict], bars: np.ndarray, bpb: int, nb: int, band: np.ndarray, L: set, cand_by_id: dict,
                 score, warnings: list[str]) -> list[dict]:
    """End bars, instrumental gaps and the leading intro."""
    out = []
    for i, s in enumerate(lyr):
        nxt = lyr[i + 1]["start_bar"] if i + 1 < len(lyr) else nb
        lw = s.get("last_word_end_s")
        half = 0.5 * _beat(bars, min(s["start_bar"], nb - 1), bpb)
        need = max(1, _bar_of_end((lw if lw is not None else bars[s["start_bar"]]) - half, bars) - s["start_bar"])
        gap_next = i + 1 < len(lyr) and lyr[i + 1].get("gap_before")
        if s["label"] == "chorus":
            spill = CHORUS_SPILL_BEATS * _beat(bars, min(s["start_bar"], nb - 1), bpb)
            need_c = max(1, _bar_of_end((lw if lw is not None else bars[s["start_bar"]]) - spill, bars)
                         - s["start_bar"])
            end, why = chorus_end(s["start_bar"], need_c, nxt, band, L)
        elif gap_next or i + 1 == len(lyr):
            ends = [b for b in sorted(L) if s["start_bar"] + need <= b <= nxt and b > s["start_bar"]]
            end, why = (ends[0], "lattice") if ends else (min(nxt, s["start_bar"] + need), "words")
        else:
            end, why = nxt, "next_section"
        s["end_bar"] = int(max(end, s["start_bar"] + 1))
        s["end_rule"] = why
        out.append(s)
        s["candidates"] = {int(c): [round(score(c, cost), 2), tag] for c, (cost, tag) in
                           sorted(cand_by_id.get(id(s), {}).items())}
        if (SPLIT_REST_BARS is not None and s["label"] == "chorus"
                and s["end_bar"] - s["start_bar"] - 16 >= SPLIT_REST_BARS):
            rest = {k: v for k, v in s.items() if k not in ("qa",)}       # a repeated (double) chorus
            rest.update(start_bar=s["start_bar"] + 16, first_word_s=None, start_rule="split_after_16",
                        moved_from=None, lead_in_text=None, split_of=int(s["start_bar"]))
            s["end_bar"], s["end_rule"] = s["start_bar"] + 16, "split_16"
            out.append(rest)
            warnings.append(f"chorus {s['start_bar']}-{rest['end_bar']} split into 16 + "
                            f"{rest['end_bar'] - rest['start_bar']} bars")
        if out[-1]["end_bar"] < nxt:
            out.append({"label": "inst" if i + 1 < len(lyr) else "outro", "start_bar": out[-1]["end_bar"],
                        "end_bar": int(nxt), "first_word_s": None, "pickup": False, "confidence": 0.8,
                        "first_word_beat": None, "snap_rule": "gap"})
    if out and out[0]["start_bar"] > 0:
        if out[0]["label"] == "intro":
            out[0]["start_bar"] = 0
        else:
            out.insert(0, {"label": "intro", "start_bar": 0, "end_bar": out[0]["start_bar"], "first_word_s": None,
                           "pickup": False, "confidence": 0.9, "first_word_beat": None, "snap_rule": "start"})
    return out


def _section_qa(out: list[dict], S: np.ndarray | None, clar: np.ndarray, L: set, strength: np.ndarray, bars: np.ndarray,
                bpb: int) -> list[str]:
    """Per-section ``qa`` and confidence, in place. Returns the flags."""
    ch_secs = [s for s in out if s["label"] == "chorus" and s["end_bar"] - s["start_bar"] >= 8
               and s.get("split_of") is None]          # full choruses (no snippets, no split tails)
    full = ch_secs
    Lrc = int(min(16, min((x["end_bar"] - x["start_bar"] for x in full), default=8)))
    rc = repeat_consistency([x["start_bar"] for x in ch_secs], S, max(8, Lrc)) \
        if (S is not None and len(ch_secs) > 1) else []
    rc_of = {id(s): r for s, r in zip(ch_secs, rc)}
    flags = []
    for s in out:
        cl = float(clar[min(s["start_bar"], len(clar) - 1)])
        q = {"phrase_aligned": bool(cl > 0.0), "phrase_clarity": round(cl, 3), "on_lattice": s["start_bar"] in L,
             "boundary_strength": round(float(strength[s["start_bar"]]), 3)}
        f = 1.0 if cl >= CLARITY_FULL else (0.85 if cl > 0 else (0.75 if cl > -0.1 else 0.6))
        if s.get("first_word_s") is not None:
            rel, d = _word_relation(s["first_word_s"], s["start_bar"], bars, bpb)
            q.update(first_word=rel, first_word_beats=round(d, 2),
                     lyric_aligned=rel in ("beat1", "pickup", "late_entry", "long_pickup"))
            if s.get("start_rule", "").startswith("lead_in"):
                q["lead_in"] = s.get("lead_in_text")
            f *= {"beat1": 1.0, "pickup": 1.0, "late_entry": 0.9, "long_pickup": 0.85}.get(rel, 0.5)
            s["pickup"] = d < 0
            s["first_word_beat"] = round(d, 2)
        if s["label"] == "chorus":
            Lb = s["end_bar"] - s["start_bar"]
            q["length_bars"] = Lb
            q["length_ok"] = Lb in (8, 16) or (Lb in (4, 12) and s.get("end_rule", "").endswith("_bars"))
            if Lb not in (8, 16):
                f *= 0.85 if q["length_ok"] else 0.7
                flags.append(f"chorus {s['start_bar']}-{s['end_bar']} is {Lb} bars")
            r = rc_of.get(id(s))
            if r is not None:
                q["repeat"] = r
                q["repeat_consistent"] = r["best_shift"] == 0 or (r["margin"] is not None and r["margin"] > -0.02)
                if not q["repeat_consistent"]:
                    f *= 0.75
                    flags.append(f"chorus {s['start_bar']}: other occurrences match best {r['best_shift']:+d} bars")
        if cl <= 0.0 and s.get("first_word_s") is not None and s["label"] in ("verse", "chorus"):
            flags.append(f"{s['label']} {s['start_bar']} not on the local phrase phase (clarity {cl:+.2f})")
        s["qa"] = q
        if s.get("first_word_s") is not None:
            s["confidence"] = round(float(s.get("lyric_conf", s.get("confidence", 0.5))) * f, 2)
    return flags


def phrase_snap(sections: list[dict], lines: list[dict], bars: np.ndarray, bpb: int, feat: dict,
                *, lattice_unit: int = 4) -> tuple[list[dict], dict, list[str]]:
    """Move lyric section starts onto the song's phrase lattice (see
    ``phrases.phrase_lattice``; evidence = band novelty + level steps of the
    stems + confident lyric starts), merging a one-line chorus lead-in into its
    chorus when that puts the chorus on the lattice, placing all chorus
    occurrences consistently (bar self-similarity), and re-deriving section
    ends (choruses 8/16 bars when the lyrics allow). Returns (sections, qa,
    warnings); every section gets a ``qa`` dict."""
    from ..phrases import phrase_lattice
    from ..sections import bar_similarity, boundary_strength

    warnings: list[str] = []
    nb = len(bars) - 1
    if int(feat.get("nbars", -1)) != nb:
        return sections, {"applied": False, "reason": "features on another grid"}, \
            ["phrase snap skipped: features do not match the grid"]
    tl = [ln for ln in lines if ln.get("onset") is not None]
    bs = boundary_strength(feat)
    strength = np.asarray(bs["total"], float).copy()
    band = np.asarray(bs["total"], float)          # band only (no lyric anchors): chorus ends
    lyr = [s for s in sections if s.get("first_word_s") is not None and s.get("lines")]
    for s in lyr:                                      # confident lyric starts are weak anchors
        if s.get("snap_rule") in ("beat1", "pickup") and s["label"] in ("verse", "chorus"):
            strength[s["start_bar"]] += 0.4
    peaks = peak_strength(strength)
    lat = phrase_lattice(peaks, unit=lattice_unit)
    L = set(lat["bars"])
    try:
        S = bar_similarity(feat)
    except Exception:                                   # degenerate features: no consistency term
        S = None

    clar = lattice_clarity(peaks, lat["bars"], lattice_unit)

    def local_peak(c):
        nb_ = [strength[b] for b in (c - 2, c - 1, c + 1, c + 2) if 0 <= b < len(strength)]
        return max(0.0, float(strength[c]) - max(nb_)) if nb_ else 0.0

    def strong(c):
        return 0 <= c < len(peaks) and float(peaks[c]) >= STRONG_PEAK

    def score(c, cost):
        lat_term = LATTICE_WEIGHT * min(1.0, max(0.0, float(clar[c])) / CLARITY_FULL)
        return lat_term + STRENGTH_WEIGHT * min(float(strength[c]), 1.5) + 0.8 * min(local_peak(c), 0.6) - cost

    cand_info = {si: _section_candidates(si, lyr, tl, bars, bpb, nb, peaks, strong) for si in range(len(lyr))}
    choice = _choose_starts(lyr, cand_info, score, S)
    cand_by_id = {id(s): cand_info[si] for si, s in enumerate(lyr)}
    lyr, moved = _apply_starts(lyr, choice, cand_info, tl, warnings)
    out = _derive_ends(lyr, bars, bpb, nb, band, L, cand_by_id, score, warnings)
    flags = _section_qa(out, S, clar, L, strength, bars, bpb)
    counters: Counter = Counter()
    for s in out:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
        s["start_s"] = float(bars[min(s["start_bar"], nb)])
    qa = {"applied": True, "lattice": {"unit": lattice_unit, "bars": lat["bars"], "shifts": lat["shifts"]},
          "moved": moved, "flags": flags,
          "evidence": "band chroma+MFCC novelty, drum/bass/other/mix level steps, confident lyric starts"}
    return out, qa, warnings
