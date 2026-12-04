"""BeatRoot-lite: a multi-agent beat tracker on drum onsets, used only as a cross-check (BUILD-LIST item 14;
study virtualdj F9, F10, F11, F12, F13).

It shares nothing with the neural tracker (different input features, different logic), so "the two agree" is
evidence. It is a **checker, never a primary**: its output is stored as ``beat_grid.crosscheck`` and reported as
*agreement* with the main tracker, never as accuracy. Expect more octave and half-bar-phase errors than the
neural tracker, and disagreement on swing, live and tempo-changing songs: that is a signal, not an error.

Method (constants are module-level and provisional, untuned):

1. Tempo hypotheses: the top candidates of ``xcheck_tempo.tempo_from_onsets``.
2. Start at the first strong onset after the intro (not at 0: the study's tracker broke on 5 s of silence).
   Every onset in the first ``SPAWN_S`` seconds spawns one agent per tempo hypothesis (so the last tempo group
   gets its spawn too: the study's off-by-one), then agents closer than ``DEDUP_PERIOD_S`` in period and
   ``DEDUP_PHASE_S`` in phase are pruned, keeping the higher score.
3. An agent expects its next beat one period after its last. An onset inside the inner window (+-40 ms)
   is accepted; one in the outer window ``[-0.15, +0.30]`` of a period is forked (one copy accepts, one ignores);
   beats with no onset are missed without score. Period moves ``err / 50`` per accepted beat inside +-20 % of its
   start; an agent with no accepted beat for ``MAX_GAP_S`` dies. Score = summed salience, reduced by up to half
   at the window edge.
4. The best agent gives the tempo (least squares over its accepted beats, not its last period) and the beats
   (accepted onsets, gaps of whole periods filled evenly).

``compare`` reports tempo agreement, F-measure at 70 ms, median phase offset and a label.
Pure numpy; deterministic; no audio."""
from __future__ import annotations

import contextlib

import numpy as np

from . import phase_hist, xcheck_tempo

SPAWN_S = 5.0
DEDUP_PERIOD_S = 0.020
DEDUP_PHASE_S = 0.040
INNER_S = 0.040
WIN_EARLY, WIN_LATE = 0.15, 0.30        # of a period
PERIOD_PULL = 50.0
PERIOD_BAND = 0.20
MAX_GAP_S = 10.0
MAX_AGENTS = 120
TOP_HYPOTHESES = 4
MIN_ONSETS = 16
MIN_BEATS = 8
F_WINDOW_S = 0.070
TEMPO_TOL = 0.04
AGREE_MIN_F = 0.5


class _Agent:
    __slots__ = ("period", "period0", "last", "score", "beats", "missed")

    def __init__(self, period, last, score=0.0, beats=None, period0=None, missed=0):
        self.period, self.last, self.score = period, last, score
        self.period0 = period if period0 is None else period0
        self.beats = [last] if beats is None else beats
        self.missed = missed

    def fork(self):
        return _Agent(self.period, self.last, self.score, list(self.beats), self.period0, self.missed)


def _start_index(strengths: np.ndarray) -> int:
    """First onset at least as strong as the median: skips the intro's faint noise."""
    strong = np.nonzero(strengths >= np.median(strengths))[0]
    return int(strong[0]) if len(strong) else 0


def _prune(agents: list[_Agent]) -> list[_Agent]:
    agents.sort(key=lambda a: -a.score)
    kept: list[_Agent] = []
    for a in agents:
        if any(abs(a.period - k.period) < DEDUP_PERIOD_S and abs(a.last - k.last) < DEDUP_PHASE_S for k in kept):
            continue
        kept.append(a)
        if len(kept) >= MAX_AGENTS:
            break
    return kept


def _fill(beats: np.ndarray, period: float) -> np.ndarray:
    out = [beats[0]]
    for b in beats[1:]:
        gap = b - out[-1]
        k = int(round(gap / period))
        if k >= 2 and abs(gap - k * period) < 0.2 * period:
            out.extend(out[-1] + gap * np.arange(1, k) / k)
        out.append(b)
    return np.asarray(out)


def track(onsets, strengths=None, *, ioi_params: dict | None = None, agent_params: dict | None = None) -> dict:
    """``{tempo, beats, score, agents_alive, start_s, hypotheses, n_missed}`` or ``{status: "not_run", reason}``.

    ``ioi_params`` / ``agent_params`` override module constants of ``xcheck_tempo`` / this module by name (tuning
    hooks for the measurement PR; unknown names raise ``KeyError``)."""
    with _override(vars(xcheck_tempo), ioi_params), _override(globals(), agent_params):
        return _track(onsets, strengths)


@contextlib.contextmanager
def _override(namespace: dict, params: dict | None):
    """Set module-level constants by name for one call and restore them afterwards; unknown names raise."""
    saved = {}
    try:
        for k, v in (params or {}).items():
            if k not in namespace or k.startswith("_") or not k.isupper():
                raise KeyError(k)
            saved[k] = namespace[k]
            namespace[k] = v
        yield
    finally:
        namespace.update(saved)


def _track(onsets, strengths) -> dict:
    t = np.asarray(onsets, float)
    if len(t) < MIN_ONSETS:
        return {"status": "not_run", "reason": f"fewer than {MIN_ONSETS} onsets (no drums?)"}
    order = np.argsort(t)
    t = t[order]
    s = np.ones(len(t)) if strengths is None else np.asarray(strengths, float)[order]
    if not np.isfinite(s).all() or s.max() <= 0:
        return {"status": "not_run", "reason": "onset strengths are empty"}
    sal = (s - s.min()) / max(float(s.std()), 1e-9)
    sal = np.clip(sal, 0.0, 5.0) + 0.1                       # robust salience, never zero
    est = xcheck_tempo.tempo_from_onsets(t, s)
    if "bpm" not in est:
        return {"status": "not_run", "reason": est.get("reason", "no tempo hypothesis")}
    periods = [60.0 / h["bpm"] for h in est["top"][:TOP_HYPOTHESES]]
    i0 = _start_index(s)
    start = float(t[i0])
    agents: list[_Agent] = []
    spawned = {round(60.0 / p, 3): 0 for p in periods}
    for i in range(i0, len(t)):
        x = float(t[i])
        if x - start <= SPAWN_S:                             # spawn: one agent per hypothesis on every onset
            for p in periods:
                agents.append(_Agent(p, x, float(sal[i])))
                spawned[round(60.0 / p, 3)] += 1
        next_agents: list[_Agent] = []
        for a in agents:
            if x == a.last and len(a.beats) == 1 and a.beats[0] == x:   # the agent just born on this onset
                next_agents.append(a)
                continue
            if x - a.last > MAX_GAP_S:
                continue
            pred = a.last + a.period
            while pred + WIN_LATE * a.period < x:             # beats the onset list has nothing for
                a.last, pred, a.missed = pred, pred + a.period, a.missed + 1
                if x - a.last > MAX_GAP_S:
                    break
            if x - a.last > MAX_GAP_S:
                continue
            err = x - pred
            if -WIN_EARLY * a.period <= err <= WIN_LATE * a.period:
                edge = (-err / (WIN_EARLY * a.period)) if err < 0 else (err / (WIN_LATE * a.period))
                gain = float(sal[i]) * (1.0 - 0.5 * min(abs(edge), 1.0))
                if abs(err) > INNER_S:
                    next_agents.append(a.fork())              # fork before accept: "ignore it" also continues
                a.period = float(np.clip(a.period + err / PERIOD_PULL,
                                         a.period0 * (1 - PERIOD_BAND), a.period0 * (1 + PERIOD_BAND)))
                a.last, a.score = x, a.score + gain
                a.beats.append(x)
            next_agents.append(a)
        agents = _prune(next_agents)
        if not agents:
            break
    agents = [a for a in agents if len(a.beats) >= MIN_BEATS]
    if not agents:
        return {"status": "not_run", "reason": "no agent kept a steady beat"}
    best = max(agents, key=lambda a: a.score)
    b = np.asarray(best.beats)
    k = np.arange(len(b))
    slope = float(np.polyfit(k, b, 1)[0]) if len(b) > 2 else best.period
    beats = _fill(b, slope)
    return {"tempo": round(60.0 / slope, 3), "beats": beats.tolist(), "score": round(float(best.score), 3),
            "agents_alive": len(agents), "start_s": round(start, 3), "hypotheses": [round(60.0 / p, 3) for p in periods], "spawned": spawned,
            "n_missed": int(best.missed)}


def _f_measure(a: np.ndarray, b: np.ndarray, tol: float) -> float:
    if not len(a) or not len(b):
        return 0.0
    d = np.abs(a[:, None] - b[None, :])
    hit = int((d.min(axis=1) <= tol).sum())
    p, r = hit / len(a), int((d.min(axis=0) <= tol).sum()) / len(b)
    return 0.0 if p + r == 0 else 2 * p * r / (p + r)


def compare(ours_beats, theirs: dict, ours_bpm: float | None = None) -> dict:
    """Agreement of the cross-check with the main tracker (not accuracy of either).

    ``tempo_agreement``: ``equal`` within 4 %, ``octave_only`` for x2, /2, x3, /3 (within 4 %), else ``differ``.
    ``beat_f_measure_70ms`` over the span both cover, ``phase_offset_ms`` = median signed (cross-check beat minus
    nearest main beat). ``label``: ``agree`` (tempo equal and F >= 0.5), ``octave_only``, ``disagree`` (also
    when the tempo is equal but the beats sit off the main grid, with ``reason``), ``not_run``."""
    if "tempo" not in theirs:
        return {"label": "not_run", "reason": theirs.get("reason", "cross-check gave no beats")}
    ours = np.sort(np.asarray(ours_beats, float))
    th = np.asarray(theirs["beats"], float)
    if len(ours) < 2:
        return {"label": "not_run", "reason": "no main-tracker beats to compare"}
    bpm = float(ours_bpm) if ours_bpm else 60.0 / float(np.median(np.diff(ours)))
    r = theirs["tempo"] / bpm
    rel = "differ"
    for name, ratios in (("equal", (1.0,)), ("octave_only", (2.0, 0.5, 3.0, 1 / 3))):
        if any(abs(r / q - 1.0) <= TEMPO_TOL for q in ratios):
            rel = name
            break
    lo, hi = max(ours[0], th[0]), min(ours[-1], th[-1])
    a, b = ours[(ours >= lo) & (ours <= hi)], th[(th >= lo) & (th <= hi)]
    f = _f_measure(a, b, F_WINDOW_S)
    near = ours[np.abs(th[:, None] - ours[None, :]).argmin(axis=1)]
    phase_ms = float(np.median(th - near) * 1000)
    if rel == "equal" and f >= AGREE_MIN_F:
        label, why = "agree", "tempo equal and beats on the main grid"
    elif rel == "octave_only":
        label, why = "octave_only", f"cross-check tempo is x{r:.2f} of the main tempo"
    elif rel == "equal":
        label, why = "disagree", f"tempo equal but beats sit off the main grid (F {f:.2f}, median offset {phase_ms:.0f} ms)"
    else:
        label, why = "disagree", f"cross-check tempo is x{r:.2f} of the main tempo"
    return {"label": label, "reason": why, "tempo_agreement": rel, "tempo_ratio": round(r, 4),
            "beat_f_measure_70ms": round(f, 3), "phase_offset_ms": round(phase_ms, 1)}


def crosscheck_block(onsets, strengths, ours_beats, ours_bpm: float | None = None, offbeat: dict | None = None) -> dict:
    """The ``beat_grid.crosscheck`` record sub-block: the cross-check's summary, its agreement with the main
    tracker, and the independent phase (onset histogram vote, plus the raw-amplitude off-beat check when the
    analysis stage cached it). ``not_run`` marker when there is nothing to track."""
    th = track(onsets, strengths)
    if "tempo" not in th:
        return {"status": "not_run", "reason": th.get("reason", "no cross-check")}
    cmp = compare(ours_beats, th, ours_bpm)
    beats = np.sort(np.asarray(ours_beats, float))
    period = float(np.median(np.diff(beats))) if len(beats) > 1 else 0.0
    phase = phase_hist.agreement(phase_hist.phase_vote(onsets, period, strengths), beats) if period > 0 else \
        {"status": "not_run", "reason": "no beat period"}
    if offbeat is not None:
        phase["offbeat_check"] = offbeat
    return {"method": "multi-agent tracker on drum onsets (BeatRoot-style), independent of the neural tracker",
            "tempo": th["tempo"], "n_beats": len(th["beats"]), "score": th["score"], "agents_alive": th["agents_alive"],
            "start_s": th["start_s"], "agreement": cmp, "phase": phase,
            "limits": ["Agreement with the main tracker, not accuracy of either.",
                       "More octave and half-bar-phase errors than the neural tracker; swing, live or tempo-changing "
                       "songs will disagree, which is a signal.",
                       "Constants are provisional and untuned; needs drum onsets."]}


def attach(ctx, block: dict) -> dict:
    """Wiring for ``beat_grid.build``: adds ``crosscheck`` to the block, from the drum onsets the analysis stage
    cached (``xcheck_tempo.load_drum_onsets``); ``not_run`` marker when none are cached."""
    if not isinstance(block, dict) or "status" in block:
        return block
    on = xcheck_tempo.load_drum_onsets(ctx)
    if on is None:
        return {**block, "crosscheck": {"status": "not_run", "reason": "no drum onsets cached for this track"}}
    return {**block, "crosscheck": crosscheck_block(on[0], on[1], block["beats"],
                                                    (block.get("tempo_map") or [{}])[0].get("bpm"),
                                                    offbeat=xcheck_tempo.load_drum_cache(ctx).get("offbeat"))}
