"""Old hits taken out of a take: at each hit of the song's drum part that the check would name, or nearly, only the third
octaves the hit lives in are turned down in that take, for a moment around it, only as deep as needed.

A take lists the places ``[{"bar": song bar, "db": 0 to 9, "hz": [third-octave centres]}]``, which ``cures`` writes from
the check's own reading, the take against the whole mix; or says ``"hits_out": true``, and the renderer cuts the hits the
take is named at when read alone. The hits are always ``checks.old_heard``'s: there is no second reading of them here.

What it can do: a cut lowers the old hit and the take's own sound of that moment and band alike, so the hit stands lower
only against what else plays there (the new drums, the bass, another track). Where the take is all there is in those bands,
no cut helps, and none is kept.
Nothing is gated or saturated: outside the moment and outside those bands the take is the same, sample for sample."""

from __future__ import annotations

import copy

import numpy as np

AIM_DB = -9.0                     # a hit is cut until it stands this far under everything else
NEAR_DB = -9.0                    # ... where it stands at this or over: named by the check, or within 3 dB of it
MOST_DB = 9.0                     # never cut deeper; a hit that would need more is left for the producer
FULL_S = (-0.010, 0.040)          # around the hit the cut is whole ...
RAMP_S = (0.005, 0.015)           # ... and comes in and goes out over this
PAD_S = 0.1                       # the filter reads this much either side
SKIRT = 2 ** (1 / 12)             # a band's edge falls off over this, not at once
ROUNDS = 3                        # the rest of the take falls with the cut, so the depth is read again


def apply(x: np.ndarray, rate: int, cuts: list[dict]) -> np.ndarray:
    """``x`` (frames, channels) with ``[{"s": seconds in it, "db", "hz"}]`` cut out of it. float32, the same length."""
    out = np.array(x, np.float32)
    one = out.ndim == 1
    y = out[:, None] if one else out
    for cut in cuts:
        s, depth = float(cut["s"]), float(cut["db"])
        a, b = max(int((s - PAD_S) * rate), 0), min(int((s + FULL_S[1] + RAMP_S[1] + PAD_S) * rate), len(y))
        if depth <= 0 or b - a < 16:
            continue
        t = np.arange(a, b) / rate - s
        rise = np.clip((t - (FULL_S[0] - RAMP_S[0])) / RAMP_S[0], 0, 1)
        fall = np.clip((FULL_S[1] + RAMP_S[1] - t) / RAMP_S[1], 0, 1)
        weight = (0.5 - 0.5 * np.cos(np.pi * np.minimum(rise, fall))).astype(np.float64)
        if not weight.any():
            continue
        seg = y[a:b].astype(np.float64)
        size = 1 << int(np.ceil(np.log2(2 * len(seg))))
        hz = np.fft.rfftfreq(size, 1 / rate)
        mask = np.zeros(len(hz))
        for centre in cut["hz"]:
            lo, hi = centre * 2 ** (-1 / 6), centre * 2 ** (1 / 6)
            with np.errstate(divide="ignore"):
                place = np.log2(np.maximum(hz, 1e-9))
            up = np.clip((place - np.log2(lo / SKIRT)) / np.log2(SKIRT), 0, 1)
            down = np.clip((np.log2(hi * SKIRT) - place) / np.log2(SKIRT), 0, 1)
            mask = np.maximum(mask, 0.5 - 0.5 * np.cos(np.pi * np.minimum(up, down)))
        band = np.fft.irfft(np.fft.rfft(seg, size, axis=0) * mask[:, None], size, axis=0)[:len(seg)]
        seg -= (weight * (1 - 10 ** (-depth / 20)))[:, None] * band
        touched = weight > 0
        y[a:b][touched] = seg[touched].astype(np.float32)
    return out


def depths(hits: list[dict]) -> list[dict]:
    """``[{"s", "db", "hz"}]``: the cut each hit of ``old_heard``'s reading asks for. Nothing for a hit that is far enough
    under the rest, or that would need more than ``MOST_DB``."""
    out = []
    for h in hits:
        need = float(h["db"]) - AIM_DB
        if float(h["db"]) >= NEAR_DB and 0 < need <= MOST_DB:
            out.append({"s": h["s"], "db": round(need, 1), "hz": list(h["hz"])})
    return out


def solve(read, x: np.ndarray, rate: int) -> list[dict]:
    """The cuts that bring the named hits under: ``read(played)`` gives ``old_heard``'s ``"hits"`` for the take played as
    ``played``. The rest of the take falls with a cut, so a hit that is still near is cut deeper, to ``MOST_DB`` at most."""
    cuts = {round(c["s"], 3): c for c in depths(read(x))}
    for _ in range(ROUNDS - 1):
        if not cuts:
            break
        deeper = False
        for h in read(apply(x, rate, list(cuts.values()))):
            cut = cuts.get(round(h["s"], 3))
            if cut is not None and h["db"] > AIM_DB + 0.5 and cut["db"] < MOST_DB:
                cut["db"] = round(min(MOST_DB, cut["db"] + h["db"] - AIM_DB), 1)
                cut["hz"] = sorted(set(cut["hz"]) | set(h["hz"]))
                deeper = True
        if not deeper:
            break
    if cuts:
        was, now = ({round(h["s"], 3): h["db"] for h in read(y)} for y in (x, apply(x, rate, list(cuts.values()))))
        cuts = {k: c for k, c in cuts.items() if was[k] - now.get(k, NEAR_DB - 1) >= 1.0}      # what did nothing is not done
    return [cuts[k] for k in sorted(cuts)]


def to_bars(cuts: list[dict], first_bar: float, bpm: float, stretch: float = 1) -> list[dict]:
    """Cuts at seconds into a take as it plays in a remix at ``bpm``, written at the song bars they stand on."""
    bar_s = 240.0 / bpm * stretch
    return [{"bar": round(first_bar + c["s"] / bar_s, 4), "db": c["db"], "hz": [round(float(h), 1) for h in c["hz"]]} for c in cuts]


def to_seconds(places: list[dict], first_bar: float, bpm: float, stretch: float = 1, lead_s: float = 0.0) -> list[dict]:
    """The other way: ``lead_s`` is what the audio holds before the take's first bar."""
    bar_s = 240.0 / bpm * stretch
    return [{"s": lead_s + (float(p["bar"]) - first_bar) * bar_s, "db": float(p["db"]), "hz": p["hz"]} for p in places]


def faults(places) -> str | None:
    """What is wrong with a take's ``"hits_out"``, or None."""
    want = f'hits_out is true, or [{{"bar": song bar, "db": 0 to {MOST_DB:g}, "hz": [third-octave centres]}}]'
    if isinstance(places, bool):
        return None
    ok = isinstance(places, list) and all(
        isinstance(p, dict) and set(p) == {"bar", "db", "hz"} and isinstance(p["bar"], (int, float)) and isinstance(p["db"], (int, float))
        and 0 <= p["db"] <= MOST_DB and isinstance(p["hz"], list) and p["hz"] and all(isinstance(h, (int, float)) and 20 <= h <= 20000
                                                                                      for h in p["hz"]) for p in places)
    return None if ok else want


def for_take(material, part: str, a: float, b: float, x: np.ndarray, places, bpm: float, stretch: float = 1, pitch: float = 0,
             lead_s: float = 0.0) -> np.ndarray:
    """The renderer's step: the take ``x`` of song bars ``a`` to ``b``, as made for a remix at ``bpm`` (``lead_s`` of it
    before bar ``a``), with its ``"hits_out"``. ``true`` reads the take alone against the song's drums."""
    rate = getattr(material, "rate", 44100)
    if places is True:
        from . import checks

        raw, drums = (np.asarray(material.take(p, a, b, material.bpm, 1, pitch)).mean(axis=1) for p in (part, "drums"))
        lead, playing = int(round(lead_s * rate)), material.bpm / bpm * stretch

        found = checks.old_heard(raw, drums, x[lead:lead + int(len(raw) * playing)], rate=rate, bar_s=240.0 / bpm, stretch=playing)
        places = to_bars([{"s": h["s"], "db": min(MOST_DB, h["db"] - AIM_DB), "hz": h["hz"]} for h in found.get("hits", [])
                          if h["db"] >= checks.HEARD_REFUSE_DB], a, bpm, stretch)
    if not places:
        return x
    return apply(x, rate, to_seconds(places, a, bpm, stretch, lead_s))


def cures(score: dict, material, lines: list, rendered=None) -> list[dict]:
    """``[{"what", "score"}]`` to try for an ``old_drums`` line that is not ok: the score with the hits of every take that
    reading names, or nearly, written in its ``"hits_out"``. [] where there is nothing to cut. ``score``: written out;
    ``rendered``: its render, where the caller still has it."""
    if not any(x.get("name") == "old_drums" and x.get("state") in ("fault", "unsure") for x in lines):
        return []
    from . import checks
    from . import score as sc
    from .render import render

    got = render(score, material) if rendered is None else rendered
    new, count, where = copy.deepcopy(score), 0, []
    for track, play, cuts in _named(checks, checks._Remix(got, score, material)):
        for t in new["tracks"]:
            if t["name"] != track["name"]:
                continue
            for p in t["play"]:
                if p.get("take") == play["take"] and p.get("at") == play["at"]:
                    old = p.get("hits_out") if isinstance(p.get("hits_out"), list) else []
                    p["hits_out"] = _merged(old, cuts)
                    count += len(cuts)
                    where.append(f"{t['name']} song bars {play['take'][0]:g}-{play['take'][1]:g}")
    if not count or sc.check(new, material.facts()):
        return []
    return [{"what": f"old hits taken out of the takes: {count} hit(s) in {'; '.join(dict.fromkeys(where))}", "score": new}]


def _merged(old: list, new: list) -> list:
    """Cuts already written and the ones asked for now, on the take as it now plays: at one place the depths add up."""
    out = {round(p["bar"], 2): dict(p) for p in old}
    for p in new:
        there = out.get(round(p["bar"], 2))
        if there is None:
            out[round(p["bar"], 2)] = dict(p)
        else:
            there["db"] = round(min(MOST_DB, there["db"] + p["db"]), 1)
            there["hz"] = sorted(set(there["hz"]) | set(p["hz"]))
    return [out[k] for k in sorted(out)]


def left(score: dict, material, rendered=None) -> list[dict]:
    """The old hits still named in the takes of a score, as places to act on by other means (a new hit laid on it, another
    take): ``[{"track", "bar": remix bar, "db": how it stands against the rest, "hz": where it lives}]``, in order. Read on
    ``rendered``, the render of this very score, where the caller has it. Call it on the score with the cuts written in."""
    from . import checks
    from .render import render

    r = checks._Remix(render(score, material) if rendered is None else rendered, score, material)
    out = [{"track": t["name"], "bar": round(p["at"] + h["s"] / r.bar_s, 3), "db": h["db"], "hz": h["hz"]}
           for t, p, read, played in _takes(checks, r) for h in read(played) if h["db"] >= checks.HEARD_REFUSE_DB]
    return sorted(out, key=lambda x: (x["bar"], x["track"]))


def _named(checks, r) -> list:
    """``(track, play, cuts at song bars)`` of the rendered takes that hold hits to cut."""
    out = []
    for t, p, read, played in _takes(checks, r):
        cuts = solve(read, played, r.rate)
        if cuts:
            out.append((t, p, to_bars(cuts, p["take"][0], r.bpm, p.get("stretch", 1))))
    return out


def _takes(checks, r):
    """``(track, play, read, played)`` of every rendered take that is not of the drums: ``read(audio)`` gives the check's own
    ``"hits"`` for the take playing as ``audio`` against the finished mix, ``played`` is how it plays now."""
    for t, p in r.takes:
        x = r.audio(t["name"])
        if t["part"] == "drums" or x is None or "drums" not in r.material.parts:
            continue
        a, b = p["take"]
        song_bpm, stretch = r.material.bpm, r.material.bpm / r.bpm * p.get("stretch", 1)
        raw, drums = (r.material.take(part, a, b, song_bpm, 1, p.get("pitch", 0)).mean(axis=1) for part in (t["part"], "drums"))
        from . import take_clean

        raw = take_clean._filtered(raw, t.get("strip") or [], r.material.rate)
        i, n = r.frame(p["at"]), int(len(raw) * stretch)
        every = np.zeros((len(r.mix.stereo), 2), np.float32)
        for name in r.raw:
            if (y := r.audio(name)) is not None:
                every[:len(y)] += y[:len(every)]
        played, mix, whole = (np.asarray(y[i:i + n]) for y in (x, r.mix.stereo, every))
        n = min(len(played), len(mix), len(whole))
        played, mix, whole = played[:n], mix[:n], whole[:n]

        def read(new, played=played, mix=mix, whole=whole, raw=raw, drums=drums, stretch=stretch):
            change = new - played                      # what is cut from the take is cut from the mix and the tracks with it
            return checks.old_heard(raw, drums, new, mix + change, whole + change, rate=r.rate, bar_s=r.bar_s, stretch=stretch).get("hits", [])

        yield t, p, read, played
