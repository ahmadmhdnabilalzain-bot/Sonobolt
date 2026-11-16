"""Find the best moments for a text query inside one recording, with trims that sit on the sound (DJAI-311).

``find_moments(audio, "a snare hit")`` returns non-overlapping segments (start, end in seconds) ranked by the
calibrated z of the query (``calib``). Candidates come in three kinds:

* **stroke**: one onset until it has decayed by 35 dB, never into the next onset;
* **event**: strokes that belong together (gap under 0.25 s, at most 2 s in all), so a double hit is one candidate;
* **window**: sliding windows over the whole range. For one-shot queries each window's edges are snapped to the sound:
  a start inside a rising sound moves back to where it is quiet, a start inside an earlier sound's tail moves forward
  past it, an end inside a decay follows it until it has decayed, an end inside a new attack moves back before it.

A query is read as one-shot, continuous or either by its similarity to two sets of anchor phrases (cut-offs fitted on
our own vocabulary, ``calibration.json``). Segments whose first 5 ms or last 10 ms are loud against their own peak are
flagged "head cut" or "tail cut" and ranked half a z lower. Cost: one CLAP window (about a second on CPU) per candidate.
"""
from __future__ import annotations

import logging

import numpy as np

from . import calib, clap, events, semantic
from .audio import Clip, load_clip
from .words import clock, r

log = logging.getLogger(__name__)

FRAME = events.FRAME_S
PRE_ROLL = 0.005
MAX_STROKE_S = 2.0
MERGE_GAP = 0.25
DECAY_DB = 35.0
QUIET_DB = 40.0
SNAP_S = 1.0
CUT_DB = -15.0
CUT_PENALTY = 0.5
MAX_WINDOWS = 16
MAX_EVENTS = 20
SINGLE_STAGE_S = 60.0
TOP_WINDOWS = 4
METHODS = {
    "candidates": {"method": "strokes, events and sliding windows (see module doc), each scored with CLAP and the "
                             "calibrated z of the query; the best non-overlapping ones are returned",
                   "limits": "up to 36 candidates per call (one CLAP window each); in recordings over 60 s the windows "
                             "are scored first and the strokes only inside the best four, so a short sound between "
                             "windows can be missed"},
    "edges": {"method": "head_db and tail_db are the first 5 ms and last 10 ms against the segment's own peak; a trim "
                        "starts 5 ms before the attack and ends 20 ms after the decay for strokes and snapped windows",
              "limits": "plain windows for continuous queries are cut anywhere by design"},
}


def window_candidates(dur: float, win: float | None = None, hop: float | None = None) -> list[tuple[float, float]]:
    span = dur
    if not win:
        win = float(np.clip(span / 6.0, 1.0, 5.0))
        while win < 10.0 and (span - win) / (win / 2) + 1 > MAX_WINDOWS:
            win = min(10.0, win * 1.25)
    if span <= win:
        return [(0.0, dur)]
    hop = hop or win / 2
    if (span - win) / hop + 1 > MAX_WINDOWS:
        hop = max(hop, (span - win) / (MAX_WINDOWS - 1))
    st = list(np.arange(0.0, span - win + 1e-6, hop))
    if span - win - st[-1] > 1e-3:
        st.append(span - win)
    return [(float(s), float(s + win)) for s in st]


def stroke_candidates(onsets: np.ndarray, env: np.ndarray, floor: float, dur: float) -> list[tuple[float, float, str, float]]:
    """(start, end, kind, priority) strokes and events from refined onsets."""
    out = []
    strokes = []
    for k, o in enumerate(onsets):
        nxt = float(onsets[k + 1]) if k + 1 < len(onsets) else dur
        f0, f1 = int(o / FRAME), max(int(o / FRAME) + 1, int(nxt / FRAME))
        seg = env[f0:f1]
        if not len(seg):
            continue
        pk = f0 + int(np.argmax(seg[:int(0.06 / FRAME) + 1]))
        below = np.nonzero(env[pk:f1] < max(env[pk] - DECAY_DB, floor + 4.0))[0]
        end = (pk + below[0]) * FRAME + 0.02 if len(below) else nxt
        st = max(0.0, float(o) - PRE_ROLL)
        if strokes:
            st = max(st, strokes[-1][1])
        end = min(end, nxt - 0.002 if k + 1 < len(onsets) else dur, st + MAX_STROKE_S)
        if end - st >= 0.02:
            strokes.append((st, end, float(env[pk] - floor)))
    out += [(s, e, "stroke", p) for s, e, p in strokes]
    i = 0
    while i < len(strokes):
        j = i
        while j + 1 < len(strokes) and strokes[j + 1][0] - strokes[j][1] < MERGE_GAP \
                and strokes[j + 1][1] - strokes[i][0] <= MAX_STROKE_S:
            j += 1
        if j > i:
            out.append((strokes[i][0], strokes[j][1], "event", max(s[2] for s in strokes[i:j + 1])))
        i = j + 1
    return out


def snap_window(env: np.ndarray, floor: float, a: float, b: float, lo: float, hi: float) -> tuple[float, float]:
    """Move a window's edges onto the sound it holds (see module doc); ``lo`` and ``hi`` bound the search."""
    i0, i1 = int(round(a / FRAME)), min(len(env), max(int(round(a / FRAME)) + 2, int(round(b / FRAME))))
    if i1 - i0 < 3:
        return a, b
    peak = float(env[i0:i1].max())
    q, qe = max(floor + 6.0, peak - QUIET_DB), max(floor + 4.0, peak - DECAY_DB)
    reach = int(SNAP_S / FRAME)
    nlo, nhi = max(0, int(lo / FRAME)), min(len(env), int(hi / FRAME))
    w = 6
    if env[i0] > q:
        falling = i0 - w >= nlo and env[i0 - w:i0].mean() > env[i0:i0 + w].mean() + 1.0
        if falling:                                    # inside the tail of an earlier sound: start after it
            k = next((k for k in range(i0, min(i1 - 1, i0 + reach)) if env[k] <= q), None)
            if k is not None and (i1 - k) * FRAME >= 0.1:
                i0 = k
        else:                                          # inside a rising stretch: back to where it is quiet
            k = next((k for k in range(i0, max(nlo, i0 - reach) - 1, -1) if env[k] <= q), None)
            if k is not None:
                i0 = k
    last = i1 - 1
    if env[last] > qe:
        rising = last + 1 + w <= nhi and env[last + 1:last + 1 + w].mean() > env[max(i0, last - w):last + 1].mean() + 1.0
        if rising:                                     # a new sound starts here: stop before its attack
            k = next((k for k in range(last, i0, -1) if env[k] <= q), None)
            if k is not None and (k - i0) * FRAME >= 0.1:
                i1 = k + 1
        else:                                          # still decaying: follow it, never into a new attack
            k, low = last, env[last]
            while k + 1 < min(nhi, last + reach) and env[k] > qe and env[k + 1] <= low + 6.0:
                k += 1
                low = min(low, env[k])
            i1 = k + 1
    seg = env[i0:i1]
    loud = np.nonzero(seg > q)[0]
    if len(loud):
        i0 += max(0, int(loud[0]) - 1)
        dec = np.nonzero(env[i0:i1] > qe)[0]
        if len(dec):
            i1 = i0 + int(dec[-1]) + 1
    a2, b2 = i0 * FRAME, i1 * FRAME
    return max(lo, a2), min(hi, b2 + (0.02 if b2 < hi else 0.0))


def _head_db(env, a, b):
    seg = env[int(a / FRAME):max(int(a / FRAME) + 2, int(b / FRAME))]
    return float(seg[0] - seg.max()) if len(seg) else 0.0


def _tail_db(env, a, b):
    seg = env[int(a / FRAME):max(int(a / FRAME) + 2, int(b / FRAME))]
    return float(seg[-2:].max() - seg.max()) if len(seg) else 0.0


def _dense(env: np.ndarray, a: float, b: float, margin: float = 0.5, span_db: float = 25.0) -> bool:
    """True when the sound around [a, b) never gets quiet (a mix): its edges cannot be 'cut' against a silent background."""
    seg = env[int(a / FRAME):max(int(a / FRAME) + 2, int(b / FRAME))]
    around = env[max(0, int((a - margin) / FRAME)):int((b + margin) / FRAME) + 1]
    return bool(len(seg) and len(around) and float(seg.max() - np.percentile(around, 10)) < span_db)


def multi_sound(env, floor, a, b, gap=MERGE_GAP) -> bool:
    """True when [a, b) holds two separate sounds: a quiet stretch of at least ``gap`` with sound on both sides."""
    seg = env[int(round(a / FRAME)):int(round(b / FRAME))]
    if len(seg) < 3:
        return False
    q = max(floor + 6.0, float(seg.max()) - QUIET_DB)
    loud = np.nonzero(seg > q)[0]
    if len(loud) < 2:
        return False
    quiet = (seg[loud[0]:loud[-1] + 1] <= q).astype(float)
    n = int(round(gap / FRAME))
    return bool(len(quiet) >= n and np.convolve(quiet, np.ones(n), "valid").max() >= n)


def _embed(clip: Clip, spans: list[tuple[float, float]]) -> np.ndarray:
    """Embeddings of spans; each span is cached on the clip, so another query about the same clip costs no model run."""
    cache = clip.cache.setdefault(("moment-embeddings", getattr(semantic.backend(), "name", "?")), {})
    keys = [(round(a, 3), round(b, 3)) for a, b in spans]
    todo = [i for i, k in enumerate(keys) if k not in cache]
    if todo:
        new = _embed_uncached(clip, [spans[i] for i in todo])
        for i, row in zip(todo, new):
            cache[keys[i]] = row
    return np.vstack([cache[k] for k in keys])


def _embed_uncached(clip: Clip, spans: list[tuple[float, float]]) -> np.ndarray:
    be = semantic.backend()
    if hasattr(be, "model") and hasattr(be.model, "embed_arrays"):
        x = clip.at(clap.RATE)
        return be.model.embed_arrays([x[int(a * clap.RATE):int(b * clap.RATE)] for a, b in spans])
    return np.vstack([be.embed_audio([clip.part(a, b)]) for a, b in spans])


def query_kind(q: np.ndarray) -> tuple[str, float]:
    be, cal = semantic.backend(), semantic.calibration()
    anchors = []
    for texts in (calib.EVENT_ANCHORS, calib.TEXTURE_ANCHORS):
        e = be.embed_text(list(texts))
        e = e / np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-12)
        m = e.mean(axis=0)
        anchors.append(m / max(np.linalg.norm(m), 1e-12))
    kind = cal.kind or {"event_at": -0.08, "texture_at": -0.27}
    return calib.event_texture_kind(q, tuple(anchors), kind)


def find_moments(src, query: str, *, kind: str = "auto", top: int = 5, win: float | None = None, hop: float | None = None,
                 start: float | None = None, end: float | None = None, rate: int | None = None,
                 names: bool = False) -> dict:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("find needs a text query.")
    if len(query) > 300:
        raise ValueError("The query is limited to 300 characters.")
    if kind not in ("auto", "event", "texture"):
        raise ValueError("kind must be auto, event or texture")
    clip = load_clip(src, rate, start=start, end=end, names=names)
    ok, why = semantic.available()
    if not ok:
        return {"kind": "find", "route": "clap-moments", "available": False, "reason": why, "segments": [],
                "unavailable": [{"field": "segments", "why": why}], "methods": METHODS,
                "summary": f"Text search inside a recording is not available: {why}."}
    cal, be = semantic.calibration(), semantic.backend()
    q = be.embed_text([query])
    qkind, qscore = query_kind(q[0])
    use_ev = kind == "event" or (kind == "auto" and qkind != "texture")
    prefer_ev = kind == "event" or (kind == "auto" and qkind == "event")
    dur = clip.duration
    env = events.env_db(clip.at(events.RATE48), events.RATE48, FRAME)
    floor = float(np.percentile(env, 10))
    wins = [(a, b, "window", 0.0) for a, b in window_candidates(dur, win, hop)]
    win_s = wins[0][1] - wins[0][0]
    if prefer_ev:
        snapped = []
        for a, b, k, p in wins:
            s = snap_window(env, floor, a, b, 0.0, dur)
            if s[1] - s[0] >= 0.05 and all(abs(s[0] - c[0]) > 0.02 or abs(s[1] - c[1]) > 0.02 for c in snapped):
                snapped.append(s)
        wins = [(a, b, "window", 0.0) for a, b in snapped]

    def score(c):
        if not c:
            return np.zeros(0), np.zeros(0)
        emb = _embed(clip, [(a, b) for a, b, _, _ in c])
        qs = calib.query_scores(emb, q, cal)
        return qs["z"][:, 0], qs["cos"][:, 0]

    zw, cw = score(wins)
    evs, stage = [], "one stage"
    if use_ev:
        allev = stroke_candidates(events.detect_onsets(clip), env, floor, dur)
        allev.sort(key=lambda c: -c[3])
        if dur <= SINGLE_STAGE_S:
            evs = allev[:MAX_EVENTS]
        else:
            best = [wins[i] for i in np.argsort(-zw)[:TOP_WINDOWS]]
            evs = [c for c in allev if any(c[0] < b and c[1] > a for a, b, _, _ in best)][:MAX_EVENTS]
            stage = f"two stages: events inside the {len(best)} best windows"
    ze, ce = score(evs)
    if kind == "event" and evs:
        wins, zw, cw = [], zw[:0], cw[:0]
    cands = evs + wins
    z, cos = np.concatenate([ze, zw]), np.concatenate([ce, cw])
    heads = np.array([_head_db(env, a, b) for a, b, _, _ in cands])
    tails = np.array([_tail_db(env, a, b) for a, b, _, _ in cands])
    judged = np.array([use_ev and (prefer_ev or c[2] != "window") and not _dense(env, c[0], c[1]) for c in cands], bool)
    cut = ((tails > CUT_DB) | (heads > CUT_DB)) & judged
    rank_z = z - CUT_PENALTY * cut
    if prefer_ev:                                     # a one-shot window is replaced by a tighter stroke, never two sounds
        for i, (a, b, k, _) in enumerate(cands):
            if k != "window":
                continue
            inside = [z[j] for j, c in enumerate(cands) if c[2] != "window" and c[0] >= a - 0.05 and c[1] <= b + 0.05]
            if (inside and max(inside) >= z[i] - 0.5) or (evs and multi_sound(env, floor, a, b)):
                rank_z[i] = -np.inf
    picked: list[dict] = []
    x = clip.mono
    for i in np.argsort(-rank_z):
        if not np.isfinite(rank_z[i]):
            break
        a, b = float(cands[i][0]), float(cands[i][1])
        if all(b <= p["start"] + 1e-3 or a >= p["end"] - 1e-3 for p in picked):
            seg = x[int(a * clip.rate):int(b * clip.rate)]
            picked.append({"start": round(a, 3), "end": round(b, 3), "duration": round(b - a, 3), "kind": cands[i][2],
                           "z": round(float(z[i]), 2), "score": round(float(rank_z[i]), 2), "cosine": round(float(cos[i]), 3),
                           "verdict": calib.verdict(float(z[i]), cal),
                           "peak_dbfs": round(float(20 * np.log10(max(np.abs(seg).max(), 1e-9))) if len(seg) else -120.0, 1),
                           "head_db": round(float(heads[i]), 1), "tail_db": round(float(tails[i]), 1),
                           "cut": ", ".join(w for w, c in (("head cut", heads[i] > CUT_DB), ("tail cut", tails[i] > CUT_DB))
                                            if c and judged[i]),
                           "edges_judged": bool(judged[i])})
        if len(picked) >= top:
            break
    reading = {"event": "read as a one-shot query", "texture": "read as a continuous-sound query (windows only)",
               "either": "read as either a one-shot or a continuous sound"}[qkind]
    how = (f"{reading if kind == 'auto' else 'kind=' + kind}; {len(wins)} windows of about {win_s:.1f} s"
           + (" (edges snapped to the sound)" if prefer_ev else "") + (f" + {len(evs)} onset-based candidates ({stage})" if use_ev else ""))
    if picked:
        segs = "; ".join(f"{clock(p['start'])}-{clock(p['end'])} ({p['duration']:.2f} s {p['kind']}, z {p['z']:+.1f} {p['verdict']}"
                         + (f", {p['cut']}" if p["cut"] else "") + ")" for p in picked)
        s = f"Best moments for '{query}' ({how}): {segs}."
        if picked[0]["verdict"] in ("weak", "no match"):
            s += f" Even the best is {'not a match' if picked[0]['verdict'] == 'no match' else 'only a ' + picked[0]['verdict'] + ' match'}: the recording may not contain this."
    else:
        s = f"No candidate segments ({how})."
    return {"kind": "find", "route": "clap-moments", "available": True, "query": query, "query_kind": qkind,
            "query_kind_score": round(qscore, 3), "source": {"name": clip.name, "duration_s": r(dur, 2)},
            "n_candidates": len(cands), "segments": picked, "unavailable": [], "methods": METHODS, "summary": s}

