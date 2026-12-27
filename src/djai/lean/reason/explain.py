"""Why this mix: every pairing and every join in plain English, in the run manifest and ``reasons.md``.

``write_reasons`` reads what the render saved. ``after_render`` runs the critic on the one render, then ``predict.run_saved``:
each difference between what was predicted and what was measured is listed as a bug naming the fact or the rule. It also says
what the scratch rule would have chosen; none plays (``rules.scratch_rule``). Nothing here steers: nothing is re-rendered.

No lyric text reaches a report: pairing sentences and rule reasons hold numbers and chord names, a word link holds a hash.
Web jobs get the reasons from ``cli.render_songs`` but not the comparison or the scratch report. Nobody has listened.
"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict
from pathlib import Path

import numpy as np

from ..audio_io import load, write_json
from ..ears.stemcheck import measure
from ..music.track import Track
from ..scratch import SR, choose_sample, hits_of, scratch_decision
from .predict import run_saved
from .rules import scratch_rule
from .song import understand

log = logging.getLogger(__name__)


def _load(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def reasons(report: dict, set_plan: dict | None) -> dict:
    """The manifest's account: one plain sentence per pairing and per join, with what was refused on the way."""
    plan = (set_plan or {}).get("plan") or {}
    why = plan.get("reasons") or {}
    joins = []
    for r in (report.get("manifest", {}).get("transition_chooser") or {}).get("joins", []):
        row = {"from": r["from"], "to": r["to"], "plays": r["chosen"], "rule": r.get("rule"), "reason": r["reason"]}
        for key in ("rejected_by_dry_run", "plays_despite_dry_run", "clash_why", "unknown", "prediction", "pitch"):
            if r.get(key):
                row[key] = r[key]
        joins.append(row)
    fixed = (report.get("manifest", {}).get("transition_chooser") or {}).get("fixed")
    if fixed and not joins:
        joins = [{"from": h["from"], "to": h["to"], "plays": fixed, "rule": "fixed", "reason": "The same transition plays on every join."}
                 for h in report.get("handovers", [])]
    return {"needs_attention": report.get("needs_attention", []), "order": (set_plan or {}).get("order"), "opening": why.get("opening"),
            "pairings": [{"from": p["from"], "to": p["to"], "reason": p["sentence"]} for p in why.get("pairs", [])],
            "unavoidable": why.get("unavoidable", []), "joins": joins,
            "facts_missing_everywhere": (report.get("manifest", {}).get("transition_chooser") or {}).get("facts_missing_everywhere", []),
            "note": "Reasons, not a verdict. Scores are heuristics, not probabilities, and nobody has listened."}


def _markdown(acct: dict, comparison: dict | None, scratch: list | None) -> str:
    out = ["# Why this mix", "", "Nobody has listened to this mix. These are the engine's reasons, not a judgement of how it sounds.", ""]
    if acct.get("needs_attention"):
        out += [f"**{line}**" for line in acct["needs_attention"]] + [""]
    if acct.get("facts_missing_everywhere"):
        out += ["**No join had these facts, so the rules that need them could not fire: " + ", ".join(acct["facts_missing_everywhere"]) + ".**", ""]
    if acct.get("order"):
        out += ["## The order", "", " -> ".join(acct["order"]), ""]
    if acct.get("opening"):
        out += [f"{acct['opening']['id']} opens the set.", ""]
    out += [f"- {p['reason']}" for p in acct.get("pairings", [])] + [""]
    if acct.get("unavoidable"):
        out += ["What could not be avoided:", ""] + [f"- {n}" for n in acct["unavoidable"]] + [""]
    out += ["## Each join", ""]
    for j in acct.get("joins", []):
        out += [f"**{j['from']} -> {j['to']}: {j['plays'].replace('_', ' ')}.** {j['reason']}"]
        for tech, why in (j.get("rejected_by_dry_run") or {}).items():
            out += [f"- The dry run ruled out {tech.replace('_', ' ')}: {'; '.join(why)}."]
        if j.get("plays_despite_dry_run"):
            out += [f"- Nothing else could play, so it plays though the dry run says: {'; '.join(j['plays_despite_dry_run'])}."]
        if j.get("clash_why"):
            out += [f"- Harmony: {j['clash_why']}."]
        out += ["- Not known: " + "; ".join(j["unknown"]) + "." if j.get("unknown") else "", ""]
    out = [x for i, x in enumerate(out) if x or not (i and out[i - 1] == "")]
    if comparison is not None:
        out += ["## Prediction against the render", ""]
        if comparison.get("failed"):
            out += [f"Not compared: {comparison['failed']}.", ""]
        for row in comparison.get("joins", []):
            bugs = row["differences"]
            out += [f"**{row['join']}**: " + ("what was predicted is what was measured." if not bugs else f"{len(bugs)} difference{'s' if len(bugs) > 1 else ''}, each a bug to find.")]
            out += [f"- {d['measure']}: predicted {d['predicted']}, measured {d['measured']}. Suspect the {d['suspect']}: {d['why']}." for d in bugs] + [""]
    if scratch is not None:
        out += ["## Scratches: off", "", "None plays in this mix. For the owner's ear, what the rule would have chosen:", ""]
        for s in scratch:
            w = s.get("would_choose") or {}
            pick = f"{w['technique']}, {w['beats']} beats, from the {w['sample_from']} song" if w.get("use") else f"nothing: {w.get('because', s['because'])}"
            out += [f"- {s['from']} -> {s['to']}: {pick}."]
        out += [""]
    return "\n".join(out)


def write_reasons(out_dir: str | Path, *, comparison: dict | None = None, scratch: list | None = None) -> None:
    """``reasons.md`` and ``manifest.reasons`` in ``mix_report.json``, from what the render saved."""
    out = Path(out_dir)
    report = _load(out / "mix_report.json")
    if report is None:
        return
    acct = reasons(report, _load(out / "set_plan.json"))
    manifest = report.setdefault("manifest", {})
    manifest["reasons"] = acct
    if comparison is not None:
        manifest["prediction_vs_render"] = comparison
    if scratch is not None:
        manifest["scratch_would_choose"] = scratch
    write_json(out / "mix_report.json", report)
    (out / "reasons.md").write_text(_markdown(acct, comparison, scratch), encoding="utf-8")


def compare_render(out_dir: str | Path, tracks: str | Path) -> dict:
    """Every disagreement between the dry run and the one render. A failure here says so and costs nothing else."""
    try:
        rows = run_saved(out_dir, tracks)
    except Exception as exc:     # noqa: BLE001 - the mix is done; a report that can't be made must not lose it
        log.exception("no comparison")
        return {"failed": f"{type(exc).__name__}: {exc}"}
    return {"joins": [{"join": r["join"], "technique": r["technique"], "differences": [asdict(d) for d in r["differences"]],
                       "dry_run_says": r["rejected"]} for r in rows]}


def _sample_of(track: Path, cache: dict):
    """The song's scratch sample: a clean word, else a clean hit. Timings only reach the sample chooser, never a word."""
    if track.name in cache:
        return cache[track.name]
    t = Track.open(track)
    stems = {n: load(t.stem_path(n)).astype(np.float32) for n in ("vocals", "drums", "bass", "other")}
    mono = {k: v.mean(axis=1) for k, v in stems.items()}
    rest = mono["bass"] + mono["other"]
    words = [{"start": w.get("start"), "end": w.get("end")} for w in t.words()]
    mix = sum(mono.values())
    numbers = measure(mix, mono["drums"], mono["vocals"], rest, words=words)
    word = choose_sample(stems["vocals"], "word", numbers, words=words, drum_hits_s=hits_of(mono["drums"], SR) / SR)
    cache[track.name] = word if word.ok else choose_sample(stems["drums"], "hit", numbers)
    return cache[track.name]


def scratch_report(report: dict, tracks: str | Path) -> list[dict]:
    """What ``scratch.scratch_decision`` would choose on each join, through ``rules.scratch_rule``: off here, as a report."""
    rows, cache, last_at, last_join, last_tech = [], {}, None, None, None
    tracks = Path(tracks)
    for k, (r, h) in enumerate(zip(report["manifest"]["transition_chooser"]["joins"], report["handovers"])):
        f, a, b = r.get("facts") or {}, tracks / r["from"], tracks / r["to"]
        clean = [understand(p).clean_vocals.value for p in (a, b)]
        at = float(h.get("handover_s") or 0.0)
        entry = float(f.get("entry_db") or 0.0)
        step = "cut" if r["chosen"] not in ("short_blend", "long_blend") else "rise" if entry > 1 else "drop" if entry < -1 else "level"
        proposal = scratch_decision(float(report["tracks"][k + 1]["bpm"]), step, f.get("hold") == "vocal" or not f.get("exit_line_clean", True),
                                    bool(f.get("b_has_line")), all(c is not None and c.clean for c in clean),
                                    None if last_at is None else at - last_at, None if last_join is None else k - last_join, last_tech,
                                    _sample_of(a, cache), _sample_of(b, cache))
        if proposal.get("use"):
            last_at, last_join, last_tech = at, k, proposal["technique"]
        rows.append({"from": r["from"], "to": r["to"], **scratch_rule("long_play", proposal)})
    return rows


def after_render(out_dir: str | Path, tracks: str | Path) -> None:
    """The critic on the one render unless it was just judged, the comparison, the scratch report, and the reasons with all three."""
    out = Path(out_dir)
    judged, mp3 = out / "critique.json", out / "mix.mp3"
    try:
        if not (judged.is_file() and mp3.is_file() and judged.stat().st_mtime >= mp3.stat().st_mtime):
            from ..ears import critique      # deferred: inside the guard, so a critic that will not load cannot lose the mix
            critique(out, work_dirs=[str(tracks)])
    except Exception as exc:     # noqa: BLE001 - the mix is done; a critic failure must not lose it
        log.exception("critic failed")
        write_reasons(out, comparison={"failed": f"the critic could not run: {type(exc).__name__}"})
        return
    scratch = comparison = None           # joins nobody chose (a fixed transition) were not predicted either
    report = _load(out / "mix_report.json") or {}
    if (report.get("manifest") or {}).get("transition_chooser", {}).get("joins"):
        try:
            scratch = scratch_report(report, tracks)
        except Exception as exc:     # noqa: BLE001 - a report on something that doesn't play must not cost the rest
            log.warning("no scratch report: %s: %s", type(exc).__name__, exc)
        comparison = compare_render(out, tracks)
    write_reasons(out, comparison=comparison, scratch=scratch)
