"""Repair weak joins: re-render one join with the engine's other shapes, keep the best, splice it back.

Off by default: nothing in the pipeline calls this. ``tools/listener/run_set.py --repair`` runs it on a test set
it has just rendered, because the repair needs the decks and the chooser's shapes in memory.

For each flagged join ``k``, the two decks are rendered alone (``mix.plan`` + ``mix.render``):

- once with the join's own shape. This is the baseline: same engine, same context.
- once per alternative below.

The critic (``ears``, its rating of that one join) and the listener score each render. The best alternative
replaces the join only when two conditions hold:

- its combined score beats the baseline by ``MARGIN``;
- the critic rates it no more than ``CRITIC_SLACK`` lower.

Then ``splice.plan_splice`` finds where the re-render and the mix agree and puts the re-render in. Every
other join keeps its exact samples.

The alternatives are the engine's own shapes (``chooser``):

- a longer blend;
- the 4-bar blend whose incoming bass lands on the one (a bass-swap bar);
- a cut on the phrase;
- the cut with the echo-out;
- the high-pass filter sweep.

Scratch is left out until PR #242 (scratch transitions) lands.

Limits:

- A new shape can change the tempo rides around the join, so the splice can reach up to ``splice.REACH_S``
  past it, and the rest of the mix may move by ``shift_s``.
- The combined score is two heuristics averaged, not the owner's ear: an alternative that "wins" still needs
  listening.
"""
from __future__ import annotations

import copy
import json
import logging
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE
from ..audio_io import encode_mp3, load, save_wav, write_json
from . import listen, splice

log = logging.getLogger(__name__)

MARGIN = 0.5               # combined score points an alternative must gain over the baseline
CRITIC_SLACK = 0.5         # ... while the critic's join rating may fall at most this much
MAX_GAIN_SPREAD_DB = 1.0   # the re-render's level against the mix may differ this much before and after the join


def alternatives(a, b, rate: int) -> dict:
    """name -> Shape for the join from deck ``a`` to ``b``, built by the chooser's own techniques from its facts."""
    from .. import chooser     # deferred: the chooser pulls librosa, music and reason
    from ..mix.tempo import entry_exit_bpm
    f = chooser.join_facts(a, b, (entry_exit_bpm(a, 8, rate), entry_exit_bpm(b, 8, rate)), rate)
    cut = chooser.quick_cut(f)
    return {"long_blend": chooser.long_blend(f), "bass_swap_bar": chooser.short_blend(f), "cut_on_phrase": cut,
            "echo_out": replace(cut, technique="echo_out", echo=True, fade_beats=None),
            "filter_sweep": chooser.filter_fade(f)}


def render_pair(pair: list, shape, out_dir: Path) -> str:
    """Render two decks with one join shape into ``out_dir``, with the report the critic and listener read. Returns
    the technique that played: ``mix.plan`` turns any shape into the tempo cut when the tempos can't be matched."""
    from ..mix import plan, render      # deferred: the renderer is only needed here
    out_dir.mkdir(parents=True, exist_ok=True)
    decks = [copy.copy(d) for d in pair]
    for d in decks:                     # plan and render write into these: the set's own decks stay as they were
        d.info, d.bar_frames = copy.deepcopy(d.info), list(d.bar_frames)
    rep = render(decks, plan(decks, overlap=8, allow_cuts=True, techniques=[shape]), out_dir)
    rep["tracks"] = [{"name": d.name, "bpm": d.bpm, **d.info} for d in decks]
    write_json(out_dir / "mix_report.json", rep)
    return (rep.get("join_techniques") or [shape.technique])[0]


def judge_pair(out_dir: Path, work: Path | None, model: dict | None) -> dict:
    """Critic rating of the one join, the listener's score, and where the join sits in this render."""
    from .. import ears       # deferred: the critic package is heavy
    crit = ears.critique(out_dir, work_dirs=[str(work)] if work else None)
    joins = (crit.get("transitions") or {}).get("joins") or []
    heard = listen.listen(out_dir, model)["joins"]
    if not joins or not heard:
        return {"error": "no join in the two-song render"}
    c, j = float(joins[0]["rating"]), heard[0]
    return {"critic": c, "critic_summary": joins[0]["summary"], "listener": j["score"], "reasons": j["reasons"],
            "features": j["features"], "combined": round(0.5 * (c + j["score"]), 2), "a": j["a"], "b": j["b"]}


def bar_offsets(mix_dir: Path, k: int, shift: float = 0.0):
    """``offsets`` for ``repair_join``: seconds from mix time to the same song bar in a re-render. The outgoing deck is
    read at ``t_in``, the incoming one at ``t_out``. ``shift``: how far earlier repairs moved this part of the mix."""
    from ..ears.common import Timeline       # deferred: as in ``listen.joins_of``

    def timeline(d: Path):
        rep = json.loads((d / "mix_report.json").read_text())
        return Timeline(rep, float(rep.get("duration_s") or 0.0))
    mix_tl = timeline(mix_dir)

    def offsets(alt_dir: Path, t_in: float, t_out: float) -> tuple[float, float]:
        alt_tl = timeline(alt_dir)
        return (alt_tl.prepared_bar_time(0, mix_tl.native_bar_at(k, t_in - shift)) - t_in,
                alt_tl.prepared_bar_time(1, mix_tl.native_bar_at(k + 1, t_out - shift)) - t_out)
    return offsets


def choose(baseline: dict, tried: dict) -> str | None:
    """The alternative that beats the baseline, or None."""
    ok = {n: t for n, t in tried.items() if "combined" in t and t["combined"] >= baseline["combined"] + MARGIN
          and t["critic"] >= baseline["critic"] - CRITIC_SLACK}
    return max(ok, key=lambda n: ok[n]["combined"]) if ok else None


def splice_in(mix: np.ndarray, rate: int, join: dict, base: dict, best: dict, offsets) -> dict:
    """Put the chosen re-render (``best``, with its ``dir``) into the mix: ``{"splice", "audio"}`` or ``{"why"}``."""
    alt = load(Path(best["dir"]) / "mix.wav", rate)
    # the re-render's join may start earlier than the mix's; both end on the same handover
    change = (min(join["a"], join["b"] - (best["b"] - best["a"])) - 1.0, join["b"] + 1.0)
    if offsets is None:          # no timelines: take the handovers to line up
        g_in, g_out = base["b"] - join["b"], best["b"] - join["b"]
    else:                        # the same song bar in both renders, read well outside the change
        g_in, g_out = offsets(Path(best["dir"]), change[0] - splice.REACH_S / 2, change[1] + splice.REACH_S / 2)
    sp = splice.plan_splice(mix, alt, rate, change, guess_in=g_in, guess_out=g_out)
    if sp is None:
        return {"why": "the re-render never matches the mix around the join"}
    if abs(sp["gain_spread_db"]) > MAX_GAIN_SPREAD_DB:
        return {"splice": sp, "why": "the level against the mix differs before and after the join"}
    i0, i1 = int(sp["in_s"] * rate), int(sp["out_s"] * rate)
    return {"splice": sp, "audio": splice.splice(mix, alt, i0, i1, sp["lag_in"], sp["lag_out"], sp["gain"], rate)}


def repair_join(decks: list, shapes: list, k: int, mix: np.ndarray, rate: int, join: dict, scratch: Path,
                work: Path | None = None, model: dict | None = None, *, render=render_pair, judge=judge_pair,
                alts: dict | None = None, offsets=None) -> dict:
    """Try the alternatives on join ``k`` (``join``: the mix's own listener row with ``a``/``b``). Returns the account
    and, when a repair is kept, ``audio`` (the whole mix with the join replaced) and ``splice``. ``alts`` defaults to
    ``alternatives``; ``offsets`` is ``bar_offsets``, without it the handovers are taken to line up."""
    a, b, own = decks[k], decks[k + 1], shapes[k]
    rep = {"seam": k, "name": join["name"], "own_shape": own.technique, "mix_listener": join["score"],
           "mix_critic": join.get("critic"), "tried": {}}
    base_dir = scratch / f"join{k:02d}_baseline"
    played = render([a, b], own, base_dir) or own.technique
    rep["baseline"] = base = {**judge(base_dir, work, model), "played": played}
    if "error" in base:
        return {**rep, "kept": None, "why": base["error"]}
    heard_as = {played: "baseline"}        # technique that played -> the first try that played it
    for name, shape in (alts if alts is not None else alternatives(a, b, rate)).items():
        if shape.technique == own.technique and shape.echo == own.echo:
            continue
        d = scratch / f"join{k:02d}_{name}"
        try:
            played = render([a, b], shape, d) or shape.technique
            if played in heard_as and played != shape.technique:    # the plan fell back to a sound already judged
                rep["tried"][name] = {"played": played, "same_as": heard_as[played]}
                continue
            heard_as.setdefault(played, name)
            rep["tried"][name] = {**judge(d, work, model), "asked": shape.technique, "played": played, "dir": str(d)}
        except Exception as exc:       # noqa: BLE001 - one shape failing leaves the others to try
            log.exception("join %d: %s failed", k, name)
            rep["tried"][name] = {"error": f"{type(exc).__name__}: {exc}"}
    best = choose(base, rep["tried"])
    if best is None:
        return {**rep, "kept": None, "why": "no alternative beat the join's own shape by the margin"}
    t = rep["tried"][best]
    done = splice_in(mix, rate, join, base, t, offsets)
    if "audio" not in done:
        return {**rep, **done, "kept": None, "candidate": best}
    as_played = "" if t["played"] == t["asked"] else f" (played as {t['played']}: the tempos can't be matched)"
    return {**rep, **done, "kept": best,
            "why": f"{best}{as_played}: combined {t['combined']} against {base['combined']} for the join's own shape"}


def repair_mix(decks: list, shapes: list, mix_dir: Path, weak: list[int], work: Path | None = None,
               model: dict | None = None, keep_renders: bool = False) -> dict:
    """Repair the ``weak`` joins of the render in ``mix_dir`` in order, and write ``mix_repaired.wav``/``.mp3`` and
    ``repair.json``. A repair that moves the rest of the mix moves the later joins with it. ``mix.wav`` is never changed."""
    rate = SAMPLE_RATE
    mix = load(mix_dir / "mix.wav", rate)
    heard = {j["seam"]: j for j in listen.listen(mix_dir)["joins"]}
    scratch = mix_dir / "_repair"
    rows, shift = [], 0.0
    for k in weak:
        j = dict(heard[k], a=heard[k]["a"] + shift, b=heard[k]["b"] + shift)
        r = repair_join(decks, shapes, k, mix, rate, j, scratch, work, model, offsets=bar_offsets(mix_dir, k, shift))
        if r.get("audio") is not None:
            mix = r.pop("audio")
            shift += r["splice"]["shift_s"]
        rows.append(r)
    out = {"mix": str(mix_dir / "mix.wav"), "repaired": [r["seam"] for r in rows if r.get("kept")], "joins": rows,
           "note": "Both scores are uncalibrated heuristics until the owner rates joins; a kept repair still needs his ear."}
    if out["repaired"]:
        save_wav(mix_dir / "mix_repaired.wav", mix, rate)
        encode_mp3(mix_dir / "mix_repaired.wav", mix_dir / "mix_repaired.mp3")
    write_json(mix_dir / "repair.json", out)
    if not keep_renders:
        shutil.rmtree(scratch, ignore_errors=True)
    return out


def summary(out: dict) -> str:
    """One line per repaired-or-not join, for a console."""
    return "\n".join(f"{r['seam']} {r['name']} ({r['own_shape']}): {'kept ' + r['kept'] if r.get('kept') else 'unchanged'}"
                     f" - {r['why']}" for r in out["joins"])
