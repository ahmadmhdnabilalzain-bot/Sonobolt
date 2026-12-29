"""A rehearsal (DJAI-573, 574): the DJ plays a few bars of his score before he signs, and reads what a DJ gets from his
headphones, beat by beat. ``rehearse(score, songs_dir, from_bar, to_bar)`` renders and checks only mix bars ``from_bar`` up
to ``to_bar`` (not included); ``compare`` puts the same join, written two to four ways, in one table.

These are measurements, not hearing. ``heard`` in the result is where a listener's answer can be put later; nobody is
called now.

The bars are rendered with one bar of the mix around them, so that the window's own cut is not judged as a fault and the
loudness before and after can be read.

Per beat: how far the two decks' kicks land apart (each deck's own low-band onsets, on the beat or off it, paired nearest to
nearest; one line sums up the join), where each deck's kicks sit against the mix's sixteenths and where the song's sit
against its own, which parts of each deck sound and how loud (dB under full scale, as the
deck plays them: its EQ, filters and faders included, the mix's limiter not), and for two basses or two voices a mark.
The last line is the verdict: what is wrong, worst first (two voices over 2 beats, keys over 2 steps apart with both decks'
melodies or voices up, kicks over 10 ms apart or drifting, then any failed check). It says "passed" only when nothing
stands. A clash that is wanted is declared in the score (``meant``) and is then named as meant. Kicks are compared only while
both decks' drums sound. A scratch or a shot in the bars is rendered by
itself, shown beat by beat, counted as a voice or a bass when it is one (not when it takes the whole song), and named when
the turntable refuses it, it does not measure up, or it is not heard. With ``repair`` the same bars are tried other ways (the later song from another bar, its voice held
out, a key move, a nudge) and the best is named.

Over the join: the key each deck sounds in (its bass, melody and voice as played, so a key move counts), the words that meet,
and the loudness before, in and after. The booth's own checks run on the same bars.

Which hits are kicks is ``kicks.read``'s: real for that song and audible in the mix. The pairs that decided are listed.
A song that is not in major or minor (``mode``) gets no key and no steps: its tonic and notes are named and held against the other
song's, and the repair tries a ``key`` move only where the measured notes fit better after it.

Limits: a kick reading needs a kick of each deck within 120 ms of each other; a key is an estimate from a few bars; words are a speech
model's, placed by the grid.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

from ..setplan import camelot_distance, estimate_key
from . import censor, chains, cues, check, check_score, closelook, crossfader, engine, placing, soundshot, tuning, kicks as kicktimes, mode, score as booth_score, sections
from .marks import grid_marks
from .song import BEATS, LETTERS, PARTS

SOUNDS_DB = -45.0           # a part quieter than this on a beat is not sounding
BASS_WITHIN_DB = 12.0       # two basses, or two voices: both sound and are this close
ALTERNATIVES = (2, 4)
RIDE_PAIRS, RIDE_FIT_MS, RIDE_AGREE = 6, 8.0, 0.7    # ride only where 6 pairs and 7 in 10 lie this near one line
PAIRS_SAID = 32
BASS_UNDER_NOTE = 48                                   # a tone under C3 is a bass
RIDE_BACK_MS_PER_S = 2.5                               # back to the plan after the join this gently
DRUMS_OFF_DB = -60.0        # drums quieter than this on a beat are off: a kick there is compared with nothing
VOICE_BEATS, KEY_STEPS, KICK_MS = 2, 2, 10.0       # over these the verdict names it
ENTRY_SHIFTS, KEY_MOVES = (4, -4, 8, -8), (-1, 1, -2, 2, -3, 3)


def _db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12)) if len(x) else -120.0


def _join_line(found: list[np.ndarray], ids: list[str], second: dict, rate: int, join: tuple, both: tuple) -> str:
    """One line for the whole join, or why there is none. ``both``: the stretch of ``join`` in which both drums sound."""
    few = [i for i, k in zip(ids, found) if np.sum((k >= join[0]) & (k < join[1])) < kicktimes.MIN_KICKS]
    inside = [k[(k >= both[0]) & (k < both[1])] for k in found]
    if few:
        return "kicks in the join: not enough kicks in " + " and ".join(few)
    paired, own_one, own_two = kicktimes.pairs(*inside, rate)
    line = kicktimes.summary([v for _, v in paired], tuple(ids), float(second.get("nudge_ms", 0)))
    return f"kicks in the join: {line}; hits of their own: {ids[0]} {len(own_one)}, {ids[1]} {len(own_two)}"


def _gap(found: list[np.ndarray], ids: list[str], rate: int, a: int, b: int) -> dict | None:
    """``{deck, median, worst, drift, over}`` of the pairs of kicks in [a, b); None with too few to say."""
    paired = [v for _, v in kicktimes.pairs(*(k[(k >= a) & (k < b)] for k in found), rate)[0]]
    if len(paired) < kicktimes.MIN_KICKS:
        return None
    values, quarter = np.asarray(paired), max(len(paired) // 4, 1)
    return {"deck": ids[1], "against": ids[0], "median": float(np.median(values)),
            "worst": float(values[np.argmax(np.abs(values))]),
            "drift": float(np.median(values[-quarter:]) - np.median(values[:quarter])),
            "over": int(np.sum(np.abs(values) > KICK_MS))}


def _problems(r: dict, meant: list) -> list[dict]:
    """``{what, weight, say, meant}`` of everything wrong with the bars, worst first. ``weight``: times over its limit."""
    out = []
    for t in r["thrown"]:
        if t["faults"]:
            out.append((t["name"], 1.0, f"{t['name']}: " + "; ".join(t["faults"]),
                        not all(x.startswith("NOT JUDGED") for x in t["faults"])))
        elif t["level"] is None:
            out.append((t["name"], 1.0, f"{t['name']} is not heard in these bars"))
    voices = sum(row["two_voices"] for row in r["beats"])
    if voices > VOICE_BEATS:
        out.append(("voices", voices / VOICE_BEATS, f"two voices sing over each other on {voices} beats"))
    up = sum(len([1 for v in row["levels"].values() if max(v["melody"], v["voice"], v["bass"]) > SOUNDS_DB]) >= 2
             for row in r["beats"])          # a bass has a key too: it counts while the music is down
    if r["key_apart"] is not None and r["key_apart"] > KEY_STEPS and up > VOICE_BEATS:
        out.append(("key", r["key_apart"] / KEY_STEPS,
                    f"keys {r['key_apart']} steps apart with both decks' melodies or voices up on {up} beats"))
    if r["fit"] is not None and r["fit"] < mode.RUBS and up > VOICE_BEATS:
        out.append(("key", mode.RUBS / max(r["fit"], 0.1),
                    f"{mode.verdict(r['fit'])}, with both decks' melodies or voices up on {up} beats"))
    g = r["kick_gap"]
    if g and (abs(g["drift"]) > kicktimes.DRIFT_MS or abs(g["median"]) > KICK_MS or g["over"] >= kicktimes.MIN_KICKS):
        drifting = abs(g["drift"]) > kicktimes.DRIFT_MS
        out.append(("kicks", max(abs(g["median"]), abs(g["drift"]), abs(g["worst"])) / KICK_MS,
                    f"{g['deck']}'s kicks " + (f"drift {g['drift']:+.0f} ms" if drifting else f"sit {g['median']:+.0f} ms")
                    + f" against {g['against']}'s (worst {g['worst']:+.0f})"))
    both_drums = sum(sum(v["drums"] > DRUMS_OFF_DB for v in row["levels"].values()) >= 2 for row in r["beats"])
    if g is None and both_drums >= kicktimes.MIN_KICKS:
        out.append(("kicks", 1.0, f"kicks not judged: both decks' drums sound on {both_drums} beats and too few of their kicks "
                                  "could be compared", False))
    named = check.MEANT_BY
    for f in _failed(r):
        what = named.get(f["name"], f["name"])
        if what not in {w for w, *_ in out}:
            out.append((what, 1.0 if f["judged"] else 0.5,
                        f"{f['name']} {'failed' if f['judged'] else 'could not be judged'}"
                        + (f" at bar {f['bar']}" if f["bar"] else ""), f["judged"]))
    excused = {m["what"]: m["why"] for m in meant
               if m.get("from", r["bars"][0]) < r["bars"][1] and m.get("to", r["bars"][1]) > r["bars"][0]}
    return [{"what": what, "weight": round(weight, 2), "say": say, "judged": rest[0] if rest else True,
             "meant": excused.get(what)} for what, weight, say, *rest in sorted(out, key=lambda p: -p[1])]


def _cost(result: dict) -> float:
    return sum(p["weight"] for p in result.get("problems", []) if not p["meant"])


def ride_for(score: dict, play: dict, pairs: list) -> list | None:
    """The ``ride`` that would hold ``play``'s kicks on the other deck's, from the rehearsal's ``kick_pairs``; None unless
    enough of them lie along one line that a hand can follow."""
    return _ride_from(score, play, pairs)[0]


def _ride_from(score: dict, play: dict, pairs: list) -> tuple[list | None, str]:
    """``(points, "")``, or ``(None, why not)`` with the numbers that decided."""
    if "ride" in play or play.get("reverse"):
        return None, "the play already has a ride" if "ride" in play else "a reversed play takes no ride"
    if len(pairs) < RIDE_PAIRS:
        return None, f"{len(pairs)} kick pairs, a ride needs {RIDE_PAIRS}"
    rate = 44100
    tempo = booth_score.tempo_map(score, rate)
    bars = np.array([b for b, _ in pairs])
    ms = np.array([v for _, v in pairs])
    seconds = np.array([booth_score.frame(tempo, b) for b in bars]) / rate
    slopes = [(ms[j] - ms[i]) / (seconds[j] - seconds[i]) for i in range(len(ms)) for j in range(i + 1, len(ms))
              if seconds[j] - seconds[i] > 0.5]
    if not slopes or bars[-1] <= bars[0]:
        return None, f"the {len(pairs)} pairs lie too close together in time to give a line"
    slope = float(np.median(slopes))
    fitted = slope * seconds + float(np.median(ms - slope * seconds))
    near = int(np.sum(np.abs(ms - fitted) <= RIDE_FIT_MS))
    line = (f"{len(pairs)} pairs, {near} of them ({100 * near / len(ms):.0f} %) within {RIDE_FIT_MS:g} ms of one line running "
            f"{slope:+.1f} ms a second")
    if near < max(RIDE_PAIRS, RIDE_AGREE * len(ms)):
        return None, f"{line}: a ride needs {RIDE_PAIRS} pairs and {100 * RIDE_AGREE:.0f} % on the line"
    if abs(slope) > booth_score.RIDE_MS_PER_S:
        return None, f"{line}: a hand may run at most {booth_score.RIDE_MS_PER_S:g} ms a second (0.5 %)"
    one, two = (-float(np.clip(v, -booth_score.RIDE_MAX_MS, booth_score.RIDE_MAX_MS)) for v in (fitted[0], fitted[-1]))
    points = [[float(bars[0]), round(one, 1)], [float(bars[-1]), round(two, 1)]]
    end = float(play["at"]) + float(play["bars"])
    bar_s = (booth_score.frame(tempo, bars[-1] + 1) - booth_score.frame(tempo, bars[-1])) / rate
    back = max(int(np.ceil(abs(two) / RIDE_BACK_MS_PER_S / bar_s)), 1)
    home = min(float(bars[-1]) + back, end)
    if home > bars[-1] + 1e-3:
        points.append([home, round(two * (1 - (home - float(bars[-1])) / back), 1)])
    return points, ""


def _no_worse(before: dict | None, after: dict | None) -> bool:
    """Real drums must not come out worse: median, drift and worst each no further than they were (2, 2 and 5 ms grace)."""
    if not before or not after:
        return False
    return all(abs(after[k]) <= abs(before[k]) + grace for k, grace in (("median", 2), ("drift", 2), ("worst", 5)))


def _ways(score: dict, result: dict, first: int, last: int):
    """``(what is changed, score)``: the later song of the join, played otherwise."""
    plays = sorted((p for p in score["plays"] if p["at"] < last and p["at"] + p["bars"] > first), key=lambda p: p["at"])
    if len(plays) < 2:
        return
    one, two = plays[0], plays[1]
    wrong = {p["what"] for p in result["problems"] if not p["meant"]}

    def with_(change: dict) -> dict:
        return {**score, "plays": [{**p, **change} if p["id"] == two["id"] else p for p in score["plays"]]}

    name, end = two["id"], min(one["at"] + one["bars"], two["at"] + two["bars"])
    if "voices" in wrong and end > two["at"]:
        quiet = [[two["at"], -60], [end, -60], [end, 0]] if end < two["at"] + two["bars"] else [[two["at"], -60]]
        yield f"hold {name}'s voice out until bar {end:g}", with_({"moves": {**(two.get("moves") or {}), "voice": quiet}})
    if "key" in wrong:
        for k in KEY_MOVES if not result["keys_said"] else result["key_moves"]:
            yield f'play {name} with "key": {k}', with_({"key": k})
    if wrong & {"voices", "key"}:
        for k in ENTRY_SHIFTS:
            yield f"bring {name} in from its bar {two['from'] + k:g} instead of {two['from']:g}", with_({"from": two["from"] + k})
    g = result["kick_gap"]
    drifting = g and abs(g["drift"]) > kicktimes.DRIFT_MS            # a steady gap is a nudge, not a ride
    if "kicks" in wrong and drifting and (ride := ride_for(score, two, result["kick_pairs"])):
        yield f"ride {name}'s pitch: {ride}", with_({"ride": ride})
    if "kicks" in wrong and g and abs(g["drift"]) <= kicktimes.DRIFT_MS:
        nudge = round(float(two.get("nudge_ms", 0)) - g["median"])
        if abs(nudge) <= booth_score.MAX_NUDGE_MS:
            yield f"nudge {name}: nudge_ms {nudge:+d}", with_({"nudge_ms": nudge})


def _why_no_ride(score: dict, best: dict, first: int, last: int, ridden: dict | None) -> str:
    """For kicks still wrong after the repair and no ride in it: why, with the numbers."""
    plays = sorted((p for p in score["plays"] if p["at"] < last and p["at"] + p["bars"] > first), key=lambda p: p["at"])
    if len(plays) < 2 or not any(p["what"] == "kicks" and not p["meant"] for p in best["problems"]):
        return ""
    gap, pairs = best["kick_gap"], best["kick_pairs"]
    if not gap:
        return f"only {len(pairs)} kick pairs, too few to read a gap"
    if abs(gap["drift"]) <= kicktimes.DRIFT_MS:
        return (f"the gap does not drift ({gap['drift']:+.0f} ms, a ride is for over {kicktimes.DRIFT_MS:g}): "
                "a nudge is the cure for a steady gap")
    points, why = _ride_from(score, plays[1], pairs)
    if points is None:
        return why
    if not ridden:
        return f"the ride {points} could not be played or its kicks could not be read"
    return (f"the ride {points} was tried and not kept: with it median {ridden['median']:+.0f}, worst {ridden['worst']:+.0f}, "
            f"drift {ridden['drift']:+.0f} ms, against {gap['median']:+.0f}, {gap['worst']:+.0f}, {gap['drift']:+.0f} without")


def _repair(score: dict, songs_dir: Path, first: int, last: int, result: dict, cache: Path | None) -> dict:
    """The best that was found: one change at a time, the best kept, then one more on top of it."""
    best, how, tried, ridden = result, [], 0, None
    for _ in range(3):
        found = None
        for what, other in _ways(score, best, first, last):
            r = rehearse(other, songs_dir, first, last, cache=cache)
            tried += 1
            if what.startswith("ride "):
                ridden = r.get("kick_gap") or {}
                if not _no_worse(best["kick_gap"], ridden):
                    continue
            if "refused" not in r and _cost(r) < _cost(found[2] if found else best) - 0.05:
                found = (what, other, r)
        if not found:
            break
        how.append(found[0])
        score, best = found[1], found[2]
        if not _cost(best):
            break
    left = [p["say"] for p in best["problems"] if not p["meant"]]
    return {"changes": how, "left": left, "tried": tried, "score": score, "kicks_before": result["kick_gap"],
            "no_ride": _why_no_ride(score, best, first, last, ridden) if not any(c.startswith("ride ") for c in how) else "",
            "kicks_after": best["kick_gap"]}


def _verdict(problems: list[dict]) -> str:
    wrong = [p["say"] for p in problems if not p["meant"] and p["judged"]]
    open_ = [p["say"] for p in problems if not p["meant"] and not p["judged"]]
    meant = [f"{p['say']} (meant: {p['meant']})" for p in problems if p["meant"]]
    tail = ("; " + "; ".join(meant)) if meant else ""
    if wrong:
        return "VERDICT, do not sign these bars yet, worst first: " + "; ".join(wrong + open_) + tail
    if open_:
        return ("VERDICT: nothing wrong was found on these bars, but this much could not be judged on them, which is not a "
                "pass (the check of the whole mix must judge it): " + "; ".join(open_) + tail)
    return "VERDICT: every check on these bars was judged and passed" + (f", except what is meant{tail}" if meant else "")


def _off_sixteenth(kicks: np.ndarray, lines: np.ndarray) -> float | None:
    """Median signed distance, in frames, of the kicks from the nearest of ``lines``."""
    if len(kicks) < kicktimes.MIN_KICKS or len(lines) < 2:
        return None
    d = [float(k - lines[np.argmin(np.abs(lines - k))]) for k in kicks]
    return float(np.median(d))


def _grid_line(deck: dict, song, confidence, kicks: np.ndarray, sixteenths: np.ndarray, first: int, last: int) -> str:
    """Where this deck's kicks sit against the mix's sixteenths, and where the song's sit against its own grid."""
    play, rate = deck["play"], song.rate
    name = f"{play['id']} (song {play['song']}, grid confidence {confidence or 'not stated'})"
    here = _off_sixteenth(kicks, sixteenths)
    if here is None:
        return f"{name}: too few kicks to place"
    a = float(play["from"]) + max(first - play["at"], 0) / float(play.get("time", 1))
    b = min(a + (last - first) / float(play.get("time", 1)), song.bars + 1)
    fa, fb = int(song.at(a)), int(song.at(b))
    own = kicktimes.times(song.read("drums", fa, fb).mean(axis=1), rate, kicktimes.least(song.kick_db, None)) + fa
    lines = np.array([song.at(1 + k / 16) for k in range(int((a - 1) * 16), int((b - 1) * 16) + 2)])
    alone = _off_sixteenth(own, lines)
    by_itself = "not readable" if alone is None else f"{1000 * alone / rate:+.0f} ms"
    return f"{name}: kicks {1000 * here / rate:+.0f} ms from the mix's sixteenths; the song by itself {by_itself}"


def _words(folder: Path, song, play: dict, first: int, last: int) -> list[tuple[float, float, str]]:
    """``(mix bar, mix bar it ends, word)`` of the words of a play's song in mix bars [first, last), switched on or not. A
    reversed play sings none."""
    from .sounds import heard_words

    if play.get("reverse"):
        return []
    time, bar_s = float(play.get("time", 1)), BEATS * 60.0 / song.bpm
    out = []
    for at, n, begin in engine._pieces(play):
        for w in heard_words(folder):
            bar = at + ((w["start"] - song.beat0 / song.rate) / bar_s + 1 - begin) * time
            if at - 1e-6 <= bar < at + n and first <= bar < last:
                out.append((bar, bar + (w["end"] - w["start"]) / bar_s * time, w["word"].strip(" .,!?\"'")))
    return sorted(out)


def _sung(deck: dict, words: list, tempo, zero: int) -> list[tuple[float, str]]:
    """The words that are really heard: those over which the deck's voice, as played, is not switched off."""
    voice, out = deck["parts"][PARTS["voice"]], []
    for bar, end, word in words:
        a, b = (booth_score.frame(tempo, x) - zero for x in (bar, end))
        piece = voice[max(a, 0):b]
        if len(piece) and _db(piece) > SOUNDS_DB:
            out.append((bar, word))
    return out


def _sections(folder: Path, play: dict, first: int, last: int) -> list[str]:
    """The song's sections a play passes in mix bars [first, last), each with how sure it is; none without the file."""
    data = sections.read(folder)
    if data is None or play.get("reverse"):
        return []
    time, out = float(play.get("time", 1)), {}
    for at, n, begin in engine._pieces(play):
        for s in data["sections"]:
            a, b = max(s["start_bar"] + 1, begin), min(s["end_bar"] + 1, begin + n / time)
            lo, hi = max(at + (a - begin) * time, first), min(at + (b - begin) * time, last)
            if hi - lo > 1e-6:
                out.setdefault(round(lo, 2), f"{sections.named(s)} from mix bar {lo:g}")
    return [out[k] for k in sorted(out)]


def _decks(score: dict, songs: dict, first: int, last: int, cache: Path | None) -> list[dict]:
    """Every play that sounds in the window, its four parts rendered alone."""
    out = []
    for play in sorted(score.get("plays", []), key=lambda p: p["at"]):
        if not (play["at"] < last and play["at"] + play["bars"] > first):
            continue
        parts = {}
        for stem in PARTS.values():
            parts[stem] = engine.render(score, songs, first, last, only={play["id"]}, limit=False, cache=cache,
                                        measure=stem).audio.mean(axis=1)
        out.append({"play": play, "parts": parts})
    return out


def _thrown(score: dict, songs: dict, first: int, last: int, tempo, zero: int, cache: Path | None) -> list[dict]:
    """Every scratch and shot that sounds in mix bars [first, last), each rendered by itself (its own effects, no plays, no
    master): ``{name, at, song, part, audio, faults, differs}``; ``audio`` is mono over the window."""
    from .run import _faults

    items = [("scratch", k, s, [float(s["at"])], float(s["spec"]["beats"])) for k, s in enumerate(score.get("scratches", []))]
    items += [("shot", k, s, [float(at) for at in s["at"]], float(s["beats"])) for k, s in enumerate(score.get("shots", []))]
    items += [("tone", k, t, [float(t["at"])], float(t["beats"])) for k, t in enumerate(score.get("tones", []))]
    out = []
    for kind, k, item, places, beats in items:
        hits = [i for i, at in enumerate(places) if at < last and at + beats / BEATS > first]
        if not hits:
            continue
        one = dict(item)
        if kind == "shot":
            one["at"] = [places[i] for i in hits]
            if isinstance(item.get("key"), list):
                one["key"] = [item["key"][i] for i in hits]
        begin = max(int(min(first, *(places[i] for i in hits))), 1)
        solo = {**score, "plays": [], "effects": [], "master": {}, "meant": [], "stops": [], "scratches": [], "shots": [],
                "tones": [], {"scratch": "scratches", "shot": "shots", "tone": "tones"}[kind]: [one]}
        done = engine.render(solo, songs, begin, last, cache=cache, limit=False)
        skip = zero - booth_score.frame(tempo, begin)
        receipt = done.receipts[0] if done.receipts else {}
        if kind == "scratch" and receipt and not receipt.get("refused"):
            close = closelook.look(score, songs, k, cache=cache)
            receipt = {**receipt, "measured": [*receipt.get("measured", []), *close], "differs": [
                *receipt.get("differs", []), *(c["why"] for c in close if c["name"] == "scratch_pattern" and c["advisory"])]}
        low = kind == "tone" and booth_score.TONE_NOTES[0] <= soundshot.midi(item["note"]) < BASS_UNDER_NOTE
        out.append({"name": f"{kind} {k + 1}", "at": places[hits[0]], "song": item.get("song", item.get("note")),
                    "part": item.get("part", "beat" if low else "music"),
                    "audio": done.audio.mean(axis=1)[skip:], "faults": _faults(receipt), "differs": receipt.get("differs", [])})
    return out


def _findings(score: dict, songs: dict, decks: list[dict], audio: np.ndarray, frames: list[int], rate: int,
              first: int, last: int, inside_from: int, inside_to: int) -> list[dict]:
    """The booth's checks on bars [first, last); what they find outside [inside_from, inside_to) is left out. The cut of
    the render itself is faded, so that it is not heard as a click."""
    shift = first - 1
    mix = np.array(audio, np.float32)
    ramp = np.linspace(0.0, 1.0, int(0.02 * rate), dtype=np.float32)[:, None]
    if first > 1:
        mix[:len(ramp)] *= ramp
    if last <= score["bars"]:
        mix[-len(ramp):] *= ramp[::-1]
    plan = {"bars": frames, "bpm": [60.0 * rate * BEATS / max(b - a, 1) for a, b in zip(frames, frames[1:])],
            "partial_channels": True, "joins": [], "first_bar": first,
            "meant": [{**x, "from": x["from"] - shift, "to": x["to"] - shift} for x in score.get("meant", [])
                      if x["what"] in booth_score.NEEDS_BARS and x["to"] > first and x["from"] < last],
            "stops": [[max(a - shift, 1), b - shift] for a, b in score.get("stops", []) if b > first and a < last],
            "decks": [{"id": d["play"]["id"], "cents": tuning.cents(score, d["play"], songs[d["play"]["song"]]), "kick_db": songs[d["play"]["song"]].kick_db_in(d["play"]),
                       "song": d["play"]["song"], "channel": d["play"]["id"],
                       "from_bar": max(d["play"]["at"], first) - shift, "landed": d["play"]["at"],
                       "to_bar": min(d["play"]["at"] + d["play"]["bars"], last) - shift,
                       "pattern": check_score.pattern(d["play"], songs[d["play"]["song"]]),
                       "snare_pattern": check_score.pattern(d["play"], songs[d["play"]["song"]], "snare"),
                       "keys": [(bar - shift, code) for bar, code in check_score.deck_keys(d["play"], songs[d["play"]["song"]])],
                       "mode": songs[d["play"]["song"]].mode, "key_move": float(d["play"].get("key") or 0)}
                      for d in decks]}
    heard = {f"{d['play']['id']}.{stem}": x[:len(mix)] for d in decks for stem, x in d["parts"].items()}
    found = [{"name": c.name, "passed": c.passed, "judged": c.judged, "advisory": c.advisory, "why": c.why,
              "bar": None if c.bar is None else c.bar + shift}
             for c in check.check_mix(mix, rate, plan, heard) if c.name != "song_level"]       # needs the songs' own bars
    return [f for f in found if f["bar"] is None or inside_from <= f["bar"] < inside_to]


def _key(deck: dict, a: int, b: int, rate: int) -> str | None:
    stems = {k: np.repeat(deck["parts"][k][a:b, None], 2, axis=1) for k in ("bass", "other", "vocals")}
    if _db(sum(stems.values())) < SOUNDS_DB or b - a < 2 * rate:
        return None
    return estimate_key(stems, rate).get("camelot")


def _notes_apart(decks: list[dict], songs: dict) -> dict:
    """``keys_said``: the decks whose song has no sure place on the wheel, in words, as moved. ``fit``: how well the notes of the first
    two decks go together, when one of them is such a song. ``key_moves``: the ``key`` values of the second that better it."""
    found = [(d["play"], songs[d["play"]["song"]].mode) for d in decks]
    modes = {play["id"]: mode.named(m, float(play.get("key") or 0)) for play, m in found if not mode.on_wheel(m)}
    out = {"keys_said": modes, "fit": None, "key_moves": []}
    if len(found) >= 2 and modes.keys() & {play["id"] for play, _ in found[:2]}:
        (one, first), (two, second) = found[:2]
        moves = [float(p.get("key") or 0) for p in (one, two)]
        out["fit"] = mode.fit(first, second, *moves)
        out["key_moves"] = [k for k, _ in mode.key_moves(second, first, moves[1], moves[0], (0, *KEY_MOVES))]
    return out


def rehearse(score: dict, songs_dir: str | Path, from_bar: int, to_bar: int, *, cache: str | Path | None = None,
             repair: bool = False) -> dict:
    """``{bars, beats, keys, key_apart, energy, words, findings, heard, text}``, or ``{refused, text}``."""
    from .run import load_songs

    songs_dir, cache = Path(songs_dir), Path(cache) if cache else None
    try:
        score = chains.expand(score, songs_dir)
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        return {"refused": [str(exc)], "text": f"NOT PLAYED: {exc}"}
    songs = load_songs(score, songs_dir)
    try:
        score, songs = soundshot.expand(score, songs)
    except (KeyError, TypeError, ValueError) as exc:
        return {"refused": [str(exc)], "text": f"NOT PLAYED: {exc}"}
    refused, _ = booth_score.check(score, songs) if songs else (["no song of this score has a folder"], [])
    if not refused and not (1 <= from_bar < to_bar <= score["bars"] + 1
                            and from_bar == int(from_bar) and to_bar == int(to_bar)):
        refused = [f"rehearse whole bars inside the mix: from bar 1, up to {score['bars'] + 1:g} (not included)"]
    if refused:
        return {"refused": refused, "text": "NOT PLAYED: " + "; ".join(refused)}
    score = crossfader.expand(score)                 # before anything reads it: a crossfader line is the plays' levels
    written, score = score, tuning.apply(booth_score.own_tempo(cues.apply(score, songs)[0]), songs)                           # as played: every song at one tuning
    first, last = int(from_bar), int(to_bar)
    rate = next(iter(songs.values())).rate
    lo_bar, hi_bar = max(first - 1, 1), min(last + 1, int(score["bars"]) + 1)          # a bar around, to judge the inside
    done = engine.render(score, songs, lo_bar, hi_bar, cache=cache)
    tempo = booth_score.tempo_map(score, rate)
    zero = booth_score.frame(tempo, first)
    start, stop = zero - booth_score.frame(tempo, lo_bar), booth_score.frame(tempo, last) - booth_score.frame(tempo, lo_bar)
    around = _decks(score, songs, lo_bar, hi_bar, cache)
    inside = [d for d in around if d["play"]["at"] < last and d["play"]["at"] + d["play"]["bars"] > first]
    decks = [{"play": d["play"], "parts": {k: v[start:stop] for k, v in d["parts"].items()}} for d in inside]

    # read from a little before the window (a kick on its first frame has no rise of its own inside it) to its end: what comes
    # after must not count, a drop there would raise the level a kick is measured against
    ahead = min(int(0.5 * rate), start)
    over = kicktimes.low_loud(done.audio[start - ahead:stop].mean(axis=1), rate)
    strong = [songs[d["play"]["song"]].kick_db_in(d["play"]) for d in inside]
    read = [kicktimes.read(d["parts"]["drums"][start - ahead:stop], rate, kicktimes.least(s, over)) for d, s in zip(inside, strong)]
    kicks = [at - ahead for at, _ in read]
    weight = [db - s for (_, db), s in zip(read, strong)]        # each kick against its song's strong ones
    thrown = _thrown(score, songs, first, last, tempo, zero, cache)
    beats = []
    for k in range((last - first) * BEATS):
        bar = first + k / BEATS
        a, b = booth_score.frame(tempo, bar) - zero, booth_score.frame(tempo, bar + 1 / BEATS) - zero
        on = [i for i, d in enumerate(decks) if d["play"]["at"] - 1e-6 <= bar < d["play"]["at"] + d["play"]["bars"] - 1e-6]
        loud = {decks[i]["play"]["id"]: {word: round(_db(decks[i]["parts"][stem][a:b])) for word, stem in PARTS.items()}
                for i in on}
        apart, own = None, []
        if len(on) >= 2:
            early = kicktimes.PAIR_MS / 1000 * rate          # a kick a hair ahead of the beat is that beat's
            one, two = kicks[on[0]], kicks[on[1]]
            found, alone_one, alone_two = kicktimes.pairs(one, two, rate)
            here = [v for x, v in found if a - early <= x < b - early]
            if here:
                apart = round(float(np.median(here)), 1)
            names = [decks[i]["play"]["id"] for i in on[:2]]
            if all(loud[name]["drums"] > DRUMS_OFF_DB for name in names):       # a silent deck has nothing to be apart from
                for hits, other, name, against in ((alone_one, two, *names), (alone_two, one, names[1], names[0])):
                    own += [kicktimes.own_words(int(x), other, (b - a) / 4, name, against)
                            for x in hits if a - early <= x < b - early]
        in_it = {t["name"]: (round(_db(t["audio"][a:b])), t["part"]) for t in thrown if _db(t["audio"][a:b]) > SOUNDS_DB}
        clash = {}
        for part in ("bass", "voice"):                    # a scratch or a shot of that part counts as a deck's does
            holds = {"voice": ("voice",), "bass": ("beat", "instrumental")}[part]      # the sample parts that hold it
            levels = sorted([v[part] for v in loud.values() if v[part] > SOUNDS_DB]
                            + [db for db, its in in_it.values() if its in holds], reverse=True)
            clash[part] = len(levels) >= 2 and levels[0] - levels[1] <= BASS_WITHIN_DB
        if clash["bass"]:          # decks that take turns inside the beat are not two basses at once: read it in sixteenths
            lines = [booth_score.frame(tempo, bar + j / 16) - zero for j in range(5)]
            sources = [decks[i]["parts"][PARTS["bass"]] for i in on] + [t["audio"] for t in thrown if t["part"] in ("beat", "instrumental")]
            at_once = 0
            for a16, b16 in zip(lines, lines[1:]):
                levels = sorted((db for x in sources if (db := _db(x[a16:b16])) > SOUNDS_DB), reverse=True)
                at_once += len(levels) >= 2 and levels[0] - levels[1] <= BASS_WITHIN_DB
            clash["bass"] = at_once >= 2
        beats.append({"bar": int(bar), "beat": k % BEATS + 1, "kicks_apart_ms": apart, "own_hits": own, "levels": loud,
                      "thrown": {name: db for name, (db, _) in in_it.items()},
                      "two_basses": clash["bass"], "two_voices": clash["voice"]})

    together = [i for i, row in enumerate(beats) if len(row["levels"]) >= 2]
    lo, hi = (together[0], together[-1] + 1) if together else (0, 0)
    at = [booth_score.frame(tempo, first + i / BEATS) - zero for i in (0, lo, hi, len(beats))]
    whole = done.audio.mean(axis=1)
    edges = [0, at[1] + start, at[2] + start, len(whole)]            # with the bar around: before and after have material
    energy = {name: round(_db(whole[a:b]), 1) if b - a > rate // 4 and together else None
              for name, a, b in zip(("before", "in", "after"), edges, edges[1:])}
    join, gap, paired_at, decided = None, None, [], []
    if together:
        pair = [i for i, d in enumerate(decks) if d["play"]["id"] in beats[together[0]]["levels"]][:2]
        ids = [decks[i]["play"]["id"] for i in pair]
        heard_both = [i for i in together if all(beats[i]["levels"].get(n, {}).get("drums", -120) > DRUMS_OFF_DB for n in ids)]
        lo_k, hi_k = (heard_both[0], heard_both[-1] + 1) if heard_both else (lo, lo)
        a_k, b_k = (booth_score.frame(tempo, first + i / BEATS) - zero for i in (lo_k, hi_k))
        join = _join_line([kicks[i] for i in pair], ids, decks[pair[1]]["play"], rate, (at[1], at[2]), (a_k, b_k))
        gap = _gap([kicks[i] for i in pair], ids, rate, a_k, b_k)
        lines = [booth_score.frame(tempo, first + k / 16) - zero for k in range((last - first) * 16 + 1)]
        inside = [kicks[i][(kicks[i] >= a_k) & (kicks[i] < b_k)] for i in pair]
        paired_at = [(round(first + float(np.interp(k, lines, np.arange(len(lines)))) / 16, 3), round(v, 1))
                     for k, v in kicktimes.pairs(*inside, rate)[0]]
        for k, v in kicktimes.pairs(*inside, rate)[0]:
            place = float(np.interp(k, lines, np.arange(len(lines)))) / 16
            other = int(np.argmin(np.abs(kicks[pair[1]] - k - v * rate / 1000)))
            decided.append(f"{first + int(place + 1 / 16)}.{1 + int(place * BEATS + 0.25) % BEATS} {v:+.0f} ms "
                           f"({ids[0]} {weight[pair[0]][int(np.searchsorted(kicks[pair[0]], k))]:+.0f}, "
                           f"{ids[1]} {weight[pair[1]][other]:+.0f} dB)")
    sixteenths = np.array([booth_score.frame(tempo, first + k / 16) - zero for k in range((last - first) * 16 + 1)])
    grid = []
    for d, k in zip(decks, kicks):
        record = json.loads((songs_dir / d["play"]["song"] / "song.json").read_text(encoding="utf-8"))
        grid.append(_grid_line(d, songs[d["play"]["song"]], record.get("confidence"), k, sixteenths, first, last))
    short = {d["play"]["id"]: _key(d, at[1], at[2], rate) for d in decks} if together else {}
    join_bar = first + lo / BEATS
    keys = {d["play"]["id"]: ([code for bar, code in check_score.deck_keys(d["play"], songs[d["play"]["song"]])
                               if bar <= join_bar + 1e-9] or [None])[-1] for d in decks} if together else {}
    notes = _notes_apart(decks, songs) if together else {"keys_said": {}, "fit": None, "key_moves": []}
    if notes["keys_said"]:                              # a song off the wheel: no key for it and no steps, its notes are compared
        short = {}
    known = [v for v in keys.values() if v] if not notes["keys_said"] else []
    heard_keys = [v for v in short.values() if v]
    words = {d["play"]["id"]: _sung(d, _words(songs_dir / d["play"]["song"], songs[d["play"]["song"]], d["play"], first, last),
                                    tempo, zero)
             for d in decks}
    music = sum((x for d in decks for x in d["parts"].values()), np.zeros(stop - start, np.float32))
    for t in thrown:
        sounding = [k for k, row in enumerate(beats) if t["name"] in row["thrown"]]
        t["level"] = max((beats[k]["thrown"][t["name"]] for k in sounding), default=None)
        spans = [music[booth_score.frame(tempo, first + k / BEATS) - zero:booth_score.frame(tempo, first + (k + 1) / BEATS) - zero]
                 for k in sounding]
        t["music"] = round(_db(np.concatenate(spans))) if spans else None
        del t["audio"]
    result = {"thrown": thrown, "bars": [first, last], "beats": beats, "kicks_join": join, "grid": grid, "keys": keys, "keys_short": short,
              "key_apart_short": camelot_distance(*heard_keys[:2]) if len(heard_keys) >= 2 else None,
              "marks": {d["play"]["id"]: m for d in decks if (m := grid_marks(songs_dir / d["play"]["song"]))},
              "key_apart": camelot_distance(known[0], known[1]) if len(known) >= 2 else None, **notes, "energy": energy,
              "words": words, "sections": {d["play"]["id"]: _sections(songs_dir / d["play"]["song"], d["play"], first, last)
                                           for d in decks},
              "findings": _findings(score, songs, around, done.audio, done.frames, rate, lo_bar, hi_bar,
                                                    first, last),
              "heard": None, "kick_gap": gap, "kick_pairs": paired_at, "decided": decided}
    result["problems"] = _problems(result, score.get("meant", []))
    result["repair"] = _repair(written, songs_dir, first, last, result, cache) if repair and result["problems"] else None
    result["tuning"] = tuning.lines({**score, "plays": [d["play"] for d in decks]}, songs)
    result["placing"] = placing.warnings({**score, "plays": [d["play"] for d in decks],
                                          "shots": [s for s in score.get("shots", [])
                                                    if any(first <= float(at) < last for at in s["at"])]}, songs)
    result["censored"] = censor.said({**score, "plays": [d["play"] for d in decks]}, songs)
    result["text"] = _text(result, {d["play"]["id"]: d["play"]["song"] for d in decks})
    return result


def _failed(result: dict) -> list[dict]:
    return [f for f in result["findings"] if not f["advisory"] and not (f["judged"] and f["passed"])]


def _text(r: dict, names: dict[str, str]) -> str:
    ids = list(names)
    lines = [f"REHEARSAL of mix bars {r['bars'][0]} to {r['bars'][1] - 1} (measurements, not hearing)",
             "decks: " + ", ".join(f"{i} = song {names[i]}" for i in ids),
             "bar.beat | kicks apart ms | " + " | ".join(f"{i} {LETTERS} dB" for i in ids)
             + (" | thrown in dB" if r["thrown"] else "") + " | meets"]
    for row in r["beats"]:
        cells = []
        for i in ids:
            v = row["levels"].get(i)
            cells.append("-" if v is None else " ".join(str(v[p]) if v[p] > SOUNDS_DB else "." for p in PARTS))
        if r["thrown"]:
            cells.append(", ".join(f"{name} {db}" for name, db in row["thrown"].items()) or "-")
        meets = [name for name, on in (("TWO BASSES", row["two_basses"]), ("TWO VOICES", row["two_voices"])) if on]
        meets += row["own_hits"]
        apart = "-" if row["kicks_apart_ms"] is None else f"{row['kicks_apart_ms']:+g}"
        lines.append(f"{row['bar']}.{row['beat']} | {apart} | " + " | ".join(cells) + " | " + ", ".join(meets))
    if r["kicks_join"]:
        lines.append(r["kicks_join"])
    if r["decided"]:
        more = len(r["decided"]) - PAIRS_SAID
        lines.append("pairs that decided (bar.beat, ms later, each kick against its song's strong kicks): "
                     + "; ".join(r["decided"][:PAIRS_SAID]) + (f"; and {more} more" if more > 0 else ""))
    apart, short = r["key_apart"], r.get("key_apart_short")
    if apart is not None and short is not None and abs(short - apart) > check.KEY_DOUBT:
        lines.append("note: these bars alone read " + " and ".join(str(v) for v in r["keys_short"].values() if v)
                     + "; short readings are often wrong")
    lines += r["tuning"]
    lines += [f"warning: {x}" for x in r["placing"]]
    lines += [f"grid of {line}" for line in r["grid"]]
    lines += [f"{i}: {mark}" for i, mark in r["marks"].items()]
    if r["keys"]:
        lines.append("keys of the songs as moved: " + ", ".join(f"{i} {r['keys_said'].get(i) or k or 'not known'}" for i, k in r["keys"].items())
                     + ("" if r["key_apart"] is None else f" | {r['key_apart']} step(s) apart on the Camelot wheel")
                     + ("" if r["fit"] is None else f" | {mode.verdict(r['fit'])}"))
    lines += [f"sections of {i}: " + "; ".join(found) for i, found in r["sections"].items() if found]
    for i, sung in r["words"].items():
        if sung:
            lines.append(f"words of {i}: " + " ".join(f"{w}({b:.2f})" for b, w in sung))
    for t in r["thrown"]:
        heard = ("not heard" if t["level"] is None else
                 f"loudest beat {t['level']} dB, the decks under it {'silent' if t['music'] <= SOUNDS_DB else str(t['music']) + ' dB'}")
        lines.append(f"{t['name']} at mix bar {t['at']:g} (song {t['song']} {t['part']}): {heard}")
        lines += [f"{t['name']}: {x}" for x in t["faults"]] + [f"{t['name']} played differently: {x}" for x in t["differs"]]
    lines.append("loudness dB: " + ", ".join(f"{k} {'-' if v is None else v}" for k, v in r["energy"].items()))
    lines += [f"{'NOT JUDGED' if not f['judged'] else 'FAILED'} {f['name']}" + (f", bar {f['bar']}" if f["bar"] else "")
              + f": {f['why']}" for f in _failed(r)]
    if fix := r["repair"]:
        lines.append(f"BEST REPAIR found in {fix['tried']} tries: " + ("; ".join(fix["changes"]) or "none of them helped")
                     + (". Still wrong after it: " + "; ".join(fix["left"]) if fix["changes"] and fix["left"] else ""))
    if fix and fix["no_ride"]:
        lines.append(f"no ride: {fix['no_ride']}")
    if fix and fix["changes"]:
        said = [f"{n}: " + (f"median {g['median']:+.0f}, worst {g['worst']:+.0f}, drift {g['drift']:+.0f} ms" if g else "not read")
                for n, g in (("before", fix["kicks_before"]), ("after", fix["kicks_after"]))]
        lines.append("kicks " + "; ".join(said))
    lines += r.get("censored") or []
    lines.append("HEARD: nobody has listened.")
    lines.append(_verdict(r["problems"]))
    return "\n".join(lines)


def compare(alternatives: dict[str, dict], songs_dir: str | Path, from_bar: int, to_bar: int, *,
            cache: str | Path | None = None) -> dict:
    """``{results, text}`` for the same bars of two to four scores, by name."""
    if not ALTERNATIVES[0] <= len(alternatives) <= ALTERNATIVES[1]:
        return {"results": {}, "text": f"NOT PLAYED: give {ALTERNATIVES[0]} to {ALTERNATIVES[1]} ways of writing the join"}
    results = {name: rehearse(score, songs_dir, from_bar, to_bar, cache=cache) for name, score in alternatives.items()}
    lines = [f"THE SAME BARS {from_bar} to {to_bar - 1}, {len(results)} WAYS (measurements, not hearing)",
             "way | kicks apart at worst ms | beats of two basses | beats of two voices | keys apart | dB before / in / after "
             "| wrong, worst first"]
    for name, r in results.items():
        if "refused" in r:
            lines.append(f"{name} | {r['text']}")
            continue
        apart = [abs(row["kicks_apart_ms"]) for row in r["beats"] if row["kicks_apart_ms"] is not None]
        lines.append(" | ".join((
            name, f"{max(apart):g}" if apart else "-", str(sum(row["two_basses"] for row in r["beats"])),
            str(sum(row["two_voices"] for row in r["beats"])), "-" if r["key_apart"] is None else str(r["key_apart"]),
            " / ".join("-" if v is None else f"{v:g}" for v in r["energy"].values()),
            ", ".join(p["what"] for p in r["problems"] if not p["meant"]) or "none")))
    return {"results": results, "text": "\n".join(lines)}


def main(argv=None) -> None:
    """``python -m djai.lean.booth.rehearse SCORE.json SONGS_DIR FROM_BAR TO_BAR``"""
    import argparse

    ap = argparse.ArgumentParser(prog="djai.lean.booth.rehearse")
    for name in ("score", "songs"):
        ap.add_argument(name)
    ap.add_argument("from_bar", type=int)
    ap.add_argument("to_bar", type=int)
    ap.add_argument("--repair", action="store_true", help="try the join other ways and name the best")
    ap.add_argument("--cache", help="where stretched passages are kept (default: a cache folder next to the score)")
    a = ap.parse_args(argv)
    score = json.loads(Path(a.score).read_text(encoding="utf-8"))
    cache = a.cache or Path(a.score).resolve().parent / "cache"
    logging.getLogger(__name__).warning("%s", rehearse(score, a.songs, a.from_bar, a.to_bar, cache=cache, repair=a.repair)["text"])


if __name__ == "__main__":
    main()
