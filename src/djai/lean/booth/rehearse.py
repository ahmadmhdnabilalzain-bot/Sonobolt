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
Over the join: the key each deck sounds in (its bass, melody and voice as played, so a key move counts), the words that meet,
and the loudness before, in and after. The booth's own checks run on the same bars.

Limits: a kick reading needs a kick of each deck within 120 ms of each other; a key is an estimate from a few bars; words are a speech
model's, placed by the grid.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from ..setplan import camelot_distance, estimate_key
from . import check, check_score, engine, score as booth_score
from .song import BEATS, PARTS

SOUNDS_DB = -45.0           # a part quieter than this on a beat is not sounding
BASS_WITHIN_DB = 12.0       # two basses, or two voices: both sound and are this close
KICK_REACH_S = 0.12         # kicks farther apart than this are not the same beat's
KICK_HZ, KICK_UNDER_DB, KICK_RISE_DB = 180.0, 25.0, 6.0        # a kick: the low band climbs this much, this near its loud ones
MIN_KICKS = 4
ALTERNATIVES = (2, 4)


def _db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12)) if len(x) else -120.0


def _kick_times(drums: np.ndarray, rate: int) -> np.ndarray:
    """Frames of the kicks of one drum part, read against its own level, wherever in the beat they fall. Both decks are
    read the same way, so what this method adds to a place cancels in the gap between them."""
    if np.abs(drums).max(initial=0.0) < 1e-4:
        return np.zeros(0, int)
    low = sosfiltfilt(butter(4, KICK_HZ, "low", fs=rate, output="sos"), np.asarray(drums, np.float64))
    hop, win = max(int(0.002 * rate), 1), int(0.012 * rate)
    total = np.concatenate(([0.0], np.cumsum(low ** 2)))
    at = np.arange(0, max(len(low) - win, 0), hop)
    level = np.sqrt((total[at + win] - total[at]) / win)
    db = 20 * np.log10(level + 1e-7)
    loud = np.percentile(db, 98)
    back = 15                                                       # 30 ms
    rise = np.zeros(len(db))
    rise[back:] = db[back:] - db[:-back]
    out, last = [], -10 ** 9
    for i in np.flatnonzero((rise >= KICK_RISE_DB) & (db > loud - KICK_UNDER_DB)):
        if i - last > 50:                                           # 100 ms since the kick before was still rising
            a, b = max(i - back, 0), min(i + 20, len(level) - 1)
            steep = a + int(np.argmax(np.diff(level[a:b + 1])))      # where it climbs fastest
            out.append(int(at[steep] + win // 2))
        last = i
    return np.asarray(out, int)


def _gaps(one: np.ndarray, two: np.ndarray, rate: int) -> list[tuple[int, float]]:
    """``(frame of the first deck's kick, ms the second's nearest kick is later)`` for every pair near enough."""
    if not len(one) or not len(two):
        return []
    out = []
    for k in one:
        d = int(two[np.argmin(np.abs(two - k))] - k)
        if abs(d) <= KICK_REACH_S * rate:
            out.append((int(k), 1000 * d / rate))
    return out


def _join_line(kicks: list[np.ndarray], ids: list[str], gaps: list[tuple[int, float]], a: int, b: int) -> str:
    """One line for the whole join, or why there is none."""
    inside = [k[(k >= a) & (k < b)] for k in kicks]
    few = [i for i, k in zip(ids, inside) if len(k) < MIN_KICKS]
    if few:
        return "kicks in the join: not enough kicks in " + " and ".join(few)
    values = [v for k, v in gaps if a <= k < b]
    if len(values) < MIN_KICKS:
        return "kicks in the join: the two decks' kicks do not come near each other often enough to compare"
    quarter = max(len(values) // 4, 1)
    drift = np.median(values[-quarter:]) - np.median(values[:quarter])
    return (f"kicks in the join ({ids[1]} against {ids[0]}, + is later): median {np.median(values):+.0f} ms, worst "
            f"{max(values, key=abs):+.0f} ms, drift from first to last {drift:+.0f} ms, {len(values)} pairs")


def _off_sixteenth(kicks: np.ndarray, lines: np.ndarray) -> float | None:
    """Median signed distance, in frames, of the kicks from the nearest of ``lines``."""
    if len(kicks) < MIN_KICKS or len(lines) < 2:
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
    own = _kick_times(song.read("drums", fa, fb).mean(axis=1), rate) + fa
    lines = np.array([song.at(1 + k / 16) for k in range(int((a - 1) * 16), int((b - 1) * 16) + 2)])
    alone = _off_sixteenth(own, lines)
    by_itself = "not readable" if alone is None else f"{1000 * alone / rate:+.0f} ms"
    return f"{name}: kicks {1000 * here / rate:+.0f} ms from the mix's sixteenths; the song by itself {by_itself}"


def _words(folder: Path, song, play: dict, first: int, last: int) -> list[tuple[float, str]]:
    """``(mix bar, word)`` of the words a play sings in mix bars [first, last). A reversed play sings none."""
    from .sounds import heard_words

    if play.get("reverse"):
        return []
    time, bar_s = float(play.get("time", 1)), BEATS * 60.0 / song.bpm
    out = []
    for at, n, begin in engine._pieces(play):
        for w in heard_words(folder):
            bar = at + ((w["start"] - song.beat0 / song.rate) / bar_s + 1 - begin) * time
            if at - 1e-6 <= bar < at + n and first <= bar < last:
                out.append((bar, w["word"].strip(" .,!?\"'")))
    return sorted(out)


def _decks(score: dict, songs: dict, first: int, last: int, cache: Path | None) -> list[dict]:
    """Every play that sounds in the window, its four parts rendered alone."""
    out = []
    for play in sorted(score.get("plays", []), key=lambda p: p["at"]):
        if not (play["at"] < last and play["at"] + play["bars"] > first):
            continue
        parts = {}
        for word, stem in PARTS.items():
            parts[stem] = engine.render(check_score.alone(score, play, word), songs, first, last, only={play["id"]},
                                        limit=False, cache=cache).audio.mean(axis=1)
        out.append({"play": play, "parts": parts})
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
            "partial_channels": True, "joins": [],
            "stops": [[max(a - shift, 1), b - shift] for a, b in score.get("stops", []) if b > first and a < last],
            "decks": [{"song": d["play"]["song"], "channel": d["play"]["id"],
                       "from_bar": max(d["play"]["at"], first) - shift,
                       "to_bar": min(d["play"]["at"] + d["play"]["bars"], last) - shift,
                       "pattern": check_score.pattern(d["play"], songs[d["play"]["song"]])} for d in decks]}
    heard = {f"{d['play']['id']}.{stem}": x[:len(mix)] for d in decks for stem, x in d["parts"].items()}
    found = [{"name": c.name, "passed": c.passed, "judged": c.judged, "advisory": c.advisory, "why": c.why,
              "bar": None if c.bar is None else c.bar + shift} for c in check.check_mix(mix, rate, plan, heard)]
    return [f for f in found if f["bar"] is None or inside_from <= f["bar"] < inside_to]


def _key(deck: dict, a: int, b: int, rate: int) -> str | None:
    stems = {k: np.repeat(deck["parts"][k][a:b, None], 2, axis=1) for k in ("bass", "other", "vocals")}
    if _db(sum(stems.values())) < SOUNDS_DB or b - a < 2 * rate:
        return None
    return estimate_key(stems, rate).get("camelot")


def rehearse(score: dict, songs_dir: str | Path, from_bar: int, to_bar: int, *, cache: str | Path | None = None) -> dict:
    """``{bars, beats, keys, key_apart, energy, words, findings, heard, text}``, or ``{refused, text}``."""
    from .run import load_songs

    songs_dir, cache = Path(songs_dir), Path(cache) if cache else None
    songs = load_songs(score, songs_dir)
    refused, _ = booth_score.check(score, songs) if songs else (["no song of this score has a folder"], [])
    if not refused and not (1 <= from_bar < to_bar <= score["bars"] + 1
                            and from_bar == int(from_bar) and to_bar == int(to_bar)):
        refused = [f"rehearse whole bars inside the mix: from bar 1, up to {score['bars'] + 1:g} (not included)"]
    if refused:
        return {"refused": refused, "text": "NOT PLAYED: " + "; ".join(refused)}
    first, last = int(from_bar), int(to_bar)
    rate = next(iter(songs.values())).rate
    lo_bar, hi_bar = max(first - 1, 1), min(last + 1, int(score["bars"]) + 1)          # a bar around, to judge the inside
    done = engine.render(score, songs, lo_bar, hi_bar, cache=cache)
    tempo = booth_score.tempo_map(score, rate)
    zero = booth_score.frame(tempo, first)
    start, stop = zero - booth_score.frame(tempo, lo_bar), booth_score.frame(tempo, last) - booth_score.frame(tempo, lo_bar)
    around = _decks(score, songs, lo_bar, hi_bar, cache)
    decks = [{"play": d["play"], "parts": {k: v[start:stop] for k, v in d["parts"].items()}} for d in around
             if d["play"]["at"] < last and d["play"]["at"] + d["play"]["bars"] > first]

    kicks = [_kick_times(d["parts"]["drums"], rate) for d in decks]
    beats = []
    for k in range((last - first) * BEATS):
        bar = first + k / BEATS
        a, b = booth_score.frame(tempo, bar) - zero, booth_score.frame(tempo, bar + 1 / BEATS) - zero
        on = [i for i, d in enumerate(decks) if d["play"]["at"] - 1e-6 <= bar < d["play"]["at"] + d["play"]["bars"] - 1e-6]
        loud = {decks[i]["play"]["id"]: {word: round(_db(decks[i]["parts"][stem][a:b])) for word, stem in PARTS.items()}
                for i in on}
        apart = None
        if len(on) >= 2:
            early = KICK_REACH_S * rate / 2                  # a kick a hair ahead of the beat is that beat's
            here = [v for x, v in _gaps(kicks[on[0]], kicks[on[1]], rate) if a - early <= x < b - early]
            if here:
                apart = round(float(np.median(here)), 1)
        clash = {}
        for part in ("bass", "voice"):
            levels = sorted((v[part] for v in loud.values() if v[part] > SOUNDS_DB), reverse=True)
            clash[part] = len(levels) >= 2 and levels[0] - levels[1] <= BASS_WITHIN_DB
        beats.append({"bar": int(bar), "beat": k % BEATS + 1, "kicks_apart_ms": apart, "levels": loud,
                      "two_basses": clash["bass"], "two_voices": clash["voice"]})

    together = [i for i, row in enumerate(beats) if len(row["levels"]) >= 2]
    lo, hi = (together[0], together[-1] + 1) if together else (0, 0)
    at = [booth_score.frame(tempo, first + i / BEATS) - zero for i in (0, lo, hi, len(beats))]
    whole = done.audio.mean(axis=1)
    edges = [0, at[1] + start, at[2] + start, len(whole)]            # with the bar around: before and after have material
    energy = {name: round(_db(whole[a:b]), 1) if b - a > rate // 4 and together else None
              for name, a, b in zip(("before", "in", "after"), edges, edges[1:])}
    join = None
    if together:
        pair = [i for i, d in enumerate(decks) if d["play"]["id"] in beats[together[0]]["levels"]][:2]
        ids = [decks[i]["play"]["id"] for i in pair]
        join = _join_line([kicks[i] for i in pair], ids, _gaps(kicks[pair[0]], kicks[pair[1]], rate), at[1], at[2])
    sixteenths = np.array([booth_score.frame(tempo, first + k / 16) - zero for k in range((last - first) * 16 + 1)])
    grid = []
    for d, k in zip(decks, kicks):
        record = json.loads((songs_dir / d["play"]["song"] / "song.json").read_text(encoding="utf-8"))
        grid.append(_grid_line(d, songs[d["play"]["song"]], record.get("confidence"), k, sixteenths, first, last))
    keys = {d["play"]["id"]: _key(d, at[1], at[2], rate) for d in decks} if together else {}
    known = [v for v in keys.values() if v]
    words = {d["play"]["id"]: _words(songs_dir / d["play"]["song"], songs[d["play"]["song"]], d["play"], first, last)
             for d in decks}
    result = {"bars": [first, last], "beats": beats, "kicks_join": join, "grid": grid, "keys": keys,
              "key_apart": camelot_distance(known[0], known[1]) if len(known) >= 2 else None, "energy": energy,
              "words": words, "findings": _findings(score, songs, around, done.audio, done.frames, rate, lo_bar, hi_bar,
                                                    first, last),
              "heard": None}
    result["text"] = _text(result, {d["play"]["id"]: d["play"]["song"] for d in decks})
    return result


def _failed(result: dict) -> list[dict]:
    return [f for f in result["findings"] if not f["advisory"] and not (f["judged"] and f["passed"])]


def _text(r: dict, names: dict[str, str]) -> str:
    ids = list(names)
    lines = [f"REHEARSAL of mix bars {r['bars'][0]} to {r['bars'][1] - 1} (measurements, not hearing)",
             "decks: " + ", ".join(f"{i} = song {names[i]}" for i in ids),
             "bar.beat | kicks apart ms | " + " | ".join(f"{i} D B M V dB" for i in ids) + " | meets"]
    for row in r["beats"]:
        cells = []
        for i in ids:
            v = row["levels"].get(i)
            cells.append("-" if v is None else " ".join(str(v[p]) if v[p] > SOUNDS_DB else "." for p in PARTS))
        meets = [name for name, on in (("TWO BASSES", row["two_basses"]), ("TWO VOICES", row["two_voices"])) if on]
        apart = "-" if row["kicks_apart_ms"] is None else f"{row['kicks_apart_ms']:+g}"
        lines.append(f"{row['bar']}.{row['beat']} | {apart} | " + " | ".join(cells) + " | " + ", ".join(meets))
    if r["kicks_join"]:
        lines.append(r["kicks_join"])
    lines += [f"grid of {line}" for line in r["grid"]]
    if r["keys"]:
        lines.append("keys as they sound in the join: " + ", ".join(f"{i} {k or 'not known'}" for i, k in r["keys"].items())
                     + ("" if r["key_apart"] is None else f" | {r['key_apart']} step(s) apart on the Camelot wheel"))
    for i, sung in r["words"].items():
        if sung:
            lines.append(f"words of {i}: " + " ".join(f"{w}({b:.2f})" for b, w in sung))
    lines.append("loudness dB: " + ", ".join(f"{k} {'-' if v is None else v}" for k, v in r["energy"].items()))
    lines += [f"{'NOT JUDGED' if not f['judged'] else 'FAILED'} {f['name']}" + (f", bar {f['bar']}" if f["bar"] else "")
              + f": {f['why']}" for f in _failed(r)] or ["every check on these bars was judged and passed"]
    lines.append("HEARD: nobody has listened.")
    return "\n".join(lines)


def compare(alternatives: dict[str, dict], songs_dir: str | Path, from_bar: int, to_bar: int, *,
            cache: str | Path | None = None) -> dict:
    """``{results, text}`` for the same bars of two to four scores, by name."""
    if not ALTERNATIVES[0] <= len(alternatives) <= ALTERNATIVES[1]:
        return {"results": {}, "text": f"NOT PLAYED: give {ALTERNATIVES[0]} to {ALTERNATIVES[1]} ways of writing the join"}
    results = {name: rehearse(score, songs_dir, from_bar, to_bar, cache=cache) for name, score in alternatives.items()}
    lines = [f"THE SAME BARS {from_bar} to {to_bar - 1}, {len(results)} WAYS (measurements, not hearing)",
             "way | kicks apart at worst ms | beats of two basses | beats of two voices | keys apart | dB before / in / after "
             "| failed checks"]
    for name, r in results.items():
        if "refused" in r:
            lines.append(f"{name} | {r['text']}")
            continue
        apart = [abs(row["kicks_apart_ms"]) for row in r["beats"] if row["kicks_apart_ms"] is not None]
        lines.append(" | ".join((
            name, f"{max(apart):g}" if apart else "-", str(sum(row["two_basses"] for row in r["beats"])),
            str(sum(row["two_voices"] for row in r["beats"])), "-" if r["key_apart"] is None else str(r["key_apart"]),
            " / ".join("-" if v is None else f"{v:g}" for v in r["energy"].values()),
            ", ".join(sorted({f["name"] for f in _failed(r)})) or "none")))
    return {"results": results, "text": "\n".join(lines)}


def main(argv=None) -> None:
    """``python -m djai.lean.booth.rehearse SCORE.json SONGS_DIR FROM_BAR TO_BAR``"""
    import argparse

    ap = argparse.ArgumentParser(prog="djai.lean.booth.rehearse")
    for name in ("score", "songs"):
        ap.add_argument(name)
    ap.add_argument("from_bar", type=int)
    ap.add_argument("to_bar", type=int)
    ap.add_argument("--cache", help="where stretched passages are kept (default: a cache folder next to the score)")
    a = ap.parse_args(argv)
    score = json.loads(Path(a.score).read_text(encoding="utf-8"))
    cache = a.cache or Path(a.score).resolve().parent / "cache"
    logging.getLogger(__name__).warning("%s", rehearse(score, a.songs, a.from_bar, a.to_bar, cache=cache)["text"])


if __name__ == "__main__":
    main()
