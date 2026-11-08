"""Judge each join by itself, the way a DJ listens: rate every dimension and say why, not only list faults.

Dimensions, each rated 0-10 from numbers in ``standards.json`` (all provisional, sources in
``docs/PRODUCER-KNOWLEDGE.md``), or "not judged" when the evidence is not there:

* ``harmony``  musical coherence. A blend: ``music.clash`` of the two decks as they really play, bar by bar.
  A join with no overlap: how far the join's harmony falls under the songs, and how far apart the two songs'
  harmony is.
* ``rhythm``   tempo move across the join (half and double time count as one pulse), fastest move in a bar,
  flam between the decks, whether the hits in the join fall where the songs put them.
* ``density``  what plays at once, bar by bar, per deck (vocal, harmony, drums, bass): clutter, two vocals,
  two basses, two harmony parts with nothing on top, seconds with no voice next to sung music.
* ``balance``  each band against the plain song on both sides: holes and bulges.
* ``energy``   short-term loudness (3 s): dip, bulge, fall and rise over 4 s, net step.
* ``phrase``   bar count of the join and the phrase critic's findings at this join.
* ``sense``    "does this make sense": how many threads carry from one song to the next (voice, harmony,
  tempo, groove, tone colour). A blend whose threads hold is one move; several breaking at once is two
  unrelated things. It reuses numbers from the other dimensions on purpose: it asks a different question.
* ``quality``  never judged yet. Nothing here hears artefacts, a dirty loop or a dull stem.

A join's rating is the weighted mean of what was judged, held to ``musical_margin`` above its worse of
harmony and sense: good levels don't rescue a join that makes no musical sense. Not judged by this: surprise and payoff, taste,
whether a clash was meant, anything specific to a genre. The numbers have only been sanity-checked on one
mix the owner graded (7 joins): that isn't validation. ``report.py`` turns ratings into the mix's limit.

Study rules (``critic_rules`` in ``reference_transitions.json``, table in ``docs/TRANSITION-STUDY.md`` section 9): each
row names its measure, value, limit and evidence and is labelled provisional, because the limits come from 5 sets and no
ear. A flagged rule costs the join ``study_rule_cost`` (big-gap rules ``study_rule_cost_big_gap``); advisory rules and
``key_soft`` cost nothing, and no study finding can block a mix on its own. Our joins are measured with the study's own
detectors, except that bass and drums are the harmonic and percussive parts of the mix (bass: below 150 Hz), not HTDemucs
stems, so a kick with a long tail reads as bass. ``exit_low_end`` reads the mix as the study's reference numbers did,
which holds both songs: a bed's bass counts, and the outgoing deck alone is reported next to it. ``kick_gap_bars`` is
our own reading of a kick gap, because the study left no definition to reuse. ``cut_on_beat`` reads the render's planned
cut against its grid: ``cut_sharpness`` put an exact cut 233 ms early on 33 -> 38, so it can't judge our own cuts.
Not used, as the study says: its vocal-on-vocal reading, filter share, and loop, brake or bass-swap frequencies.

``instrumental_on_instrumental``: the longest run of bars across a join with neither song's voice nor a chorus of
either song playing. "Hook" means a chorus in ``structure.json``: a striking riff outside a labelled chorus doesn't count
and a mislabelled section misleads it. Unknown structure says so and lowers confidence. Heard once, on 35 -> 33.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import transition_study as ts
from .common import SR, Finding, _py, band, camelot_distance, db, mmss, ramp, resample, short_term_lufs

BANDS = (("subs", 30, 80), ("bass", 80, 200), ("low-mids", 200, 500), ("mids", 500, 2000),
         ("presence", 2000, 6000), ("air", 6000, 10000))
MUSICAL_BANDS = ("low-mids", "mids", "presence")   # where harmony and voices live
LOW_BANDS = ("subs", "bass")
# a layer plays when within this of its own full level and of the other deck (bass: clashes.BASS_ON_DB)
LAYER_ON_DB = {"h": 12.0, "p": 12.0, "b": 8.0, "v": 15.0}
VOCAL_NEAR_DBFS = -45.0                            # the renderer's vocal activity floor
CUT_S = 0.5                                        # a join shorter than this is a cut: nothing overlaps
DIMENSIONS = ("harmony", "sense", "density", "balance", "energy", "rhythm", "phrase", "quality")
PHRASE_CODES = ("enters_mid_section", "chorus_copy_incomplete", "incoming_vocal_in_overlap",
                "outgoing_into_next_section", "overlap_over_chorus", "entry_off_the_one", "beat_jump_at_cut")
HERE = Path(__file__).parent
STUDY_BARS = 16                                    # bars each side of a seam, as in the study
INSTRUMENTAL_REACH_BARS = 32                       # how far the voice-or-hook run is followed each side
BIG_GAP_PCT = 8.0                                  # study: over this, the big-gap rules apply
HOOK_AUDIBLE_DB = 12.0                             # a chorus counts within this of the deck's own level
LOW_RATE = 2756                                    # plenty for what sits under 150 Hz
PROVISIONAL = "provisional: limit from 5 DJ sets, no ear has checked it"
FAMILIES = ("quick_cut", "short_blend", "long_blend")   # one_shape's families; nothing else from classify is used


def load_standards(path: str | Path | None = None, reference: str | Path | None = None) -> dict:
    """``standards.json``, with ranges measured from real sets (``reference_transitions.json``) on top when present."""
    std = json.loads(Path(path or HERE / "standards.json").read_text(encoding="utf-8"))
    ref = Path(reference or HERE / "reference_transitions.json")
    if ref.exists():
        for name, r in (json.loads(ref.read_text(encoding="utf-8")).get("ranges") or {}).items():
            if name in std["measures"] and {"good", "bad"} <= set(r):
                std["measures"][name].update(good=r["good"], bad=r["bad"], basis="reference")
        std["study_rules"] = {r["id"]: r for r in json.loads(ref.read_text(encoding="utf-8")).get("critic_rules") or []}
    return std


def rate(value: float, spec: dict) -> float:
    """10 at ``good``, 2 at ``bad``, a straight line between and past them, clipped to 1-10."""
    span = float(spec["bad"]) - float(spec["good"])
    return float(np.clip(10.0 - 8.0 * (float(value) - float(spec["good"])) / span, 1.0, 10.0))


# --------------------------------------------------------------------------- measuring
def bridge_rows(report: dict) -> dict:
    return {(b.get("from"), b.get("to")): b for b in report.get("bridges") or []}


def _windows(ctx, s: dict, row: dict | None) -> dict:
    """The join [a, b) and up to 8 bars of plain song on each side (never into another join)."""
    tl = ctx.timeline
    a = float(row["cut_s"]) if row and row.get("cut_s") is not None else float(s["overlap_start_s"])
    b = float(row["handover_s"]) if row and row.get("handover_s") is not None else float(s["handover_s"])
    d_out, d_in = tl.decks[s["out_index"]], tl.decks[s["in_index"]]
    pre0 = max(tl.bar_time(tl.bar_at(a) - 8), d_out["solo_s"][0], 0.0)
    post1 = min(tl.bar_time(tl.bar_at(b) + 8), max(d_in["solo_s"][1], b + 1.0), ctx.duration)
    return {"a": a, "b": b, "pre0": min(pre0, a), "post1": max(post1, b)}


def _deck(ctx, k: int, t0: float, t1: float, kind: str = "deck") -> np.ndarray | None:
    x = ctx.deck_signal(k, t0, t1, kind)
    return None if x is None or not len(x) else resample(x, ctx.rate, SR)


def _level(x: np.ndarray) -> float:
    return float(db(np.mean(np.square(x, dtype=np.float64)))) if len(x) else -120.0


def _cos(u: np.ndarray, v: np.ndarray) -> float:
    return float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-12))


def energy_path(t: np.ndarray, l: np.ndarray, a: float, b: float) -> dict:
    """Loudness moves around a join [a, b) from a short-term curve (LUFS every 0.5 s)."""
    pre, mid, post = t < a, (t >= a) & (t < b), t >= b
    if len(l) < 4 or not pre.any() or not post.any():
        return {}
    pow_mean = lambda v: float(10 * np.log10(np.mean(10 ** (np.asarray(v) / 10))))
    pre_lu, post_lu = pow_mean(l[pre]), pow_mean(l[post])
    low = float(l[mid].min()) if mid.any() else min(pre_lu, post_lu)
    high = float(l[mid].max()) if mid.any() else max(pre_lu, post_lu)
    lag = 8                  # 4 s
    d = l[lag:] - l[:-lag] if len(l) > lag else np.zeros(1)
    return {"pre_lufs": round(pre_lu, 2), "post_lufs": round(post_lu, 2), "net_step_lu": round(post_lu - pre_lu, 2),
            "dip_lu": round(max(0.0, min(pre_lu, post_lu) - low), 2),
            "bulge_lu": round(max(0.0, high - max(pre_lu, post_lu)), 2),
            "rise_lu": round(float(max(d.max(), 0.0)), 2), "fall_lu": round(float(max(-d.min(), 0.0)), 2)}


def band_path(pre: np.ndarray, mid: np.ndarray, post: np.ndarray) -> dict:
    """Band levels of the join against the plain song on each side."""
    if min(len(pre), len(mid), len(post)) < SR:
        return {}

    def levels(x):
        return {n: round(float(db(np.mean(np.square(band(x, SR, lo, hi), dtype=np.float64)))), 2) for n, lo, hi in BANDS}
    bp, bm, bq = levels(pre), levels(mid), levels(post)
    return {"holes_db": {n: round(max(0.0, min(bp[n], bq[n]) - bm[n]), 2) for n in bm},
            "bulges_db": {n: round(max(0.0, bm[n] - max(bp[n], bq[n])), 2) for n in bm},
            "pre_db": bp, "join_db": bm, "post_db": bq}


def _tempo_gap(ratio: float) -> float:
    """Percent tempo move, reading half and double time as the same pulse."""
    return float(min(abs(100.0 * (r - 1.0)) for r in (ratio, 2 * ratio, ratio / 2)))


def measure_rhythm(ctx, s: dict, w: dict) -> dict:
    tl = ctx.timeline
    g0, g1 = int(np.floor(tl.bar_at(w["a"]) + 1e-6)), int(np.ceil(tl.bar_at(w["b"]) - 1e-6))
    if w["b"] - w["a"] < CUT_S:                    # a cut: the bar before against the bar after
        g0, g1 = int(round(tl.bar_at(w["a"]))) - 1, int(round(tl.bar_at(w["a"]))) + 1
    tempo = tl.tempo[max(g0, 0):max(g1, g0 + 1)]
    m: dict = {}
    if len(tempo):
        m["tempo_move_pct"] = round(_tempo_gap(float(tempo[-1] / tempo[0])), 2)
        m["tempo_per_bar_pct"] = round(max((_tempo_gap(float(y / max(x, 1e-6))) for x, y in zip(tempo, tempo[1:])),
                                           default=0.0), 2)
        m["bpm_from"], m["bpm_to"] = round(float(tempo[0]), 1), round(float(tempo[-1]), 1)
    fl = (s.get("beat_alignment") or {}).get("flam_ms")
    if fl is not None:
        m["flam_ms"] = float(fl)
    return m


def groove_pattern(env: np.ndarray, tl, t0: float, t1: float, steps_per_bar: int = 16) -> np.ndarray | None:
    """Where the hits fall in the bar: onset strength folded on a 16-step grid, unit norm."""
    g0, g1 = int(np.ceil(tl.bar_at(t0) - 1e-6)), int(np.floor(tl.bar_at(t1) + 1e-6))
    if g1 <= g0:
        return None
    acc = np.zeros(steps_per_bar)
    for g in range(g0, g1):
        for i in range(steps_per_bar):
            c = int(tl.bar_time(g + i / steps_per_bar) * 1000)
            acc[i] += float(env[max(0, c - 15):c + 15].max(initial=0.0)) if c < len(env) else 0.0
    n = np.linalg.norm(acc)
    return acc / n if n > 0 else None


def harmonic_part(x: np.ndarray, vocal: np.ndarray | None = None) -> np.ndarray:
    """What holds harmony: no vocal when it is known, no drums (HPSS)."""
    import librosa  # deferred: librosa is heavy and only this path needs it
    y = np.asarray(x, np.float32)
    if vocal is not None:
        n = min(len(y), len(vocal))
        y = y[:n] - vocal[:n]
    return librosa.effects.harmonic(y, margin=2.0)


def note_profile(x: np.ndarray) -> np.ndarray | None:
    """Which notes sound: 12 values summing to 1 (constant-Q chroma)."""
    import librosa  # deferred: librosa is heavy and only this path needs it
    if len(x) < 4096 or not np.any(x):
        return None
    c = librosa.feature.chroma_cqt(y=np.asarray(x, np.float32), sr=SR, hop_length=1024, fmin=librosa.note_to_hz("C2"),
                                   n_octaves=5, bins_per_octave=36, norm=None, threshold=0.0).sum(axis=1)
    return c / (c.sum() + 1e-12) if c.sum() > 0 else None


def _clash(a_sig, b_sig, a_harm, b_harm, beats, bpb: int) -> dict | None:
    """``music.clash`` of two aligned passages, None when the music module is not installed."""
    try:
        from ..music.clash import clash, from_audio  # deferred: the music package loads librosa and imports ears.common (cycle)
    except ImportError:
        return None
    ps = [from_audio(np.asarray(sig, np.float32), np.asarray(h, np.float32), band(sig, SR, None, 150).astype(np.float32),
                     beats, bpb) for sig, h in ((a_sig, a_harm), (b_sig, b_harm))]
    return clash(*ps)


def measure_layers(ctx, s: dict, w: dict) -> dict:
    """What is really playing, bar by bar, from the per-deck signals: vocal, harmony, drums, bass per deck."""
    import librosa  # deferred: librosa is heavy and only this path needs it
    if ctx.deck_tracks is None:
        return {}
    tl = ctx.timeline
    a, b = w["a"], w["b"]
    edges = [a] + [t for t in tl.downbeats_between(a, b) if t > a + 0.2] + [b]
    decks = (s["out_index"], s["in_index"])
    per, ref = {}, {}
    for k, side in zip(decks, ((w["pre0"], a), (b, w["post1"]))):
        x, v = _deck(ctx, k, a, b), _deck(ctx, k, a, b, "vocal")
        if x is None or not np.any(x):
            per[k] = None
        else:
            h, p = librosa.effects.hpss(np.asarray(x, np.float32))
            h = np.array(h)
            if v is not None:
                n = min(len(h), len(v))
                h[:n] -= v[:n]
            per[k] = {"x": x, "v": v, "h": h, "p": p}
        q, qv = _deck(ctx, k, *side), _deck(ctx, k, *side, "vocal")    # the deck at full strength
        ref[k] = {}
        if q is not None and np.any(q):
            hq, pq = librosa.effects.hpss(np.asarray(q, np.float32))
            ref[k] = {"h": _level(band(hq, SR, 200, 4000)), "p": _level(pq), "b": _level(band(q, SR, None, 150)),
                      "v": _level(qv) if qv is not None else -120.0}
    bars = []
    for t0, t1 in zip(edges, edges[1:]):
        if t1 - t0 < 0.3:
            continue
        row = {"vocals": 0, "harmony": 0, "drums": 0, "bass": 0}
        lv = {}
        for k in decks:
            d = per.get(k)
            i0, i1 = int((t0 - a) * SR), int((t1 - a) * SR)
            if d and i1 - i0 >= 512:
                lv[k] = {"h": _level(band(d["h"][i0:i1], SR, 200, 4000)), "p": _level(d["p"][i0:i1]),
                         "b": _level(band(d["x"][i0:i1], SR, None, 150)),
                         "v": _level(d["v"][i0:i1]) if d["v"] is not None else -120.0}
        for key, name in (("h", "harmony"), ("p", "drums"), ("b", "bass"), ("v", "vocals")):
            vals = {k: v[key] for k, v in lv.items()}
            for k, val in vals.items():
                other = max((u for j, u in vals.items() if j != k), default=-120.0)
                row[name] += int(val > -55.0 and val > ref[k].get(key, -120.0) - LAYER_ON_DB[key]
                                 and val > other - LAYER_ON_DB[key])
        bars.append(row)
    if not bars:
        return {}
    arr = {n: np.array([r[n] for r in bars], float) for n in bars[0]}
    return {"bars": len(bars), "per_bar": bars,
            "vocal_bars_share": round(float((arr["vocals"] >= 1).mean()), 3),
            "two_vocal_bars": int((arr["vocals"] >= 2).sum()),
            "two_harmony_no_vocal_share": round(float(((arr["harmony"] >= 2) & (arr["vocals"] == 0)).mean()), 3),
            "two_harmony_share": round(float((arr["harmony"] >= 2).mean()), 3),
            "two_drum_share": round(float((arr["drums"] >= 2).mean()), 3),
            "elements_mean": round(float(sum(arr.values()).mean()), 2),
            "vocal_near": bool(max(ref[k].get("v", -120.0) for k in decks) > VOCAL_NEAR_DBFS)}


def measure_harmony(ctx, s: dict, w: dict, has_overlap: bool) -> dict:
    a, b = w["a"], w["b"]
    out_k, in_k = s["out_index"], s["in_index"]
    tl = ctx.timeline
    m: dict = {}
    pre, prev = _deck(ctx, out_k, w["pre0"], a), _deck(ctx, out_k, w["pre0"], a, "vocal")
    post, postv = _deck(ctx, in_k, b, w["post1"]), _deck(ctx, in_k, b, w["post1"], "vocal")
    if pre is None or post is None:
        return m
    hp, hq = harmonic_part(pre, prev), harmonic_part(post, postv)
    na, nb = note_profile(hp), note_profile(hq)
    if na is not None and nb is not None:
        m["notes_shared"] = round(_cos(na, nb), 3)
    if has_overlap:
        x, y = _deck(ctx, out_k, a, b), _deck(ctx, in_k, a, b)
        vx, vy = _deck(ctx, out_k, a, b, "vocal"), _deck(ctx, in_k, a, b, "vocal")
        if x is not None and y is not None:
            n = min(len(x), len(y))
            beats = np.asarray(tl.beats_between(a, a + n / SR)) - a
            c = _clash(x[:n], y[:n], harmonic_part(x[:n], vx), harmonic_part(y[:n], vy), beats, tl.bpb)
            if c:
                m.update(clash=c["clash"], clash_bars=c["clash_bars"], clash_per_bar=c["per_bar"],
                         chord_pairs=c["common_chord_pairs"])
    else:
        n = min(len(hp), len(hq))
        if n > SR * 2:      # would the two songs' harmony fit? the distance the join has to carry
            c = _clash(pre[-n:], post[:n], hp[-n:], hq[:n], np.arange(0.0, n / SR, 60.0 / max(float(np.median(tl.tempo)), 1.0)), tl.bpb)
            if c:
                m.update(stacked_clash=c["clash"], chord_pairs=c["common_chord_pairs"])
        if b - a >= CUT_S:
            m["harmony_gap_db"] = round(max(_level(band(hp, SR, 200, 4000)), _level(band(hq, SR, 200, 4000)))
                                        - _level(band(harmonic_part(ctx.seg(a, b)), SR, 200, 4000)), 2)
    return m


def sound_likeness(pre: np.ndarray, mid: np.ndarray, post: np.ndarray) -> dict:
    """Cosine (mean removed) of the join's average 40-band mel shape with each side's: 1 = same tone colour."""
    import librosa  # deferred: librosa is heavy and only this path needs it

    def mel(x):
        if len(x) < SR:
            return None
        v = librosa.power_to_db(librosa.feature.melspectrogram(y=np.asarray(x, np.float32), sr=SR, n_fft=2048,
                                                               hop_length=1024, n_mels=40)).mean(axis=1)
        return v - v.mean()
    ma, mj, mb = mel(pre), mel(mid), mel(post)
    if ma is None or mj is None or mb is None:
        return {}
    return {"sound_like_out": round(_cos(mj, ma), 3), "sound_like_in": round(_cos(mj, mb), 3)}


def measure_sense(ctx, w: dict) -> dict:
    """How much of the join still sounds and grooves like one of the songs."""
    a, b = w["a"], w["b"]
    env, tl = ctx.attack("full"), ctx.timeline
    pre, post = ctx.seg(w["pre0"], a), ctx.seg(b, w["post1"])
    gp, gq = groove_pattern(env, tl, w["pre0"], a), groove_pattern(env, tl, b, w["post1"])
    if b - a < CUT_S:                              # nothing between them: one song against the other
        like = sound_likeness(pre, post, post).get("sound_like_out")
        m = {} if like is None else {"sound_like_out": like, "sound_like_in": like}
        if gp is not None and gq is not None:
            m["groove_with"] = round(float(gp @ gq), 3)
        return m
    m = sound_likeness(pre, ctx.seg(a, b), post)
    gj = groove_pattern(env, tl, a, b)
    sides = [g for g in (gp, gq) if g is not None]
    if gj is not None and sides:
        m["groove_with"] = round(max(float(g @ gj) for g in sides), 3)
    return m


def _bar_db(x: np.ndarray, t0: float, edges: np.ndarray, rate: int = SR) -> np.ndarray:
    """Level of each bar of a signal starting at ``t0``; NaN outside it."""
    return ts.db(ts.bar_sum(np.square(x, dtype=np.float64), t0 + np.arange(len(x)) / rate, edges))


def _split_low(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(bass, kick): harmonic and percussive parts under 150 Hz. At a low rate, because critique's peak memory is tested.
    A bass note is one or two bins of about 5 Hz and a kick spreads over many, so the frequency kernel is short."""
    import librosa  # deferred: librosa is heavy and only this path needs it
    y = np.asarray(resample(np.asarray(x, np.float32), SR, LOW_RATE), np.float32)
    D = librosa.stft(y, n_fft=512, hop_length=128)
    H, P = librosa.decompose.hpss(D, kernel_size=(31, 9), margin=2.0)
    return tuple(band(librosa.istft(Y, n_fft=512, hop_length=128, length=len(y)), LOW_RATE, None, 150) for Y in (H, P))


def _re_top(v: np.ndarray, q: float) -> np.ndarray:
    """Bar levels against their own ``q`` percentile, over the bars with sound."""
    on = v[np.isfinite(v) & (v > -80.0)]
    return v - float(np.percentile(on, q)) if len(on) else np.full(len(v), np.nan)


def _mean_db(v: np.ndarray) -> float | None:
    v = v[np.isfinite(v)]
    return round(float(v.mean()), 2) if len(v) else None


def _voice_bars(ctx, k: int, edges: np.ndarray) -> np.ndarray | None:
    """Per bar: is this deck's vocal sounding? Over the renderer's floor and within reach of its own level."""
    x = _deck(ctx, k, edges[0], edges[-1], "vocal")
    if x is None:
        return None
    v = _bar_db(x, max(edges[0], 0.0), edges)
    on = v[np.isfinite(v) & (v > VOCAL_NEAR_DBFS)]
    return np.nan_to_num(v, nan=-120.0) > max(VOCAL_NEAR_DBFS, (np.percentile(on, 90) if len(on) else 0.0) - LAYER_ON_DB["v"])


def _chorus_bars(ctx, k: int, name: str) -> tuple | None:
    """(segments, chorus ranges) of a deck, None when its edit plan or structure is unknown."""
    segs = ((ctx.timeline.decks[k]["track"].get("djedit") or {}).get("plan") or {}).get("segments")
    for d in ctx.track_dirs(name) if segs else []:
        f = Path(d) / "structure.json"
        if f.exists():
            sections = json.loads(f.read_text(encoding="utf-8")).get("sections") or []
            return segs, [(x["start_bar"], x["end_bar"]) for x in sections if x.get("label") == "chorus"]
    return None


def _hook_bars(ctx, k: int, name: str, edges: np.ndarray) -> np.ndarray | None:
    """Per bar: is this deck playing, near its own level, one of its choruses? A bed under a join is not a hook."""
    known = _chorus_bars(ctx, k, name)
    x = _deck(ctx, k, edges[0], edges[-1])
    if known is None or x is None:
        return None
    segs, chorus = known
    tl, out = ctx.timeline, np.zeros(len(edges) - 1, bool)
    near = np.nan_to_num(_re_top(_bar_db(x, max(edges[0], 0.0), edges), 90), nan=-120.0) > -HOOK_AUDIBLE_DB
    for i, t in enumerate(edges[:-1]):
        n = tl.native_bar_at(k, t + 0.01)
        seg = next((g for g in segs if g["out_start_bar"] <= n < g["out_end_bar"]), None)
        if seg is None or not near[i]:
            continue
        src = None if seg.get("src_start_bar") is None else seg["src_start_bar"] + n - seg["out_start_bar"]
        out[i] = seg["kind"] == "chorus_copy" or (src is not None and any(a <= src < b for a, b in chorus))
    return out


def instrumental_run(carried: np.ndarray, j0: int, j1: int) -> tuple[int, int] | None:
    """Longest run of False in ``carried`` that touches bars ``[j0, j1)``: (first, last + 1)."""
    best = None
    for a, b in ts._runs(~np.asarray(carried, bool)):
        if a < j1 and b > j0 and (best is None or b - a > best[1] - best[0]):
            best = (int(a), int(b))
    return best


def measure_instrumental(ctx, s: dict, w: dict) -> dict:
    """The stretch across this join with no voice and no chorus of either song. Bars counted."""
    tl = ctx.timeline
    g0, g1 = int(round(tl.bar_at(w["a"]))), int(round(tl.bar_at(w["b"])))
    if g1 <= g0:                                   # a cut: the bar on each side
        g0, g1 = g0 - 1, g0 + 1
    first = max(int(np.ceil(tl.bar_at(tl.decks[s["out_index"]]["solo_s"][0]) - 1e-6)), g0 - INSTRUMENTAL_REACH_BARS, 0)
    last = min(int(np.floor(tl.bar_at(min(tl.decks[s["in_index"]]["solo_s"][1], ctx.duration)) + 1e-6)), g1 + INSTRUMENTAL_REACH_BARS)
    if last <= first:
        return {}
    edges = np.array([tl.bar_time(g) for g in range(first, last + 1)])
    voices = [_voice_bars(ctx, k, edges) for k in (s["out_index"], s["in_index"])]
    if any(v is None for v in voices):
        return {}
    hooks = [_hook_bars(ctx, k, n, edges) for k, n in ((s["out_index"], s["out"]), (s["in_index"], s["in"]))]
    known = all(h is not None for h in hooks)
    carried = voices[0] | voices[1]
    for h in hooks:
        carried = carried | (h if h is not None else False)
    run = instrumental_run(carried, g0 - first, g1 - first)
    m = {"bars": 0, "hook_known": known}
    if run:
        m.update(bars=run[1] - run[0], start_s=round(float(edges[run[0]]), 2), end_s=round(float(edges[run[1]]), 2),
                 seconds=round(float(edges[run[1]] - edges[run[0]]), 2))
    return m


def measure_study(ctx, s: dict, w: dict, m: dict, row: dict | None) -> dict:
    """The numbers the study rules read for one join, with the study's own detectors where they apply."""
    import librosa  # deferred: librosa is heavy and only this path needs it
    tl, a, b = ctx.timeline, w["a"], w["b"]
    gs, ge = int(round(tl.bar_at(a))), int(round(tl.bar_at(b)))
    first, last = max(gs - STUDY_BARS, 0), ge + STUDY_BARS
    edges = np.array([tl.bar_time(g) for g in range(first, last + 1)])
    edges = edges[edges <= ctx.duration]
    i0, i1 = gs - first, ge - first
    st: dict = {"join_bars": int(m["bars"]), "join_seconds": m["seconds"]}
    cut = m["seconds"] < CUT_S
    st["family"] = next((f["technique"] for f in ts.classify({"overlap_bars": int(m["bars"]), "cut_width_beats": 0.6 if cut else 4.0})
                         if f["technique"] in FAMILIES), None)
    if len(edges) < 8 or not 1 <= i0 <= i1 < len(edges) - 1:
        return st
    t0, x = edges[0], ctx.seg(edges[0], edges[-1])
    # tempo, with half and double time as one pulse
    tempo = np.asarray(tl.tempo, float)
    if ge < len(tempo):
        st["tempo_gap_pct"] = round(_tempo_gap(float(np.median(tempo[ge:ge + 8]) / np.median(tempo[max(gs - 8, 0):max(gs, 1)]))), 2)
        st["tempo_drift_pct"] = round(_tempo_gap(float(tempo[max(gs - 1, 0)] / tempo[max(gs - 1 - STUDY_BARS, 0)])), 2)
    # the change zone, as the study reads it: bars where neither song leads
    P, times, _ = ts.logfreq_power(np.asarray(x, np.float32), hop=2048)    # bar means: a coarse hop saves the memory
    L = ts.db(P)
    rows = [np.searchsorted(times, e - t0) for e in edges]
    spec = np.stack([L[u:max(u + 1, v)].mean(axis=0) for u, v in zip(rows, rows[1:])])
    pa, pb, *_ = ts.song_presence(spec, np.arange(0, min(8, i0)), np.arange(max(i1, len(spec) - 8), len(spec)))
    lo, hi = ts.transition_zone(pa, pb, int(round(0.5 * (i0 + i1))))
    st["zone_bars"] = max(int(hi - lo), int(m["bars"]))    # the planned join is a floor: the reading is +-2 bars at best
    # low end of the mix, last 2 bars before the seam and first 2 after the zone, against its own p90 on that side
    end = i0 if m.get("generated") or cut else i1          # outgoing is gone at a bridge's start
    bass, kicks = _split_low(x)
    low = _bar_db(bass, t0, edges, LOW_RATE)
    if end >= 2:
        st["exit_low_end_db"] = _mean_db(_re_top(low[:end], 90)[-2:])
    st["entry_low_end_db"] = _mean_db(_re_top(low[i1:], 90)[:2])
    q = _deck(ctx, s["out_index"], t0, edges[-1])
    if q is not None and np.any(q) and end >= 2:
        st["exit_low_end_deck_db"] = _mean_db(_re_top(_bar_db(band(q, SR, None, 150), t0, edges)[:end], 90)[-2:])
    # drums and the kick gap, from the mix: a kit no deck holds still counts as drums
    kick = _re_top(_bar_db(kicks, t0, edges, LOW_RATE), 75)
    if st.get("tempo_gap_pct", 0.0) > BIG_GAP_PCT:         # full-band drums only where a rule reads them
        drums = _re_top(_bar_db(librosa.effects.percussive(np.asarray(x, np.float32)), t0, edges), 75)
        zone = drums[min(lo, i0):max(hi, i1, min(lo, i0) + 1)]
        st["zone_lowest_drums_db"] = round(float(np.nanmin(zone)), 2) if np.isfinite(zone).any() else None
    gap = 0
    while end - gap - 1 >= 0 and gap < 4 and np.nan_to_num(kick[end - gap - 1], nan=0.0) <= -12.0:
        gap += 1
    st["kick_gap_bars"] = gap
    # a voice within 2 bars on a side
    vo, vi = [_voice_bars(ctx, k, edges) for k in (s["out_index"], s["in_index"])]
    if vo is not None and vi is not None:
        st["vocal_near_seam"] = bool(vo[max(i0 - 2, 0):i0].any() or vi[i1:i1 + 2].any())
    # level
    double = (m.get("layers") or {}).get("per_bar")
    if double and m["bars"] >= 4:
        st["both_bass_bars"] = int(sum(r["bass"] >= 2 for r in double))
    net = (m.get("energy") or {}).get("net_step_lu")
    if net is not None:
        st["energy_step_lu"] = abs(float(net))
    if not cut:
        before = short_term_lufs(ctx.seg(edges[max(i0 - 4, 0)], a, mono=False), ctx.rate, win_s=edges[i0] - edges[max(i0 - 4, 0)])[1]
        inside = short_term_lufs(ctx.seg(a, b, mono=False), ctx.rate, win_s=b - a)[1]
        if len(before) and len(inside):
            st["zone_level_lu"] = round(float(inside[0] - before[0]), 2)
    else:                                          # the render's own cut against its grid; beats.py hears the phase
        beats = np.asarray(tl.beats_between(a - 2.0, a + 2.0), float)
        if len(beats):
            st["cut_from_beat_ms"] = round(float(np.abs(beats - a).min()) * 1000.0, 1)
    # key, reported only
    ka, kb = tl.decks[s["out_index"]]["track"].get("camelot"), tl.decks[s["in_index"]]["track"].get("camelot")
    if ka and kb:
        st["camelot_distance"] = camelot_distance(ka, kb)
    # any scratch placed at this join
    fx = next((f for f in ctx.report.get("transition_fx") or [] if f.get("from") == s["out"] and f.get("to") == s["in"]
               and "scratch" in f"{f.get('type')} {f.get('sound')} {f.get('chosen')}"), None)
    if fx and fx.get("end_s") is not None:
        y = ctx.seg(fx["end_s"] - 4.0 * tl.beat_s(fx["end_s"]) - 1.0, fx["end_s"] + 0.5)
        got = ts.scratch_events(y, SR)["passages"]
        if got:
            p = max(got, key=lambda g: g["strokes"])
            st["scratch_shape"] = {"strokes_per_s": round(p["rate_per_s"], 2), "semitones_per_s": round(p["median_st_per_s"], 1),
                                   "passage_s": round(p["end"] - p["start"], 2)}
    return st


def measure_join(ctx, s: dict, row: dict | None) -> dict:
    """Everything the ratings read for one join. ``row``: its generated-bridge report row, if it has one."""
    w = _windows(ctx, s, row)
    has_overlap = row is None and s["overlap_bars"] > 0
    q = s.get("measures") or {}
    m = {"seconds": round(w["b"] - w["a"], 2), "has_overlap": has_overlap, "generated": row is not None,
         "bars": int(row.get("bars") or 0) if row else int(s["overlap_bars"]),
         "energy": energy_path(*_short_term(ctx, w), w["a"], w["b"]),
         "balance": band_path(ctx.seg(w["pre0"], w["a"]), ctx.seg(w["a"], w["b"]), ctx.seg(w["b"], w["post1"])),
         "rhythm": measure_rhythm(ctx, s, w), "layers": measure_layers(ctx, s, w),
         "harmony": measure_harmony(ctx, s, w, has_overlap), "sense": measure_sense(ctx, w),
         "double_bass_bars": q.get("double_bass_bars"), "vocal_overlap_s": q.get("vocal_overlap_s")}
    m["instrumental"] = measure_instrumental(ctx, s, w)
    m["study"] = measure_study(ctx, s, w, m, row)
    return m


def _short_term(ctx, w: dict) -> tuple[np.ndarray, np.ndarray]:
    t, l = short_term_lufs(ctx.seg(w["pre0"], w["post1"], mono=False), ctx.rate, win_s=3.0, hop_s=0.5)
    return t + w["pre0"], l


# --------------------------------------------------------------------------- rating
def _dim(rating: float | None, reasons: list[str], evidence: dict, why_not: str | None = None) -> dict:
    if rating is None:
        return {"status": "not judged", "rating": None, "reasons": [why_not or "no evidence"], "evidence": _py(evidence)}
    return {"status": "judged", "rating": round(float(rating), 1), "reasons": reasons, "evidence": _py(evidence)}


def _no_voice_s(m: dict) -> float | None:
    """Seconds with instruments only, when somebody sings near this join. None: not known or no singing near."""
    lay = m.get("layers") or {}
    if "vocal_bars_share" not in lay or not lay.get("vocal_near"):
        return None
    return (1.0 - lay["vocal_bars_share"]) * m["seconds"]


def rate_harmony(m: dict, std: dict) -> dict:
    h, M = m.get("harmony") or {}, std["measures"]
    ev = {k: h.get(k) for k in ("clash", "clash_bars", "clash_per_bar", "stacked_clash", "harmony_gap_db", "notes_shared",
                                "chord_pairs") if h.get(k) is not None}
    pairs = ", ".join(p.replace("/", " against ") for p in (h.get("chord_pairs") or [])[:2])
    shared = (f" The notes of the two songs overlap {h['notes_shared']:.2f} (1 is the same notes)."
              if h.get("notes_shared") is not None else "")
    if "clash" in h:
        r = rate(h["clash"], M["clash"])
        n, bars = h.get("clash_bars", 0), len(h.get("clash_per_bar") or [])
        if r >= 8:
            why = f"The two songs' chords sit well together (clash {h['clash']:.0f} of 100)."
        elif r >= 6:
            why = f"The chords mostly get along, with some rub in {n} of {bars} bars (clash {h['clash']:.0f} of 100)."
        else:
            why = (f"The two songs' chords rub for {n} of {bars} bars (clash {h['clash']:.0f} of 100)"
                   + (f", mostly {pairs}." if pairs else "."))
        return _dim(r, [why + shared], ev)
    if "harmony_gap_db" in h and "stacked_clash" in h:
        ra, rb = rate(h["harmony_gap_db"], M["harmony_gap_db"]), rate(h["stacked_clash"], M["stacked_clash"])
        whys = []
        whys.append(f"Harmony all but goes away for {m['seconds']:.0f} s ({h['harmony_gap_db']:.0f} dB under the songs): "
                    "nothing leads the ear from one song's chords to the next." if ra < 5 else
                    f"Some harmony carries through the join ({h['harmony_gap_db']:.0f} dB under the songs).")
        whys.append(f"The two songs sit far apart harmonically (they would clash {h['stacked_clash']:.0f} of 100)"
                    + (f", mostly {pairs}." if pairs else ".") if rb < 5 else
                    f"The two songs are close enough harmonically ({h['stacked_clash']:.0f} of 100).")
        return _dim(0.5 * (ra + rb), whys, ev)
    if "stacked_clash" in h:
        r = rate(h["stacked_clash"], M["stacked_clash"])
        return _dim(r, [f"A cut with nothing carrying the chords across: the two songs would clash {h['stacked_clash']:.0f} of 100"
                        + (f", mostly {pairs}." if pairs and r < 5 else ".")], ev)
    return _dim(None, [], ev, "No harmony evidence: the per-deck signals or the music module are missing.")


def rate_rhythm(m: dict, std: dict) -> dict:
    r, s, M = m.get("rhythm") or {}, m.get("sense") or {}, std["measures"]
    parts, whys = [], []
    if "tempo_move_pct" in r:
        a = rate(r["tempo_move_pct"], M["tempo_move_pct"])
        cut = m.get("seconds", 1.0) < CUT_S        # a cut to a new tempo is a jump on purpose, not a ramp to sit through
        b = a if cut else rate(r["tempo_per_bar_pct"], M["tempo_per_bar_pct"])
        parts.append(min(a, b))
        whys.append(f"Tempo holds ({r['bpm_from']:.0f} to {r['bpm_to']:.0f} BPM)." if min(a, b) >= 8 else
                    f"The cut jumps tempo {r['tempo_move_pct']:.0f} % ({r['bpm_from']:.0f} to {r['bpm_to']:.0f} BPM)." if cut else
                    f"Tempo moves {r['tempo_move_pct']:.0f} % ({r['bpm_from']:.0f} to {r['bpm_to']:.0f} BPM"
                    + (", counting half time" if abs(r["bpm_to"] / max(r["bpm_from"], 1.0) - 1) > 0.4 else "")
                    + f"), up to {r['tempo_per_bar_pct']:.0f} % within a bar: you hear the ground move.")
    if "flam_ms" in r:
        c = rate(r["flam_ms"], M["flam_ms"])
        parts.append(c)
        whys.append(f"The two sets of drums line up ({r['flam_ms']:.0f} ms apart)." if c >= 8 else
                    f"The two sets of drums sit {r['flam_ms']:.0f} ms apart: a flam.")
    if "groove_with" in s:
        c = rate(s["groove_with"], M["groove_with"])
        parts.append(c)
        whys.append("The hits fall where the songs put them." if c >= 8 else
                    f"The drums in the join play a different pattern from the songs (match {s['groove_with']:.2f}).")
    ev = {k: v for k, v in {**r, "groove_with": s.get("groove_with")}.items() if v is not None}
    return _dim(min(parts), whys, ev) if parts else _dim(None, [], ev, "No tempo map or onsets.")


def rate_density(m: dict, std: dict) -> dict:
    lay, M = m.get("layers") or {}, std["measures"]
    if m.get("seconds", 1.0) < CUT_S:
        return _dim(10.0, ["A cut: nothing plays together."], {})
    if "elements_mean" not in lay:
        return _dim(None, [], {}, "No per-deck signals, so what plays at once is unknown.")
    ev = {k: lay.get(k) for k in ("elements_mean", "two_harmony_share", "two_drum_share", "two_harmony_no_vocal_share",
                                  "vocal_bars_share", "two_vocal_bars")}
    ev["double_bass_bars"], ev["vocal_overlap_s"] = m.get("double_bass_bars"), m.get("vocal_overlap_s")
    parts, whys = [rate(lay["elements_mean"], M["elements_mean"])], []
    if lay["elements_mean"] >= 1:
        whys.append(f"About {lay['elements_mean']:.0f} parts play at once out of 8 (vocal, harmony, drums, bass per song)"
                    + (": busy." if parts[0] < 7 else ": room for each."))
    else:
        whys.append("Neither song's deck plays in the join: only added material.")
    silent = _no_voice_s(m)
    if silent is not None:
        v = rate(silent, M["no_voice_s"])
        parts.append(v)
        if v < 8:
            whys.append(f"Nobody sings for {silent:.0f} s next to sung music: instruments on instruments, nothing to follow.")
        elif lay["vocal_bars_share"] >= 0.5:
            whys.append("A vocal stays on top through the join and gives the ear something to follow.")
    tv = m.get("vocal_overlap_s")
    if tv is not None:
        v = rate(tv, M["two_vocal_s"])
        parts.append(v)
        if v < 8:
            whys.append(f"Two vocals sing at once for {tv:.0f} s.")
    v = rate(lay["two_harmony_no_vocal_share"], M["two_harmony_no_vocal_share"])
    parts.append(v)
    if v < 8:
        whys.append(f"Two harmony parts run with no vocal on top for {100 * lay['two_harmony_no_vocal_share']:.0f} % of the join.")
    if m.get("double_bass_bars") is not None:
        v = rate(m["double_bass_bars"], M["double_bass_bars"])
        parts.append(v)
        if v < 8:
            whys.append(f"Two basslines run together for {m['double_bass_bars']:.1f} bars.")
    return _dim(min(parts), whys, ev)


def rate_balance(m: dict, std: dict) -> dict:
    b, M = m.get("balance") or {}, std["measures"]
    if m.get("seconds", 1.0) < CUT_S:
        return _dim(10.0, ["A cut: nothing stacks in any band. A change of tone colour counts under sense."], {})
    if "holes_db" not in b:
        return _dim(None, [], {}, "Too little plain song either side to compare bands.")
    holes, bulges = b["holes_db"], b["bulges_db"]
    scored = [(rate(holes[n], M["low_hole_db" if n in LOW_BANDS else "band_hole_db"]), n, holes[n], "hole")
              for n in holes if n != "air"]
    scored += [(rate(bulges[n], M["band_bulge_db"]), n, bulges[n], "bulge") for n in bulges]
    worst = min(scored)
    whys = [f"{n.capitalize()} fall {d:.0f} dB under both songs: the join sounds hollow there." if kind == "hole" else
            f"{n.capitalize()} stack {d:.0f} dB over both songs: crowded there."
            for r, n, d, kind in sorted(scored) if r < 7][:3]
    return _dim(worst[0], whys or ["Every band stays near where the two songs have it."],
                {"holes_db": holes, "bulges_db": bulges})


def rate_energy(m: dict, std: dict) -> dict:
    e, M = m.get("energy") or {}, std["measures"]
    if "dip_lu" not in e:
        return _dim(None, [], {}, "Too little plain song either side to compare loudness.")
    scored = {k: rate(abs(e[k]), M[k]) for k in ("dip_lu", "bulge_lu", "fall_lu", "rise_lu", "net_step_lu")}
    words = {"dip_lu": "Level sags {:.1f} LU in the join under both songs.",
             "bulge_lu": "Level bulges {:.1f} LU over both songs.",
             "fall_lu": "Level falls {:.1f} LU within 4 s.", "rise_lu": "Level jumps {:.1f} LU within 4 s.",
             "net_step_lu": "The next song sits {:.1f} LU away from the last one."}
    whys = [words[k].format(abs(e[k])) for k, r in sorted(scored.items(), key=lambda x: x[1]) if r < 8][:3]
    return _dim(min(scored.values()), whys or ["Level carries through without a step."], e)


def rate_phrase(m: dict, phrase_faults: list[dict]) -> dict:
    bars = int(m.get("bars") or 0)
    count = 10.0 if bars and bars % 8 == 0 else 9.0 if not bars or bars % 4 == 0 else 6.0
    whys = ["A cut, so no bar count to keep." if not bars else f"The join runs {bars} bars, on the count." if count >= 9 else
            f"The join runs {bars} bars: not a 4 or 8 count, so it lands away from the phrase a DJ counts."]
    worst = max((float(f["severity"]) * float(f.get("confidence") or 1.0) for f in phrase_faults), default=0.0)
    if phrase_faults:
        top = max(phrase_faults, key=lambda f: float(f["severity"]) * float(f.get("confidence") or 1.0))
        whys.append(top["title"] + ".")
    return _dim(count - 6.0 * worst, whys, {"bars": bars, "faults": [f["code"] for f in phrase_faults]})


def rate_sense(m: dict, std: dict) -> dict:
    h, r, s, M = m.get("harmony") or {}, m.get("rhythm") or {}, m.get("sense") or {}, std["measures"]
    threads: dict[str, float] = {}
    silent = _no_voice_s(m)
    if silent is not None and m.get("seconds", 1.0) >= CUT_S:
        threads["voice"] = rate(silent, M["no_voice_s"])
    if "clash" in h:
        threads["harmony"] = rate(h["clash"], M["clash"])
    elif "harmony_gap_db" in h:
        threads["harmony"] = rate(h["harmony_gap_db"], M["harmony_gap_db"])
    elif "stacked_clash" in h:
        threads["harmony"] = rate(h["stacked_clash"], M["stacked_clash"])
    if "tempo_move_pct" in r:
        threads["tempo"] = rate(r["tempo_move_pct"], M["tempo_move_pct"])
    if "groove_with" in s:
        threads["groove"] = rate(s["groove_with"], M["groove_with"])
    like = None
    if "sound_like_out" in s:
        like = 0.5 * (s["sound_like_out"] + s["sound_like_in"])
        threads["tone colour"] = rate(like, M["sound_like"])
    ev = {"threads": {k: round(v, 1) for k, v in threads.items()}, "sound_like_out": s.get("sound_like_out"),
          "sound_like_in": s.get("sound_like_in")}
    ins = m.get("instrumental") or {}
    if "bars" in ins:
        threads["a voice or a chorus"] = rate(ins["bars"], M["instrumental_bars"])
    ev["threads"] = {k: round(v, 1) for k, v in threads.items()}
    if len(threads) < 3:
        return _dim(None, [], ev, "Too few threads could be measured.")
    edge = float(std["broken_thread_rating"])
    broken = [k for k, v in threads.items() if v < edge]
    held = [k for k, v in threads.items() if v >= edge]
    if not broken:
        whys = ["One move: " + ", ".join(held) + " all carry from one song to the next."]
    elif len(broken) == 1:
        whys = [f"{broken[0].capitalize()} breaks, but {', '.join(held)} carry the move."]
    elif len(broken) >= len(threads) / 2:
        whys = [f"{', '.join(b.capitalize() for b in broken)} all break at once and little carries over"
                + (f" ({', '.join(held)} only)" if held else "")
                + ": it sounds like unrelated things one after another, not one song moving into the next."]
    else:
        whys = [f"{', '.join(b.capitalize() for b in broken)} break together; {', '.join(held)} carry the move."]
    if like is not None and like < 0.6:
        whys.append(f"Little of either song is left in the sound (likeness {s['sound_like_out']:.2f} to the first, "
                    f"{s['sound_like_in']:.2f} to the next).")
    if threads.get("a voice or a chorus", 10.0) <= edge:
        whys.append(f"For {ins['bars']} bars nobody sings and neither song's chorus plays: instrumental on instrumental, "
                    "nothing a listener knows to hold on to.")
    return _dim(float(np.mean(list(threads.values()))), whys, ev)


def word(r: float) -> str:
    return "good" if r >= 8 else "fine" if r >= 6 else "weak" if r >= 4 else "bad"


# id -> (key in the join's study numbers, unit, what it means when flagged, when it holds)
JOIN_RULES = {
    "exit_low_end": ("exit_low_end_db", "dB", "The low end is still up in the last 2 bars before the seam ({v:.0f} dB against its own level): DJs clear it first.",
                     "The low end clears before the seam ({v:.0f} dB)."),
    "entry_low_end": ("entry_low_end_db", "dB", "The next song's bass is on from its first bars ({v:.0f} dB): DJs often bring it in later.",
                      "The next song's bass waits ({v:.0f} dB)."),
    "double_bass_stem": ("both_bass_bars", "bars", "Both basslines read as present for {v:.0f} bars of the join.", "Both basslines overlap {v:.0f} bars at most."),
    "big_gap_drums": ("zone_lowest_drums_db", "dB", "A big tempo gap, and the drums never fall away (lowest bar {v:.0f} dB): DJs pull them out to cross one.",
                      "A big tempo gap, and the drums fall away ({v:.0f} dB), as DJs do."),
    "big_gap_zone": ("zone_bars", "bars", "A big tempo gap dragged out over {v:.0f} bars: DJs cross one in about 4 or 5.",
                     "A big tempo gap crossed in {v:.0f} bars."),
    "big_gap_vocal": ("vocal_near_seam", "", "A big tempo gap with no voice near it on either side: nothing to carry the listener across.",
                      "A voice is near the seam across this big tempo gap."),
    "tempo_drift": ("tempo_drift_pct", "%", "The tempo is moving {v:.1f} % before the seam: you hear the ground shift.", "Tempo stays steady before the seam ({v:.1f} %)."),
    "energy_step": ("energy_step_lu", "LU", "The level steps {v:.1f} LU across the join.", "The level step across the join is {v:.1f} LU."),
    "zone_level": ("zone_level_lu", "LU", "The join sits {v:+.1f} LU from the bars before it.", "The join holds its level ({v:+.1f} LU)."),
    "cut_on_beat": ("cut_from_beat_ms", "ms", "The cut lands {v:.0f} ms off the beat.", "The cut lands on the beat ({v:.0f} ms)."),
    "key_soft": ("camelot_distance", "Camelot steps", "", "{v:.0f} Camelot steps apart: reported only, key alone never blocks."),
}


RULE_BASIS = {"energy_step": "p90 across the 5 sets (docs/TRANSITION-STUDY.md section 9)",   # the JSON holds only the limit for these
              "zone_level": "p10 and p90 across the 5 sets (section 9)", "scratch_shape": "the routine sets (section 6)",
              "cut_on_beat": "study: 48 % of quick cuts land within 60 ms of a beat (section 3)"}


def _flagged(rule: dict, v) -> bool:
    if "require" in rule:
        return bool(v) != bool(rule["require"])
    if "range" in rule:
        return not rule["range"][0] <= v <= rule["range"][1]
    if "flag_above" in rule:
        return v > rule["flag_above"]
    return "flag_below" in rule and v < rule["flag_below"]


def _rule_row(rule: dict, value, unit: str, flagged: bool, says: str) -> dict:
    limit = {k: rule[k] for k in ("flag_above", "flag_below", "range", "require") if k in rule}
    return {"id": rule["id"], "measure": rule["measure"], "value": value, "unit": unit, "limit": limit,
            "status": "flag" if flagged else "ok", "advisory": bool(rule.get("advisory")), "says": says,
            "evidence": {k: v for k, v in rule.items() if k.startswith("reference")} or {"basis": RULE_BASIS[rule["id"]]},
            "provisional": PROVISIONAL}


def study_rules(st: dict, std: dict) -> list[dict]:
    """One row per rule that applies to this join: measure, value, limit, reference evidence, plain words."""
    rules, out = std.get("study_rules") or {}, []
    big = (st.get("tempo_gap_pct") or 0.0) > BIG_GAP_PCT
    for rid, (key, unit, bad, fine) in JOIN_RULES.items():
        rule, v = rules.get(rid), st.get(key)
        if rule is None or v is None or (rid.startswith("big_gap") and not big):
            continue
        if rid == "key_soft":                      # the study: key is not a gate. Never flagged, never costs.
            row = _rule_row(rule, v, unit, False, fine.format(v=v))
            row["status"] = "reported"
            out.append(row)
            continue
        f = _flagged(rule, v)
        out.append(_rule_row(rule, v, unit, f, (bad if f else fine).format(v=float(v))))
        alone = st.get("exit_low_end_deck_db")
        if rid == "exit_low_end" and alone is not None:
            out[-1]["outgoing_deck_alone_db"] = alone
            if f:
                out[-1]["says"] += f" The outgoing song alone reads {alone:.0f} dB: the rest is the next song already under it."
    sc, rule = st.get("scratch_shape"), rules.get("scratch_shape")
    if sc and rule:
        off = [k for k in ("strokes_per_s", "semitones_per_s", "passage_s") if not rule[k][0] <= sc[k] <= rule[k][1]]
        out.append(_rule_row(rule, sc, "", bool(off), f"The scratch sits outside what DJs do on {', '.join(off)}." if off
                             else "The scratch moves like the ones DJs play."))
        out[-1]["limit"] = {k: rule[k] for k in ("strokes_per_s", "semitones_per_s", "passage_s")}
    return out


def study_cost(rows: list[dict], std: dict) -> float:
    """What the flagged rules take off a join. Advisory rules take nothing."""
    return sum(float(std["study_rule_cost_big_gap"] if r["id"].startswith("big_gap") else std["study_rule_cost"])
               for r in rows if r["status"] == "flag" and not r["advisory"])


def set_rules(joins: list[dict], std: dict) -> list[dict]:
    """Rules over a whole set: is every join the same move, and is there ever a kick gap?"""
    rules, out = std.get("study_rules") or {}, []
    rows = [j.get("study") or {} for j in joins]
    bars = [r["join_bars"] for r in rows if "join_bars" in r]
    if "zone_variety" in rules and len(bars) >= 3:
        spread = float(np.percentile(bars, 90) - np.percentile(bars, 10))
        f = _flagged(rules["zone_variety"], spread)
        out.append(_rule_row(rules["zone_variety"], round(spread, 1), "bars", f,
                             f"Every join runs about the same length (spread {spread:.0f} bars across {len(bars)} joins): "
                             "real sets change the length from join to join." if f else
                             f"Join lengths vary (spread {spread:.0f} bars across {len(bars)} joins)."))
    fam = [r["family"] for r in rows if r.get("family")]
    if "one_shape" in rules and fam:
        top = max(sorted(set(fam)), key=fam.count)
        share = fam.count(top) / len(fam)
        f = _flagged(rules["one_shape"], share)
        out.append(_rule_row(rules["one_shape"], round(share, 3), "share", f,
                             f"One shape on every join: {fam.count(top)} of {len(fam)} are the same move ({top.replace('_', ' ')}). "
                             "No DJ set in the study goes over 57 %: it starts to sound like a formula." if f else
                             f"The moves vary: the commonest ({top.replace('_', ' ')}) is {fam.count(top)} of {len(fam)}."))
    rule = rules.get("kick_gap_in_set")
    gaps = [r["kick_gap_bars"] for r in rows if "kick_gap_bars" in r]
    if rule and len(gaps) >= int(rule["min_joins"]):
        share = sum(g >= 1 for g in gaps) / len(gaps)
        f = _flagged(rule, share)
        out.append(_rule_row(rule, round(share, 3), "share", f,
                             f"The kick drops out before only {sum(g >= 1 for g in gaps)} of {len(gaps)} joins: nothing makes the next song land." if f
                             else f"The kick drops out before {sum(g >= 1 for g in gaps)} of {len(gaps)} joins."))
    return out


def rate_join(m: dict, std: dict | None = None, phrase_faults: list[dict] | None = None) -> dict:
    """Ratings, reasons and a one-line summary for one join's measures."""
    std = std or load_standards()
    dims = {"harmony": rate_harmony(m, std), "sense": rate_sense(m, std), "density": rate_density(m, std),
            "balance": rate_balance(m, std), "energy": rate_energy(m, std), "rhythm": rate_rhythm(m, std),
            "phrase": rate_phrase(m, phrase_faults or []),
            "quality": _dim(None, [], {}, "Nothing here hears audio quality: artefacts, a dirty loop, a dull stem.")}
    judged = {k: d["rating"] for k, d in dims.items() if d["status"] == "judged"}
    w = std["weights"]
    mean = sum(judged[k] * w[k] for k in judged) / sum(w[k] for k in judged) if judged else 0.0
    musical = [judged[k] for k in std["musical_dimensions"] if k in judged]
    rating = min(mean, min(musical) + float(std["musical_margin"])) if musical else mean
    rows = study_rules(m["study"], std) if "study" in m else []
    rating = max(1.0, rating - study_cost(rows, std))
    ordered = sorted(judged, key=judged.get)
    bad = [k for k in ordered if judged[k] < 6]
    bad.sort(key=lambda k: k != "sense")          # whether it makes sense comes first
    if bad:
        summary = f"{word(rating).capitalize()}: " + " ".join(dims[k]["reasons"][0] for k in bad[:3])
    else:
        summary = f"{word(rating).capitalize()}: " + " ".join(dims[k]["reasons"][0] for k in ("sense", "harmony") if k in judged)
    good = [k for k in reversed(ordered) if judged[k] >= 8][:3]
    if good and bad:
        summary += f" Holding up: {', '.join(good)}."
    return {"rating": round(float(rating), 1), "word": word(rating), "summary": summary, "dimensions": dims,
            "not_judged": [k for k, d in dims.items() if d["status"] != "judged"], "provisional": bool(std.get("provisional")),
            "study_rules": rows, "study": m.get("study") or {}, "instrumental": m.get("instrumental") or {}}


# --------------------------------------------------------------------------- the whole mix
def _phrase_faults(findings: list[dict], s: dict, tl) -> list[dict]:
    return [f for f in findings if f.get("code") in PHRASE_CODES
            and ((f.get("where") or {}).get("seam") == s["index"]
                 or (f.get("time_s") is not None and s["overlap_start_s"] - 0.5 <= f["time_s"] <= s["handover_s"] + 0.5))]


def judge(ctx, findings: list[dict] | None = None, std: dict | None = None) -> dict:
    """Every join of a render, in mix order. ``findings``: what the other critics found (dicts)."""
    std = std or load_standards()
    tl, rows, out = ctx.timeline, bridge_rows(ctx.report), []
    for s in tl.seams:
        m = measure_join(ctx, s, rows.get((s["out"], s["in"])))
        j = rate_join(m, std, _phrase_faults(findings or [], s, tl))
        j.update(seam=s["index"], name=f"{s['out']} -> {s['in']}", out=s["out"], **{"in": s["in"]}, time_s=round(s["handover_s"], 3),
                 timestamp=mmss(s["handover_s"]), kind=("generated join" if m["generated"] else "blend" if m["has_overlap"] else "cut"),
                 seconds=m["seconds"], bars=m["bars"], verdict=verdict_of(j["rating"]))
        out.append(_py(j))
    return {"joins": out, "set_rules": set_rules(out, std), "provisional": bool(std.get("provisional")),
            "sanity_checked_on": "one mix the owner graded, 7 joins: not validation",
            "cannot_judge": ["audio quality", "surprise and payoff", "taste and vibe", "whether a clash or a jump was meant"]}


def verdict_of(rating: float) -> str:
    """The report's verdict words for one join's rating: below 4 nobody should hear it."""
    return "reject" if rating < 4.0 else "revise" if rating < 8.0 else "pass"


def _rule_finding(r: dict, time_s, where: dict, severity: float) -> Finding:
    """Confidence 0.5 keeps every study finding under the 0.5 that blocks a mix: no ear has checked these limits."""
    return Finding("transition", f"study_{r['id']}", time_s, severity, f"Against the study: {r['id']}", r["says"],
                   {k: r[k] for k in ("measure", "value", "unit", "limit", "evidence", "provisional")}, {}, where, confidence=0.5)


def instrumental_findings(judged: dict, std: dict | None = None) -> list[Finding]:
    """The long stretches with no voice and no chorus across a join."""
    std = std or load_standards()
    limit, out = int(std["instrumental_flag_bars"]), []
    for j in judged["joins"]:
        ins = j.get("instrumental") or {}
        if ins.get("bars", 0) >= limit:
            known = ins.get("hook_known")
            out.append(Finding(
                "transition", "instrumental_on_instrumental", ins["start_s"], ramp(ins["bars"], limit, 2 * limit, 0.65, 1.0),
                f"{ins['bars']} bars of instrumental on instrumental at {j['name']}",
                f"For {ins['bars']} bars ({ins['seconds']:.0f} s) across this join nobody sings and neither song's chorus plays"
                + ("" if known else " (a song's structure is unknown, so this reads voice only)")
                + ": nothing a listener knows to hold on to.",
                {"bars": ins["bars"], "seconds": ins["seconds"], "start_s": ins["start_s"], "end_s": ins["end_s"], "hook_known": known,
                 "measure": "longest run of bars across the join with no vocal and no chorus of either song",
                 "limit_bars": limit, "provisional": "limit from one join the owner rejected and 2 he called fine"},
                {}, {"seam": j["seam"], "out": j["out"], "in": j["in"]}, confidence=0.8 if known else 0.4))
    return out


def set_findings(judged: dict) -> list[Finding]:
    """Flagged set rules, as whole-mix findings."""
    return [_rule_finding(r, None, {}, 0.5) for r in judged.get("set_rules") or [] if r["status"] == "flag" and not r["advisory"]]


def advisory_of(judged: dict) -> list[Finding]:
    """Flagged advisory rules: reported beside the score, never in it."""
    out = [_rule_finding(r, j["time_s"], {"seam": j["seam"], "out": j["out"], "in": j["in"]}, 0.3)
           for j in judged["joins"] for r in j.get("study_rules") or [] if r["status"] == "flag" and r["advisory"]]
    return out + [_rule_finding(r, None, {}, 0.3) for r in judged.get("set_rules") or [] if r["status"] == "flag" and r["advisory"]]


def findings_of(judged: dict, std: dict | None = None) -> list[Finding]:
    """One finding per weak join, so reports and the web's notes name it, then the instrumental stretches and flagged
    study rules. No ``fix``: there is no engine knob for them."""
    std = std or load_standards()
    edge = float(std["weak_rating"])
    out = [Finding("transition", "transition_weak", j["time_s"], (edge - j["rating"]) / edge,
                   f"Weak transition {j['name']} ({j['rating']}/10)", j["summary"], {"rating": j["rating"]}, {},
                   {"seam": j["seam"], "out": j["out"], "in": j["in"]}, confidence=0.5)
           for j in judged["joins"] if j["rating"] < edge]
    out += instrumental_findings(judged, std) + set_findings(judged)
    out += [_rule_finding(r, j["time_s"], {"seam": j["seam"], "out": j["out"], "in": j["in"]}, 0.7 if r["id"].startswith("big_gap") else 0.4)
            for j in judged["joins"] for r in j.get("study_rules") or [] if r["status"] == "flag" and not r["advisory"]]
    return out
