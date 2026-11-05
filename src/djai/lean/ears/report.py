"""``critique(out_dir)``: run every critic on a render and write the producer's review.

Score (``sub_scores``): per transition and per song 10 x prod(1 - 0.35 x e^2)
over that item's findings, e = severity x confidence; overall = their mean pulled
30 % toward the worst 10 % of items, times the same rule on whole-mix findings
(length-aware: long sets do not collapse to 0). The plain product over all
findings is kept as ``score_product``. Weighting (``effective_severity``: how bad, times how far the measurement can be trusted,
``common.CONFIDENCE``) -- one sure severe problem (0.9) costs ~2.8 points, a
handful of cosmetic ones (0.2) cost ~0.1 each, and a noisy measure (a kick-band
accent at confidence 0.4) counts for less than half. Verdict ``pass`` when the
score is >= 8 and no effective severity is >= 0.5, else ``revise`` (``reject``
below 4). ``worst_severity`` is the worst effective severity. A critic that crashed heard
nothing, so the score cannot speak for it: any crash rules out ``pass``, whatever the score,
and ``critics_failed`` plus the top of ``critique.md`` name the critics that crashed.

Strict scoring (``strict_score``, numbers in ``standards.json``, provisional): ``transition_judge`` rates each
join by itself, and the mix's score is held to its worst join's rating, so one bad join can't be averaged away.
That is the score the verdict reads; the older number stays as ``score_before_limits``. A join's rating is its
judge rating, held to what its findings left (``sub_scores``). The mix can't reach 9 while an important dimension
is not judged, and audio quality never is yet, so 8.9 is the top for now. The score says which checks found no
fault: it is not a listening test.

Study rules (``transition_judge``, provisional, 5 DJ sets and no ear): flagged rules take a little off a join's rating and
two whole-set rules (``one_shape``, ``zone_variety``) count as whole-mix findings. They never block alone. Advisory ones
go to ``advisory``. ``instrumental_on_instrumental`` counts like any finding at its join.

The producer checks (``reference.py``) start advisory: their findings go to
``advisory``, same format, and do not touch score, verdict or the revise plan. A code
listed in ``reference.BLOCKING_CODES`` goes to ``findings`` like any other critic's.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np


from . import (beats, bridgecheck, clashes, fxcheck, introcheck, learned, loudness, phrase, phrasestart, reference, revise,
               transition_judge)
from .common import Finding, MixContext, _py, mmss

CRITICS = ("beats", "phrase", "clash", "levels", "fx", "intro", "phrase_start", "bridge", "transition")


def effective(f: dict) -> float:
    """severity x confidence (findings without a confidence count at 1)."""
    return float(f["severity"]) * float(f.get("confidence", 1.0) if f.get("confidence") is not None else 1.0)


BLOCK = 0.5            # a finding this bad (severity x confidence) keeps the verdict from "pass"
WORST_SHARE = 0.10     # the worst 10 % of items (>= 1) ...
WORST_WEIGHT = 0.3     # ... pull the overall score 30 % of the way to their mean


def _item_of(f: dict, tl) -> tuple[str, object]:
    """("transition", seam) | ("song", deck name) | ("mix", None) a finding belongs to."""
    w = f.get("where") or {}
    if "seam" in w:
        return "transition", int(w["seam"])
    deck = w.get("deck") or (f.get("fix") or {}).get("deck")
    t = f.get("time_s")
    if deck is None and t is not None:
        s = next((s for s in tl.seams if s["overlap_start_s"] - 0.5 <= t <= s["handover_s"] + 0.5), None)
        if s is not None:
            return "transition", s["index"]
        d = next((d for d in tl.decks if d["solo_s"][0] <= t <= d["solo_s"][1]), None)
        deck = d["name"] if d else None
    if deck is not None:
        return "song", str(deck)
    return "mix", None


def sub_scores(fd: list[dict], tl) -> dict:
    """Length-aware score: a 0-10 score per transition and per song (the product rule
    on that item's findings), overall = their mean pulled ``WORST_WEIGHT`` toward the
    mean of the worst ``WORST_SHARE`` of items, times the product rule on whole-mix
    findings (true peak, loudness, limiter). A 3-hour set with many small notes no
    longer collapses to 0 while one bad transition still costs points."""
    groups: dict = {("transition", s["index"]): [] for s in tl.seams}
    groups.update({("song", d["name"]): [] for d in tl.decks})
    mix = []
    for f in fd:
        k = _item_of(f, tl)
        (mix if k[0] == "mix" else groups.setdefault(k, [])).append(f)
    items = {k: score_of(v) for k, v in groups.items()}
    vals = sorted(items.values())
    if vals:
        n = max(1, int(np.ceil(WORST_SHARE * len(vals))))
        mean, worst = float(np.mean(vals)), float(np.mean(vals[:n]))
        base = mean - WORST_WEIGHT * (mean - worst)
    else:
        base = 10.0
    overall = round(base * score_of(mix) / 10.0, 1)
    names = {s["index"]: f"{s['out']} -> {s['in']}" for s in tl.seams}
    return {"overall": overall, "items_mean": round(float(np.mean(vals)), 2) if vals else 10.0,
            "mix": score_of(mix),
            "transitions": [{"seam": k[1], "name": names.get(k[1]), "score": v,
                             "findings": len(groups[k])} for k, v in items.items() if k[0] == "transition"],
            "songs": [{"deck": k[1], "score": v, "findings": len(groups[k])}
                      for k, v in items.items() if k[0] == "song"],
            "worst": sorted(({"item": f"{k[0]} {names.get(k[1], k[1]) if k[0] == 'transition' else k[1]}",
                              "score": v} for k, v in items.items()), key=lambda x: x["score"])[:5]}


def score_of(findings: list[dict]) -> float:
    s = 10.0
    for f in findings:
        s *= 1.0 - 0.35 * effective(f) ** 2
    return round(s, 1)


def strict_score(base: float, sub: dict, judged: dict | None, std: dict | None = None) -> dict:
    """The mix's score from its older score, each join's rating and what could not be judged. Sets each join's
    ``rating`` to the lower of its judge rating and what its findings left. ``judged`` None: the judge crashed."""
    std = std or transition_judge.load_standards()
    joins = (judged or {}).get("joins") or []
    faults = {t["seam"]: t["score"] for t in sub.get("transitions") or []}
    for j in joins:
        j["judge_rating"], j["findings_score"] = j["rating"], faults.get(j["seam"])
        j["rating"] = round(min(j["rating"], faults.get(j["seam"], 10.0)), 1)
        j["word"] = transition_judge.word(j["rating"])
        if j["rating"] < j["judge_rating"]:
            j["summary"] = f"{j['word'].capitalize()}: the findings at this join hold it to {j['rating']}. " + j["summary"].split(": ", 1)[-1]
    score, limits = float(base), []
    worst = min(joins, key=lambda j: j["rating"], default=None)
    if worst is not None and worst["rating"] < score:
        score = worst["rating"]
        limits.append(f"held to its worst transition, {worst['name']} at {worst['timestamp']} ({worst['rating']}/10)")
    important = list(std["important_dimensions"])
    missing = important if judged is None else ["quality"] if not joins else [
        d for d in important if any(d in j["not_judged"] for j in joins)]
    cap = float(std["cap_when_not_judged"])
    if missing and score > cap:
        limits.append(f"can't reach 9 with {', '.join(missing)} not judged")
        score = cap
    return {"score": round(score, 1), "limits": limits, "not_judged": missing,
            "worst_transition": {k: worst[k] for k in ("seam", "name", "rating", "word", "summary")} if worst else None,
            "provisional": bool(std.get("provisional"))}


def critique(out_dir: str | Path, *, work_dirs=None, use_learned: bool = False,
             write: bool = True) -> dict:
    t_start = time.time()
    ctx = MixContext(out_dir, work_dirs)
    env = ctx.attack("full")
    findings: list[Finding] = []
    errors = {}
    runs = [("beats", lambda: beats.critique(ctx, env)), ("phrase", lambda: phrase.critique(ctx, env)),
            ("clash", lambda: clashes.critique(ctx)), ("levels", lambda: loudness.critique(ctx, env)),
            ("fx", lambda: fxcheck.critique(ctx)), ("intro", lambda: introcheck.critique(ctx)),
            ("phrase_start", lambda: phrasestart.critique(ctx)), ("bridge", lambda: bridgecheck.critique(ctx))]
    if use_learned:
        runs.append(("learned", lambda: learned.critique(ctx)))
    timing = {}
    for name, fn in runs:
        t0 = time.time()
        try:
            findings += fn()
        except Exception as exc:     # noqa: BLE001 - one broken critic must not hide the others
            import traceback
            errors[name] = f"{type(exc).__name__}: {exc}"
            errors[name + "_trace"] = traceback.format_exc(limit=4)
        timing[name] = round(time.time() - t0, 2)
    t0 = time.time()
    advisory = []
    try:
        for f in reference.critique(ctx):
            (findings if f.code in reference.BLOCKING_CODES else advisory).append(f)
    except Exception as exc:     # noqa: BLE001 - one broken critic must not hide the others
        import traceback
        errors["producer"] = f"{type(exc).__name__}: {exc}"
        errors["producer_trace"] = traceback.format_exc(limit=4)
    timing["producer"] = round(time.time() - t0, 2)
    fd = sorted((f.to_dict() for f in findings), key=lambda f: (-effective(f), f.get("time_s") or 0))
    tl = ctx.timeline
    t0 = time.time()
    judged = None
    try:
        judged = transition_judge.judge(ctx, fd)
    except Exception as exc:     # noqa: BLE001 - one broken critic must not hide the others
        import traceback
        errors["transition"] = f"{type(exc).__name__}: {exc}"
        errors["transition_trace"] = traceback.format_exc(limit=4)
    timing["transition"] = round(time.time() - t0, 2)
    # What the judge hears that a join's rating doesn't already count goes in the sub-scores too; the rest only reports.
    counted = (transition_judge.instrumental_findings(judged) + transition_judge.set_findings(judged)) if judged else []
    sub = sub_scores(fd + [f.to_dict() for f in counted], tl)
    strict = strict_score(sub["overall"], sub, judged)
    if judged:
        fd = sorted(fd + [f.to_dict() for f in transition_judge.findings_of(judged)],
                    key=lambda f: (-effective(f), f.get("time_s") or 0))
        advisory += transition_judge.advisory_of(judged)
    score = strict["score"]
    worst = round(max((effective(f) for f in fd), default=0.0), 3)
    blocking = sum(1 for f in fd if effective(f) >= BLOCK)
    failed = sorted(k for k in errors if not k.endswith("_trace"))
    verdict = "pass" if score >= 8.0 and not blocking and not failed else ("reject" if score < 4.0 else "revise")
    rep = {
        "out_dir": str(ctx.out_dir), "source": ctx.source, "duration_s": round(ctx.duration, 2),
        "score": score, "score_before_limits": sub["overall"], "score_limits": strict, "transitions": judged,
        "verdict": verdict, "critics_failed": failed, "worst_severity": worst, "blocking": blocking,
        "score_product": score_of(fd), "sub_scores": sub,
        "worst_raw_severity": max((f["severity"] for f in fd), default=0.0),
        "counts": {c: sum(1 for f in fd if f["critic"] == c) for c in CRITICS + ("learned",)},
        "findings": fd,
        "advisory": sorted((f.to_dict() for f in advisory), key=lambda f: (-effective(f), f.get("time_s") or 0)),
        "seams": [_py({k: v for k, v in s.items()}) for s in tl.seams],
        "joins": [_py({"deck": j["deck"], "kind": j["kind"], "time_s": j["time_s"],
                       "handover": bool(j.get("handover")), "measures": j.get("measures")})
                  for j in tl.joins],
        "measures": _py({"master": getattr(ctx, "master_measures", None),
                         "song_lufs": getattr(ctx, "song_lufs", None),
                         "energy_flow": getattr(ctx, "energy_flow", None),
                         "fx": getattr(ctx, "fx_measures", None),
                         "bridge": getattr(ctx, "bridge_measures", None),
                         "intro": getattr(ctx, "intro_measures", None),
                         "phrase_start": getattr(ctx, "phrase_measures", None),
                         "reference": getattr(ctx, "reference_rows", None),
                         "learned": getattr(ctx, "learned_scores", None)}),
        "inputs": {"vocal_tracks": ctx.vocals is not None, "deck_tracks": ctx.deck_tracks is not None,
                   "deck_envelopes": ctx.env is not None,
                   "bar_bounds": "report" if ctx.report.get("bar_bounds_s") else "rebuilt from tempo + events"},
        "notes": ctx.notes, "errors": errors, "timing_s": timing,
        "elapsed_s": round(time.time() - t_start, 1),
    }
    rep["revise_plan"] = revise.plan(rep)
    if write:
        (ctx.out_dir / "critique.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
        (ctx.out_dir / "critique.md").write_text(markdown(rep))
    return rep


def _study_section(judged: dict) -> list[str]:
    """Plain words for the study rules. Every line names its number; none of this has been checked by an ear."""
    joins = judged.get("joins") or []
    L = ["## Against the DJ-set study", "",
         "How this mix compares with 5 recorded DJ sets (docs/TRANSITION-STUDY.md). All provisional: these limits come from "
         "those 5 sets and no ear has checked them. Advisory lines never lower a score, and nothing here blocks a mix alone.", ""]
    L += [f"* **{r['id']}**{' (advisory)' if r['advisory'] else ''}: {r['says']} Measure: {r['measure']}; value {r['value']}, limit {r['limit']}."
          for r in judged.get("set_rules") or []]
    big = [(j, r) for j in joins for r in j.get("study_rules") or [] if r["id"].startswith("big_gap")]
    L += [f"* **{r['id']}** at {j['name']}, {j['timestamp']}: {r['says']} Measure: {r['measure']}; value {r['value']}, limit {r['limit']}."
          for j, r in big]
    if not big:
        L.append("* big_gap rules: no join here crosses a tempo gap over 8 %, so they did not apply.")
    other = [(j, r) for j in joins for r in j.get("study_rules") or []
             if not r["id"].startswith("big_gap") and r["status"] != "ok"]
    L += ["", "Per join:", ""] if other else []
    L += [f"* {j['name']}, {r['id']}{' (advisory)' if r['advisory'] else ''}: {r['says']} Measure: {r['measure']}; value {r['value']}, limit {r['limit']}."
          for j, r in other]
    L.append("")
    return L


def markdown(rep: dict) -> str:
    fd = rep["findings"]
    L = [f"# Producer review -- {Path(rep['out_dir']).name}", "",
         f"**Score {rep['score']}/10 -- {rep['verdict'].upper()}** "
         f"({mmss(rep['duration_s'])}, {len(fd)} findings; worst severity x confidence "
         f"{rep['worst_severity']:.2f})", ""]
    strict = rep.get("score_limits") or {}
    if strict.get("limits"):
        L += [f"Score {rep.get('score_before_limits')} before limits; " + "; ".join(strict["limits"]) + ".", ""]
    if strict.get("not_judged"):
        L += [f"**Not judged: {', '.join(strict['not_judged'])}.** Thresholds are provisional. "
              "This score says which checks found no fault; it is not a listening test.", ""]
    failed = rep.get("critics_failed") or []
    if failed:
        L += [f"**INCOMPLETE REVIEW: {len(failed)} critic(s) crashed ({', '.join(failed)}). This mix cannot pass, "
              "and the score only counts the critics that ran.**", ""]
    sub = rep.get("sub_scores") or {}
    if sub.get("worst"):
        L += ["Sub-scores (0-10): items mean " + str(sub.get("items_mean")) + ", whole-mix " + str(sub.get("mix"))
              + "; weakest: " + ", ".join(f"{w['item']} {w['score']}" for w in sub["worst"])
              + f"; {rep.get('blocking', 0)} blocking finding(s)", ""]
    big = [f for f in fd if effective(f) >= 0.5]
    if not fd:
        L += ["Nothing from the critics that ran." if failed else "No check objected. That is not the same as a good mix.", ""]
    else:
        L += ["## Verdict", "",
              (f"{len(big)} thing(s) a listener will notice; fix those before anyone hears this."
               if big else "No single finding is severe." + ("" if rep["score"] >= 8 else " The joins rated below are still the problem.")), ""]
        L += ["## Top issues", "", "| # | When | Sev | Conf | Issue | Producer note |",
              "|---|---|---|---|---|---|"]
        for i, f in enumerate(fd[:12], 1):
            note = f["note"].replace("|", "/")
            L.append(f"| {i} | {f.get('timestamp', '-')} | {f['severity']:.2f} | {f.get('confidence', 1.0):.2f} "
                     f"| {f['title']} | {note} |")
        L.append("")
    if rep["revise_plan"]:
        L += ["## What to change next render", ""]
        for a in rep["revise_plan"]:
            ch = {k: v for k, v in (a["fix"] or {}).items() if k not in ("action", "param")}
            L.append(f"* **{a['code']}** ({a['target']}): {a['engine_param']} -> {a['change']} "
                     f"`{json.dumps(ch, ensure_ascii=False)}`")
        L.append("")
    joins = (rep.get("transitions") or {}).get("joins") or []
    if joins:
        L += ["## Each transition by itself", "",
              "Rated out of 10, worst first. Thresholds are provisional, checked on one graded mix only.", ""]
        for j in sorted(joins, key=lambda j: j["rating"]):
            dims = ", ".join(f"{k} {'not judged' if d['rating'] is None else d['rating']}" for k, d in j["dimensions"].items())
            L += [f"### {j['name']} at {j['timestamp']}: {j['rating']} ({'reject, ' if j['rating'] < 4 else ''}{j['word']}, {j['kind']}, {j['seconds']:.0f} s)", "",
                  j["summary"], "", dims, ""]
            L += [f"* {k}: {r}" for k, d in j["dimensions"].items() for r in d["reasons"] if d["rating"] is not None]
            L.append("")
        L += _study_section(rep["transitions"])
    L += ["## Per transition", ""]
    for s in rep["seams"]:
        m = s.get("measures") or {}
        ba = s.get("beat_alignment") or {}
        L.append(f"* **{s['index'] + 1}. {s['out']} -> {s['in']}** at {mmss(s['handover_s'])} "
                 f"(overlap {s['overlap_bars']} bars from {mmss(s['overlap_start_s'])}): "
                 + ", ".join(f"{k} {v}" for k, v in m.items() if v is not None)
                 + (f", beat phase out/in {ba.get('outgoing_phase_ms')}/{ba.get('incoming_phase_ms')} ms"
                    if ba else ""))
    L.append("")
    if rep["joins"]:
        L += ["## Cuts (beat phase vs plan grid, 2-9 kHz onsets)", ""]
        for j in rep["joins"]:
            m = j.get("measures") or {}
            L.append(f"* {mmss(j['time_s'])} {j['deck']} {j['kind']}{' (handover)' if j['handover'] else ''}: "
                     f"song {m.get('song_phase_ms')} ms, before {m.get('phase_before_ms')} ms, after "
                     f"{m.get('phase_after_ms')} ms, entry offset {m.get('entry_offset_ms')} ms; kick accent "
                     f"after {m.get('beat_accent_after')}")
        L.append("")
    ms = rep["measures"]
    if ms.get("master"):
        L += [f"Master: {ms['master']}", ""]
    if ms.get("song_lufs"):
        L += ["Song loudness in the mix (LUFS): "
              + ", ".join(f"{k} {v:.1f}" for k, v in ms["song_lufs"].items()), ""]
    if ms.get("energy_flow"):
        L += ["Energy flow: " + " -> ".join(f"{e['deck']} {e['energy']:.2f}" for e in ms["energy_flow"])
              + f" ({ms['energy_flow'][0]['source']})", ""]
    if ms.get("fx"):
        L += ["FX audibility (estimated from the mix, region SNR direct/phone dB):", ""]
        L += [f"* {mmss(x['end_s'])} {x['kind']}: {x['region_snr_db']:+.1f} / {x['phone_region_snr_db']:+.1f}"
              for x in ms["fx"]]
        L.append("")
    if ms.get("bridge"):
        L += ["Bridges (planned / measured BPM per bar):", ""]
        L += [f"* {mmss(b['start_s'])} {b['out']} -> {b['in']} ({b['style']}): "
              + ", ".join(f"{x['planned_bpm']:.0f}/" + (f"{x['measured_bpm']:.0f}" if x["measured_bpm"] else "?") for x in b["bars"])
              + f"; riff vs kit {b.get('riff_vs_kit_db')} dB; into the drop {b.get('drop_step_lu')} LU"
              for b in ms["bridge"]]
        L.append("")
    if rep.get("advisory"):
        L += ["## Producer checks (advisory: not in the score or verdict)", "",
              "Compared with aggregate numbers from one person's playlist: unusual for it, not necessarily wrong.", ""]
        L += [f"* {f.get('timestamp', '-')} {f['title']} (sev {f['severity']:.2f}, conf {f['confidence']:.2f}): {f['note']}"
              for f in rep["advisory"]]
        L.append("")
    if rep["notes"] or rep["errors"]:
        L += ["## Limits of this review", ""]
        L += [f"* {n}" for n in rep["notes"]]
        L += [f"* critic error ({k}): {v}" for k, v in rep["errors"].items() if not k.endswith("_trace")]
        L.append("")
    L += ["_Automatic review (djai.lean.ears): heuristics with stated thresholds, not a listening test._", ""]
    return "\n".join(L)
