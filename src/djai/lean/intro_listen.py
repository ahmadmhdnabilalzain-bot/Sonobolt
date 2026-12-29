"""The DJ-approves listening of a built intro, from what was kept of it (DJAI-655).

``keep`` runs at the end of a build. ``listen`` hears the kept version: the DJ's listener (and with ``review`` the
reviewer) blind on the clip, the finished-file check on the delivered MP3; while something stands against it the DJ agent
answers in writing, and only then are the stems read again to build the asked version (``rebuild``). At most
``intro_approve.MAX_VERSIONS`` versions, then approved or rejected.

A build without kept state (made by another tree, or before it) is taken over by ``adopt`` from its MP3 and
``_qa.json``; what those cannot give is said in the report's warnings.

Limits: no comparison of alternatives here (the deciding step needs the stems); a rebuild costs one full build.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path

import numpy as np

from . import (SAMPLE_RATE, audio_io, decide, file_check, groove_build, intro_approve, intro_ear, intro_expect, intro_label, intro_source,
               intro_state, intro_sheet, intro_trap, reviewer)
from .groove_types import BEATS, Edit, Song
from .song_budget import SongBudget


def keep(work: Path, meta: dict, song: Song, attempt: dict, out: dict) -> None:
    """The mono audio the questions, the finished-file check and the trap set need, then ``kept.json``."""
    edit = attempt["edit"]
    bar = BEATS * 60.0 * edit.rate / edit.bpm
    clip = edit.audio[:edit.entry + int(round(decide.SONG_BARS * bar))].mean(axis=1)
    vocals = groove_build.vocal_track(song, attempt["groove"], edit, out["trim_db"])[:edit.entry + int(round(bar))]
    voice, melody, tonic = intro_trap.materials(song, attempt["groove"], edit)
    groove, laid = attempt["groove"], attempt["laid"]
    lead = (edit.report.get("added") or {}).get("lead_beats", 0)
    taken = intro_source.taken(song, groove, lead, laid.audio)      # the song's own bars: no join, beat or repair in them
    bars = intro_source.bars_of(song, taken, intro_source.parts(groove, laid, edit.rate))
    plan = edit.plan
    if plan is None:                                                 # a finisher that says nothing: the intro as it was laid
        line = song.at(groove.entry_bar)
        plan = intro_expect.expected(laid.audio, song.mix[line:line + int(round(intro_source.AFTER_BARS * song.bar))])
    plan = plan / max(1.0, float(np.abs(plan).max(initial=0.0)))     # a file holds no more than full scale; only ratios count
    for name, mono in (("clip", clip), ("vocals", vocals.mean(axis=1)), ("voice", voice), ("melody", melody),
                       ("expected", plan), ("song", taken.audio)):
        intro_state.put(work, name, mono, edit.rate)
    level = edit.report.get("level", {})
    meta.update(label=attempt["label"], mp3=out["name"], tonic=tonic,
                expected_gain_db=level.get("intro_gain_db", 0.0) + edit.report.get("level_nudge_db", 0.0),
                song_rows=taken.rows, intro_bars=bars, steps=intro_source.steps(edit, laid, taken, bars),
                edit={"bpm": edit.bpm, "beat0": edit.beat0, "entry": edit.entry, "intro_bars": edit.intro_bars,
                      "rate": edit.rate})
    intro_state.note(work, meta)


class Missing(ValueError):
    """This build cannot be listened to, and what it lacks."""


def adopt(song_path: Path, out_dir: Path, stems_dir: Path | None) -> None:
    """Keep what ``listen`` needs of a build that kept nothing, from its ``_qa.json`` and MP3. Raises ``Missing``."""
    report = out_dir / f"{song_path.stem}_qa.json"
    if not report.exists():
        raise Missing("not built: no _qa.json in this folder")
    if not song_path.is_file():
        raise Missing("the song file is not where it was named")
    try:
        rep = json.loads(report.read_text(encoding="utf-8"))
        bpm, bars, first, entry = (float(rep[k]) for k in ("bpm", "intro_bars", "beat1_s", "entry_s"))
        mp3, checks = rep["output"]["name"], rep["checks"]
    except (ValueError, KeyError, TypeError):
        raise Missing("its _qa.json names no finished file with tempo, bars, beat 1, entry and checks: build it again") from None
    if not (out_dir / mp3).is_file():
        raise Missing("its finished MP3 is not in this folder")
    audio = audio_io.load(out_dir / mp3, SAMPLE_RATE).mean(axis=1)
    end = int(round((entry + decide.SONG_BARS * BEATS * 60.0 / bpm) * SAMPLE_RATE))
    work = out_dir / f"{song_path.stem}_work"
    intro_state.put(work, "clip", audio[:end], SAMPLE_RATE)
    warn = ["listened from the finished file and _qa.json alone: a leftover voice was not measured (no voice reference), "
            "and no trap-set material was taken"]
    if stems_dir is None or groove_build.find_stems(stems_dir) is None:
        warn.append("no stems were given (--stems): another version cannot be built")
    hard = [c for c in checks if not c.get("advisory") and (c.get("judged", True) is False or not c.get("passed"))
            and c.get("name") not in getattr(file_check, "WARNING_ONLY", ())]
    unmet = [c.get("why") or c.get("name") for c in hard]
    if rep["output"].get("peak_ok") is False:
        unmet.append("the true peak is over the limit of -1 dBTP")
    if rep.get("status") == "needs_words":
        unmet.append(rep.get("deliver_reason") or "the words of the song could not be read")
    rest = re.sub(r"(; )?nobody has heard this file yet \([^)]*\)", "", rep.get("reason") or "").strip("; ")
    for name in ("decision", "review", "verdict", "asked_blind", "dj_decisions"):
        rep.pop(name, None)
    rep["warnings"] = [*rep.get("warnings", []), *warn]
    report.write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    intro_state.note(work, {
        "song": intro_ear.song_key(song_path), "source": str(song_path.resolve()),
        "stems": None if stems_dir is None else str(stems_dir.resolve()), "beats": None,
        "request": {"n_bars": int(bars), "number": None, "suffix": mp3.endswith(" (Intro).mp3"),
                    "intro": rep.get("intro_choice"), "mend": True, "sections": True,
                    "four_parts": "inputs" not in rep or rep.get("grid_final") is False},          # built without them, or before the played files were asked for: again the same way
        "actions": [], "history": [], "label": rep.get("chosen") or "first", "mp3": mp3, "tonic": None,
        "can": [a for a in decide.DOES if a not in decide.LEVEL], "unmet": unmet, "issues": [rest] if rest else [],
        "edit": {"bpm": bpm, "beat0": int(round(first * SAMPLE_RATE)), "entry": int(round(entry * SAMPLE_RATE)),
                 "intro_bars": int(bars), "rate": SAMPLE_RATE}})


def kept_edit(work: Path, meta: dict) -> Edit:
    """The kept clip as a one-channel ``Edit``."""
    found = intro_state.audio(work, "clip")
    if found is None:
        raise FileNotFoundError("the kept clip is missing: build the song again")
    shape = meta["edit"]
    return Edit(found[0][:, None], shape["bpm"], shape["beat0"], shape["entry"], shape["intro_bars"], shape["rate"])


def _ask_blind(records: list, version: dict, review: bool, budget: SongBudget) -> list[str]:
    """The DJ's listener and, with ``review``, the reviewer on one version; what did not answer, and why."""
    problems = []

    def add(who: str, faults, plays: bool | None) -> None:
        records.append({"version": version["label"], "who": who, "plays": plays,
                        "faults": [{k: getattr(f, k) for k in ("bar", "what", "severity")} for f in faults]})

    with groove_build.spending(budget):
        try:
            opinion = groove_build.hear_edit(version)
            add(intro_approve.DJ, opinion.problems, opinion.plays)
        except decide.NotHeard as exc:
            problems.append(f"DJ listener: {exc}")
        if review:
            try:
                seen = reviewer.first_verdict(reviewer.intro_case(version), reviewer._metered(None, budget))
                add(intro_approve.REVIEWER, seen.faults, None)
            except reviewer.NotHeard as exc:
                problems.append(f"reviewer: {exc}")
    return problems


def _finished_file(work: Path, out_dir: Path, meta: dict, version: dict, covered: bool) -> dict:
    """``ear_audit`` on the delivered MP3; its own request is left out when both listeners already answered."""
    vocals = intro_state.audio(work, "vocals")
    return groove_build.listen_once(str(out_dir / meta["mp3"]), version["edit"], work / "ear",
                                    None if vocals is None else vocals[0],
                                    groove_build.COVERED if covered else None)


def _sheet(work: Path, out_dir: Path, meta: dict, label: str, rep: dict) -> tuple[dict, list[str], dict]:
    """One version decided by sheet: ``(the DJ's answer, what was measured as lines, the finished-file record)``."""
    from . import intro_measured                        # deferred: it pulls the file checks

    shape, vocals = meta["edit"], intro_state.audio(work, "vocals")
    edit = Edit(audio_io.load(out_dir / meta["mp3"], shape["rate"]), shape["bpm"], shape["beat0"], shape["entry"],
                shape["intro_bars"], shape["rate"])
    source = intro_measured.kept_source(work)
    found = intro_measured.measured(edit.audio, edit, None if vocals is None else vocals[0], source)
    count = len(meta["actions"]) + 1
    actions = meta["can"] if count < intro_approve.MAX_VERSIONS else []
    blind = [] if vocals is not None else ["A voice left in could not be measured here."]
    if source is None:
        blind.append("What the intro was made from is not kept: level and tone are read against the song alone.")
    answer = intro_ear.current().words(
        intro_sheet.question(label, count, intro_approve.MAX_VERSIONS, rep, found, meta["unmet"], actions, blind),
        intro_approve.checker(actions))
    lines = [f"measured: {intro_sheet.line(f)}" for f in found]
    return answer, lines + blind, {"status": "not_heard", "reason": "not heard: decided from measurements",
                                   "findings": found}


def listen(song_path: Path, out_dir: Path, rep: dict, rebuild: Callable[[dict, str, list], dict | None], *,
           review: bool, caps: dict, by_sheet: bool = False) -> dict:
    """The report of the decided (or undecided) song. ``rebuild(meta, action, history)`` builds the next version from the
    stems and returns its report, or None. ``by_sheet``: no listener is asked; the DJ agent decides each version from the
    measured sheet (``intro_sheet``) and the verdict says nobody heard it. Raises ``written.Waiting`` or
    ``written.Refused``."""
    work = out_dir / f"{song_path.stem}_work"
    meta = intro_state.load(work)
    label = intro_label.label(song_path, meta["request"]["number"])
    budget = SongBudget()
    with intro_ear.opened(intro_ear.Door(out_dir, meta["song"], label, **({} if by_sheet else caps))):
        while True:
            count = len(meta["actions"]) + 1
            if by_sheet:
                written, measured, ear = _sheet(work, out_dir, meta, label, rep)
                if written["change"] == "none":
                    break
                new = rebuild(meta, written["change"], [*meta["history"], {"version": meta["label"], **written}])
                if new is None:
                    break
                rep, meta = new, intro_state.load(work)
                continue
            version = {"label": meta["label"], "edit": kept_edit(work, meta)}
            rep["asked_blind"] = []
            problems = _ask_blind(rep["asked_blind"], version, review, budget)
            roles = intro_approve.both_roles(intro_approve.heard_of(rep, version["label"]))
            ear = _finished_file(work, out_dir, meta, version, roles)
            found = intro_approve.heard_of(rep, version["label"], ear)
            named = intro_approve.blockers(found)
            stands = [*named, *(f"file check, cannot be approved away: {u}" for u in meta["unmet"])]
            written = None
            if not stands or not intro_approve.heard(found):
                break
            actions = meta["can"] if count < intro_approve.MAX_VERSIONS else []
            written = intro_ear.current().words(intro_approve.question(label, count, stands, actions),
                                                intro_approve.checker(actions))
            if written["change"] == "none":
                break
            history = [*meta["history"], {"version": version["label"], **written}]
            new = rebuild(meta, written["change"], history)
            if new is None:
                break
            rep, meta = new, intro_state.load(work)
    intro_state.tidy(work)

    failed = [*meta["issues"], *([] if by_sheet else named)]
    if by_sheet:
        rep["heard"] = "not_heard"
        failed.append("nobody has heard this file: decided from measurements")
    elif intro_approve.heard(found):
        rep["heard"] = "heard_faults" if named else "heard_ok"
    else:
        rep["heard"] = "not_heard"
        failed.append(f"nobody has heard this file yet ({'; '.join(problems) or ear.get('reason')})")
    rep["dj_decisions"] = [*meta["history"], *([{"version": meta["label"], **written}] if written else [])]
    rep["listening"] = [{"label": meta["label"], "status": ear["status"], "reason": ear.get("reason"),
                         "findings": ear.get("findings", [])}]
    rep["listening_budget"] = budget.account()
    if rep["status"] != "needs_words":
        rep["status"] = "ok_with_issues" if failed else "ok"
    rep["reason"] = "; ".join(failed) or None
    rep["verdict"] = (intro_approve.verdict_unheard(meta["label"], measured, meta["unmet"], written) if by_sheet
                      else intro_approve.verdict(meta["label"], found, meta["unmet"], written))
    intro_approve.apply_trap(rep, out_dir, True)
    (out_dir / f"{song_path.stem}_qa.json").write_text(
        json.dumps(rep, indent=1, ensure_ascii=False, default=_plain), encoding="utf-8")
    if rep["verdict"]["decision"] in (intro_approve.APPROVED, intro_approve.REJECTED):
        intro_state.close(work, meta["song"], rep["verdict"]["decision"])
    return rep


def _plain(value):
    return value.item() if isinstance(value, np.generic) else str(value)
