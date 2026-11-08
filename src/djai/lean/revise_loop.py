"""Self-review loop: render -> listen (``djai.lean.ears``) -> revise -> re-render.

``cli mix ... --revise N`` (DJAI producer brain, 4 Nov 2026: "the engine must
judge its own work like a senior producer"):

1. round 0 renders with the engine defaults into ``OUT/round_0``;
2. ``ears.critique`` scores it and ``ears.revise.plan`` lists parameter changes;
3. ``apply_actions`` turns each change into a per-deck override
   (``cli.BUILD_KEYS`` / ``cli.MIX_KEYS``, plus ``_mix.overlap``) on top of the
   *best* round so far, and the next round re-renders (decks whose build
   parameters did not change are reused from memory);
4. a round is kept only if its score beats the best; of the actions of a round
   that did not improve, those whose own finding got better are retried once
   without the others, the rest are marked tried and never re-applied; the loop stops
   on a ``pass`` verdict, after N revisions, or when nothing applicable is left.

The best round's files are moved to ``OUT`` (it *is* the output), the other
rounds keep only their ``critique.json/md`` and ``mix_report.json`` (disk), and
``OUT/revise_log.json`` records every round: score, verdict, overrides, the
actions applied (with the finding that asked for each), skipped actions and
the findings heard.

Limits: the critics are heuristics (``ears`` module docs); a higher score is
the engine's own judgement, not a listening test.
"""
from __future__ import annotations

import argparse
import copy
import json
import logging
import shutil
from pathlib import Path

import numpy as np

from . import ears
from .ears import revise as ears_revise
from .ears.revise import _target

log = logging.getLogger(__name__)

MAX_TRIM_STEP_DB = 3.0
MAX_TRIM_DB = 6.0
MAX_FILL_DB = 8.0
MAX_NUDGE_MS = 30.0
MIN_FILL_STEP_DB = 2.0
MAX_CARRY_DB = -2.0
BIG_FILES = ("mix.wav", "deck_tracks.npy", "vocal_tracks.npy", "deck_envelopes.npz")
KEEP_FILES = ("critique.json", "critique.md", "mix_report.json")


def _key(a: dict) -> tuple:
    """Same de-duplication key as ``ears.revise.plan``."""
    return (a.get("action"), (a.get("fix") or {}).get("deck") or a.get("target"))


def _finding(crit: dict, a: dict) -> dict:
    for f in crit.get("findings", []):
        if f["code"] == a["code"] and f.get("time_s") == a.get("time_s"):
            return f
    return {}


def _track(rep: dict, name: str) -> dict:
    for t in rep.get("tracks", []):
        if t.get("name") == name:
            return t
    return {}


def _add(ov: dict, deck: str, key: str, delta: float, lo: float, hi: float, base: float = 0.0) -> float:
    d = ov.setdefault(deck, {})
    d[key] = round(float(np.clip(float(d.get(key, base)) + delta, lo, hi)), 2)
    return d[key]


def apply_actions(overrides: dict, actions: list[dict], crit: dict, report: dict) -> tuple[dict, list, list]:
    """(new overrides, applied, skipped): each action of ``ears.revise.plan`` mapped
    onto a per-deck engine parameter. Pure function (inputs are not modified)."""
    ov = copy.deepcopy(overrides)
    applied, skipped = [], []
    for a in actions:
        fix = a.get("fix") or {}
        f = _finding(crit, a)
        where = f.get("where") or {}
        deck = fix.get("deck") or where.get("deck") or where.get("in")
        act = a.get("action")
        note = None
        if act == "nudge_incoming" and deck:
            v = _add(ov, deck, "nudge_ms", float(fix.get("value_ms", 0.0)), -MAX_NUDGE_MS, MAX_NUDGE_MS)
            note = f"nudge_ms={v}"
        elif act == "adjust_trim" and deck:
            step = float(np.clip(fix.get("delta_db", 0.0), -MAX_TRIM_STEP_DB, MAX_TRIM_STEP_DB))
            v = _add(ov, deck, "trim_db", step, -MAX_TRIM_DB, MAX_TRIM_DB)
            note = f"trim_db={v}"
        elif act in ("raise_intro_ride", "lower_intro_ride"):
            deck = where.get("in") or deck
            if deck:
                v = _add(ov, deck, "ride_db", float(np.clip(fix.get("delta_db", 0.0), -6, 6)), -9, 9)
                note = f"ride_db={v}"
        elif act == "tighten_bass_swap":
            deck = where.get("in") or deck
            if deck:
                v = _add(ov, deck, "bass_min_db", -3.0, -24.0, -6.0, base=-12.0)
                note = f"bass_min_db={v}"
        elif act in ("raise_fill_level", "lower_fill_level") and deck:
            param = str(fix.get("param", ""))
            delta = float(fix.get("delta_db", 0.0))
            # a step under ~2 dB is lost in the mix's ramps and limiter: move at least 2 dB
            delta = float(np.sign(delta) * max(abs(delta), MIN_FILL_STEP_DB)) if delta else 0.0
            if "mix_last_bar" in param or "RISER" in param:
                v = _add(ov, deck, "riser_db", float(np.clip(delta, -6, 6)), -9, 9)
                note = f"riser_db={v}"
            elif "outro_start" in param:
                note = None                       # outro sweep: no knob yet
            else:
                v = _add(ov, deck, "fill_db", float(np.clip(delta, -6, 6)), -9, MAX_FILL_DB)
                note = f"fill_db={v}"
        elif act == "choose_other_donor" and deck:
            t = _track(report, deck)
            dm = t.get("donor_metrics") or {}
            pol = t.get("bed_policy") or dm.get("bed_policy")
            if a["code"] == "intro_vocal_bleed" and not dm.get("clean", True):
                if pol == "drums_bass" or (ov.get(deck) or {}).get("intro_other_db", 0) is None:
                    note = None                   # no clean donor in the song; bed is drums + bass already
                else:
                    ov.setdefault(deck, {})["intro_other_db"] = None
                    note = "intro bed drums + bass only (no clean donor)"
            elif t.get("donor_bar") is not None:
                ex = ov.setdefault(deck, {}).setdefault("donor_exclude", [])
                if int(t["donor_bar"]) not in ex:
                    ex.append(int(t["donor_bar"]))
                note = f"donor_exclude={ex}"
        elif act == "crossfade_loop_seam" and deck:
            ov.setdefault(deck, {})["loop_xfade_beats"] = 0.5
            note = "loop_xfade_beats=0.5"
        elif act == "adjust_intro_gain" and deck:
            v = _add(ov, deck, "intro_gain_db", float(np.clip(fix.get("delta_db", 0.0), -4, 4)), -6, 6)
            note = f"intro_gain_db={v}"
        elif act == "smooth_join_level" and deck and "chorus_copy" in str(where.get("join", "")):
            d = ov.setdefault(deck, {})
            # at most -2 dB: a doubled groove at full level starts to smear the verse's beat
            d["carry_db"] = float(min(MAX_CARRY_DB, float(d.get("carry_db", -4.0)) + 2.0))
            d["carry_bars"] = 2
            note = f"carry_db={d['carry_db']}, carry_bars=2"
        elif act == "reduce_harmonic_overlap":
            # key clash: 1) drums + bass intro under the outgoing song (mix key rule),
            # 2) take the harmony out harder, 3) shorten every overlap by 2 bars
            deck = where.get("in") or deck
            kr = (_track(report, deck).get("key_rule") or {}) if deck else {}
            d = ov.setdefault(deck, {}) if deck else {}
            if deck and not kr.get("other_applied") and d.get("key_rule") != "force":
                d["key_rule"] = "force"
                note = "key_rule=force (intro drums + bass during the overlap)"
            elif deck and float(d.get("clash_other_db", -20.0)) > -40.0:
                d.update(key_rule="force", clash_other_db=-40.0, clash_mid_db=-6.0)
                note = "clash_other_db=-40, clash_mid_db=-6"
            else:
                m = ov.setdefault("_mix", {})
                m["overlap"] = max(4, int(m.get("overlap", 8)) - 2)
                note = f"overlap={m['overlap']}"
        rec = {"code": a["code"], "severity": a["severity"], "action": act, "deck": deck,
               "time_s": a.get("time_s"), "key": list(_key(a))}
        if note:
            applied.append({**rec, "change": note})
        else:
            skipped.append({**rec, "reason": "no engine parameter for this action (or nothing left to try)"})
    return ov, applied, skipped


def _helped(action: dict, before: dict, after: dict) -> bool:
    """Did the finding this action targeted get better (gone or >= 0.05 less severe)?"""
    def sev(c):
        v = [f["severity"] for f in c.get("findings", [])
             if f["code"] == action["code"]
             and ((f.get("fix") or {}).get("action"), (f.get("fix") or {}).get("deck") or _target(f)) == _key(action)]
        return max(v, default=0.0)
    return sev(after) <= sev(before) - 0.05


def _compact(crit: dict) -> list[dict]:
    return [{k: f.get(k) for k in ("code", "severity", "timestamp", "title", "where")}
            for f in crit.get("findings", [])]


def _strip(d: Path) -> None:
    """Delete a round's audio/arrays (disk), keep its critique and report."""
    if not d.exists():
        return
    for p in d.iterdir():
        if p.name in KEEP_FILES:
            continue
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        else:
            p.unlink(missing_ok=True)


def revise_render(args, *, critique=None, render=None) -> dict:
    """Run the loop (see module doc); ``critique``/``render`` are injectable for tests
    (defaults: ``ears.critique`` and ``cli.render_songs``)."""
    from . import cli      # deferred: cli imports this module (cycle)

    if critique is None:
        def critique(out_dir):
            return ears.critique(out_dir, work_dirs=[str(args.work)])
    render = render or cli.render_songs
    rounds = int(max(0, args.revise))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cache: dict = {}
    if len(args.songs) > 4:
        # long sets: decks paged to disk once, reused by every round (RAM stays at one deck)
        cache["_dir"] = out / "_deck_cache"
    overrides: dict = {}
    pending: list = []
    pending_raw: list = []
    good: list = []
    tried: set = set()
    retried: set = set()
    best = None
    history = {"songs": [Path(s).stem for s in args.songs], "max_revisions": rounds, "rounds": []}
    for r in range(rounds + 1):
        rd = out / f"round_{r}"
        rargs = argparse.Namespace(**{**vars(args), "out": rd})
        rep = render(rargs, overrides=overrides, cache=cache)
        crit = critique(rd)
        entry = {"round": r, "score": crit["score"], "verdict": crit["verdict"],
                 "worst_severity": crit.get("worst_severity"), "overrides": copy.deepcopy(overrides),
                 "actions": pending, "findings": _compact(crit)}
        improved = best is None or crit["score"] > best["score"]
        entry["kept"] = improved
        if improved:
            if best is not None:
                _strip(best["dir"])
            best = {"round": r, "score": crit["score"], "dir": rd, "overrides": copy.deepcopy(overrides),
                    "crit": crit, "report": rep}
        else:
            # the round got worse. Changes whose own finding did not get better are
            # never tried again; a change that did fix its finding is retried once
            # without the others (several changes per round share the blame)
            good = []
            for a, raw in zip(pending, pending_raw):
                if _helped(raw, best["crit"], crit) and tuple(a["key"]) not in retried:
                    good.append(raw)
                    retried.add(tuple(a["key"]))
                else:
                    tried.add(tuple(a["key"]))
            entry["retry_alone"] = [list(_key(g)) for g in good]
            _strip(rd)
        history["rounds"].append(entry)
        log.info("revise round %d: score %s %s%s", r, crit["score"], crit["verdict"],
                    " (kept)" if improved else " (worse; reverted)")
        if crit["verdict"] == "pass" or r == rounds:
            break
        keep = good if not improved else []
        entry["next_skipped"] = []
        for _ in range(8):      # actions without an engine knob are skipped; plan past them
            acts = keep + ears_revise.plan(best["crit"], min_severity=0.2, max_actions=4 - len(keep),
                                           tried=tried | {_key(g) for g in keep})
            overrides, applied, skipped = apply_actions(best["overrides"], acts, best["crit"],
                                                        best["report"])
            tried |= {tuple(x["key"]) for x in skipped}
            entry["next_skipped"] += skipped
            if applied or not skipped:
                break
        if not applied:
            entry["stop"] = "no applicable revise actions left"
            break
        pending = applied
        pending_raw = [a for a in acts if list(_key(a)) in [x["key"] for x in applied]]
    # the best round is the output
    bd = best["dir"]
    dd = bd / "decks"
    if dd.is_dir():          # long-set cache links -> real files before the cache goes
        for f in dd.iterdir():
            if f.is_symlink():
                target = f.resolve()
                f.unlink()
                if target.exists():
                    shutil.move(str(target), str(f))
    if "_dir" in cache:
        shutil.rmtree(cache["_dir"], ignore_errors=True)
    for p in bd.iterdir():
        dst = out / p.name
        if dst.exists():
            shutil.rmtree(dst) if dst.is_dir() else dst.unlink()
        shutil.move(str(p), str(dst))
    bd.rmdir()
    history.update(best_round=best["round"], best_score=best["score"], best_overrides=best["overrides"],
               first_score=history["rounds"][0]["score"], output=str(out))
    (out / "revise_log.json").write_text(json.dumps(history, indent=1, ensure_ascii=False, default=str))
    return history
