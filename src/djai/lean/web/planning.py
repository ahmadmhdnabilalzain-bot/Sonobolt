"""Order the songs of a set for the client's request, and describe the finished mix as a tracklist."""
from __future__ import annotations

from .util import fmt_time


def _plan_order(profiles, **kw):
    from djai.lean import setplan      # deferred: the web layer must not load the audio stack at import
    return setplan.plan_order(profiles, **kw)


def _bpm_ok(a: dict, b: dict) -> bool:
    from djai.lean.setplan import bpm_feasible      # deferred: same reason
    return bpm_feasible(float(a["bpm"]), float(b["bpm"]))


def opener_hook(profiles: list[dict]) -> str | None:
    """The ``start_high`` hook: the second most energetic song opens (the most
    energetic one stays for the peak). None for fewer than three songs."""
    if len(profiles) < 3:
        return None
    return sorted(profiles, key=lambda p: (-float(p["energy"]), p["id"]))[1]["id"]


def plan_shape(profiles: list[dict], *, shape: str, start: str | None, end: str | None,
               open_high: bool = False, plan_order=_plan_order) -> dict:
    """``setplan.plan_order`` for the client's shape. ``open_high`` ("start high, end
    calm", no single setplan shape): a high-energy opener -- the requested first song,
    else ``opener_hook`` -- followed by the other songs planned as ``shape`` (low_end),
    the first of them within the 10 BPM limit of the opener."""
    profs = list(profiles)
    hook = (start or opener_hook(profs)) if open_high and shape != "as_given" else None
    if hook is None or hook == end or len(profs) < 3:
        return plan_order(profs, energy_shape=shape, start=start, end=end)
    by_id = {p["id"]: p for p in profs}
    rest = [p for p in profs if p["id"] != hook]
    res = plan_order(rest, energy_shape=shape, start=None, end=end)
    if not res["order"] or not _bpm_ok(by_id[hook], by_id[res["order"][0]]):
        res = None
        near = sorted((p for p in rest if p["id"] != end and _bpm_ok(by_id[hook], p)),
                      key=lambda p: (float(p["energy"]), p["id"]))
        for p in near[:3]:            # the calmest songs that can follow the opener
            r = plan_order(rest, energy_shape=shape, start=p["id"], end=end)
            if r["order"] and r["order"][0] == p["id"]:
                res = r
                break
    if res is None:                   # no clean split: plan everything with the opener fixed
        out = dict(plan_order(profs, energy_shape=shape, start=hook, end=end))
        out["opener"] = {"id": hook, "requested": hook == start, "policy": "fixed start"}
        return out
    out = dict(res)
    out["order"] = [hook] + list(res["order"])
    out["titles"] = [by_id[i].get("title") for i in out["order"]]
    out["start"] = hook
    out["opener"] = {"id": hook, "requested": hook == start,
                     "policy": "requested first song" if hook == start else
                     "second most energetic song opens (start_high hook)",
                     "metrics_scope": f"metrics/transitions cover the {shape} part after the opener"}
    unplaced = [u for u in res.get("unplaced") or [] if u["id"] != hook]
    out["unplaced"] = unplaced
    return out


def tempo_cut_notes(report: dict, by_id: dict) -> list[str]:
    """Plain-language client notes for the render's tempo cuts (``mix_report.tempo_cuts``):
    songs too far apart in tempo to blend, joined by an echo-out and a clean drop."""
    from ..mix.report import CLIENT_WORDS      # deferred: mix loads scipy and soundfile, which the web layer does not at import
    out = []
    for c in report.get("tempo_cuts") or []:
        a = (by_id.get(c["from"]) or {}).get("title", c["from"])
        b = (by_id.get(c["to"]) or {}).get("title", c["to"])
        when = f" at {fmt_time(float(c['cut_s']))}" if c.get("cut_s") is not None else ""
        if c.get("technique", "tempo_cut") != "tempo_cut":     # the transition chooser's pick, not a forced cut
            out.append(f"\"{a}\" hands over to \"{b}\"{when}: {CLIENT_WORDS.get(c['technique'], c['technique'])}.")
            continue
        bpm = (f" ({c['exit_bpm']:.0f} -> {c['entry_bpm']:.0f} BPM)"
               if c.get("exit_bpm") and c.get("entry_bpm") else "")
        out.append(f"\"{a}\" and \"{b}\" are too far apart in tempo to blend{bpm}, so{when} the first "
                   "song echoes out and the next one drops in cleanly on the beat: a tempo change, "
                   "the way DJs switch tempo.")
    return out


def _even_pick(order: list[str], played: dict[str, float], minutes: float) -> list[str]:
    """Fewest songs, spread evenly over the planned order (first and last kept),
    whose played minutes reach ``minutes``: a shortened set keeps the whole energy
    curve (calm start, peak, calm ending) instead of only its first part."""
    n = len(order)
    for k in range(2, n + 1):
        idx = sorted({round(i * (n - 1) / (k - 1)) for i in range(k)})
        pick = [order[i] for i in idx]
        if sum(played[s] for s in pick) >= minutes:
            return pick
    return list(order)


def plan_set(profiles: list[dict], played: dict[str, float], *, shape: str, start: str | None,
             end: str | None, minutes: float | None, open_high: bool = False,
             plan_order=_plan_order) -> dict:
    """``cli.run_set`` planning step as a function: order by setplan for the client's
    shape, then, when ``minutes`` needs fewer songs, keep a subset spread evenly over
    the planned order (fixed first/last songs kept) and re-plan it, so the shortened
    set still has the requested energy curve. 'as_given' (and a subset the 10 BPM
    rule cannot chain) takes songs in planned order instead, keeping a requested
    last song.

    Returns ``{"order", "plan", "dropped", "estimated_minutes"}``."""
    profs = list(profiles)
    if shape == "as_given":          # setplan keeps input order; honour fixed songs by moving them
        if start:
            profs.sort(key=lambda p: p["id"] != start)
        if end:
            profs.sort(key=lambda p: p["id"] == end)

    def run(ps, s, e):
        ids = {p["id"] for p in ps}
        return plan_shape(ps, shape=shape, start=s if s in ids else None, end=e if e in ids else None,
                          open_high=open_high, plan_order=plan_order)
    res = run(profs, start, end)
    order = list(res["order"])
    dropped = []
    if minutes and sum(played[s] for s in order) > minutes:
        chosen = None
        if shape != "as_given":
            pick = _even_pick(order, played, minutes)
            if len(pick) < len(order):
                res2 = run([p for p in profs if p["id"] in set(pick)], start, end)
                if len(res2["order"]) == len(pick):
                    res, chosen = res2, list(res2["order"])
        if chosen is None:
            chosen, total = [], 0.0
            for sid in order:
                chosen.append(sid)
                total += played[sid]
                if total >= minutes:
                    break
            if end and end in order and end not in chosen and len(chosen) >= 2:
                # keep the requested closer: replan the shortened set with it fixed last
                sub = [p for p in profs if p["id"] in set(chosen[:-1]) | {end}]
                res2 = run(sub, start, end)
                if len(res2["order"]) >= 2:
                    res, chosen = res2, list(res2["order"])
            elif len(chosen) < len(order):
                res = dict(res, order=chosen)
        dropped = [{"id": sid, "reason": f"not needed for the requested {minutes:g} minutes"}
                   for sid in order if sid not in chosen]
        order = chosen
    est = sum(played[s] for s in order)
    return {"order": order, "plan": res, "dropped": dropped, "estimated_minutes": round(est, 2)}


def build_tracklist(report: dict, order: list[str], songs: dict[str, dict],
                    profiles: dict[str, dict] | None = None) -> dict:
    """Tracklist with output times from ``mix_report.json`` events."""
    profiles = profiles or {}
    ev = report.get("events") or []
    enter = {e["deck"]: float(e["output_s"]) for e in ev if e.get("event") == "enter"}
    exits = {e["deck"]: e for e in ev if e.get("event") == "exit_after_chorus2"}
    tracks_info = {t.get("name"): t for t in report.get("tracks") or []}
    duration = float(report.get("duration_s") or 0.0)
    names = [t.get("name") for t in report.get("tracks") or []] or list(order)
    rows, transitions = [], []
    for i, sid in enumerate(names):
        info = songs.get(sid, {})
        prof = profiles.get(sid, {})
        start = enter.get(sid, 0.0 if i == 0 else None)
        ex = exits.get(sid)
        end = float(ex["output_s"]) if ex else duration
        prev = exits.get(names[i - 1]) if i else None
        solo_from = float(prev["output_s"]) if prev else start
        bpm = tracks_info.get(sid, {}).get("bpm", prof.get("bpm"))
        rows.append({"position": i + 1, "id": sid, "title": info.get("title", sid),
                     "filename": info.get("filename"),
                     "start_s": start, "start": fmt_time(start),
                     "solo_from_s": solo_from, "end_s": end, "end": fmt_time(end),
                     "bpm": round(float(bpm), 1) if bpm is not None else None,
                     "key": prof.get("camelot"), "energy": prof.get("energy")})
        if ex and i + 1 < len(names):
            a = float(ex.get("overlap_start_s", enter.get(names[i + 1], end)))
            transitions.append({"from": sid, "to": names[i + 1],
                                "from_title": info.get("title", sid),
                                "to_title": songs.get(names[i + 1], {}).get("title", names[i + 1]),
                                "start_s": a, "end_s": end, "start": fmt_time(a), "end": fmt_time(end),
                                "length_s": round(end - a, 2)})
    return {"duration_s": duration, "duration": fmt_time(duration), "tracklist": rows,
            "transitions": transitions}
