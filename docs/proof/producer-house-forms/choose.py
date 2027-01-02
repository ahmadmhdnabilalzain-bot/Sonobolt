"""Which form house takes for each song, and why. Nothing is set by hand: the forms tool lays every form on the song, the
rule judges what it laid, and the nearest to example set 1 wins.

    python choose.py SONG_FOLDER [SONG_FOLDER ...]

A form fits when, as laid on the song: the first drop comes 8 to 44 bars after the DJ intro and by 93 s (``forms``), 70 % or
more of the singing stays, and every run of drops has a build of 8 bars or more right before it. Of those that fit, the
smallest distance to example set 1 (bars of DJ intro, bars on to the first drop) wins; equals keep the order house lists
its forms in, then the style's own arrangements.
"""
from __future__ import annotations

import sys
from types import SimpleNamespace

from djai.lean.producer import forms, material, styles, voice

_HUSH: dict = {}                                        # the array is kept with its answer, so its address is never reused
_hush = voice.hush


def _once(x, under_db: float = 30.0):
    """``voice.hush`` once per stretch of sound: the planner asks the same again hundreds of times, a quarter second each. The
    same answers, only sooner."""
    key = (x.__array_interface__["data"][0], x.shape, x.strides, under_db)
    if key not in _HUSH:
        _HUSH[key] = x, _hush(x, under_db)
    return _HUSH[key][1].copy()


voice.hush = _once

HOUSE = styles.style("house")
CANDIDATES = [*HOUSE.forms, *(f"house: {a.name}" for a in HOUSE.arrangements)]


def judge(name: str, song) -> dict:
    """``{"name", "far", "kept", "after", "seconds", "bars", "fails"}`` of one form laid on the song."""
    _, bpm, _, _ = styles._taken(HOUSE.tempo, song.bpm)
    plan = forms.plan(name, song, bpm=round(bpm, 2), measure=False)
    parts = [SimpleNamespace(job=s["job"], bars=s["to"] - s["from"]) for s in plan["sections"]]
    intro, after, seconds = forms.drop_time(parts, plan["bpm"])
    low, high = forms.FIRST_DROP
    fails = []
    if not low <= after <= high or seconds > forms.FIRST_DROP_S + 1e-6:
        fails.append(f"drop {after} bars after the intro, at {seconds:.0f} s")
    if plan["kept"] is not None and plan["kept"] < forms.LINES_KEPT:
        fails.append(f"keeps {plan['kept']:.0%}")
    for k, s in enumerate(parts):
        if forms.JOBS[s.job] == "drop" and (not k or forms.JOBS[parts[k - 1].job] != "drop"):
            if not (k and parts[k - 1].job == "build" and parts[k - 1].bars >= forms.BUILD_LEAST):
                fails.append("a drop with no build of its own")
                break
    return {"name": name, "far": abs(intro - forms.NEAREST[0]) + abs(after - forms.NEAREST[1]), "kept": plan["kept"], "after": after,
            "intro": intro, "seconds": seconds, "bars": plan["bars"], "fails": fails}


def main(folders: list[str]) -> None:
    for folder in folders:
        song = material.load(folder)
        rows = []
        for name in CANDIDATES:
            try:
                rows.append(judge(name, song))
            except ValueError as exc:                   # the tool's refusal is its answer
                rows.append({"name": name, "fails": [f"refused: {exc}"]})
        fit = sorted((r for r in rows if not r["fails"]), key=lambda r: r["far"])
        no = folder.rstrip("/").split("/")[-1]
        if not fit:
            print(f"song {no}: NO FORM FITS. " + "; ".join(f"{r['name']}: {', '.join(r['fails'])}" for r in rows))
            continue
        best = fit[0]
        first = next(r for r in rows if r["name"] == HOUSE.forms[0])
        print(f"song {no}: \"{best['name']}\": {best['bars']} bars, intro {best['intro']}, drop +{best['after']} at {best['seconds']:.0f} s, "
              f"keeps {'?' if best['kept'] is None else format(best['kept'], '.0%')}, distance {best['far']}; {len(fit)} of {len(rows)} fit; "
              f"the first listed {'is it' if first is best else 'fits too' if not first['fails'] else 'does not fit (' + ', '.join(first['fails']) + ')'}")
        for r in rows:
            if r["fails"]:
                print(f"    {r['name']}: {', '.join(r['fails'])}")


if __name__ == "__main__":
    main(sys.argv[1:])
