"""The delivery of a remix: what the owner is given for a song (DJAI-694, 700).

    python -m djai.lean.producer.delivery RUN_FOLDER [SONG_FOLDER]

``make(run, song_folder)`` writes ``RUN_FOLDER/delivery/``, plain files first: the remix; the singer over the new beat (8 bars
of a verse and 8 of the chorus where the form allows); the melody before and after, each alone, and as MIDI, with the new
parts as MIDI; key and tempo before and after as measured on both files; voice, drums, bass and melody before and after at the
same place of the song; the radio edit, the instrumental, the a cappella; and the page the owner opens, with the instrumental
on a second one (``owner_page``). That is handed over (``ready``); the extended mix, a whole render of its own, follows, and
the page says whether it is being made, ready or failed.

Nothing is written there unless four checks hold, and ``delivery_refused.json`` says which did not:

* **beat** the singer sits within ``BEAT_MS`` of the new beat: the song's own drum hits, after the change of tempo, against the
  remix's grid; and the rendered voice lies where the score's take puts it;
* **notes** the new instrument that plays the melody plays the notes written for it (octaves aside);
* **key** key and tempo heard in both files are the ones claimed;
* **clicks** no file has a click.

Limits: key and tempo readers are estimates (a short or modal song can be read wrong, and then the delivery is refused); a
song in a maqam with half-way notes is not checked for key; "no click" means no narrow jump far over its surroundings.
"""
from __future__ import annotations

import argparse
import filecmp
import json
import logging
import multiprocessing
import os
import signal
import tempfile
import shutil
import struct
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import soxr
from scipy.ndimage import uniform_filter1d

from .. import audio_io
from ..booth import kicks
from ..setplan import estimate_key
from . import listen_page, owner_page
from .score import SINGER_MOST                   # semitones the singer may be moved without a reason in the score

BEAT_MS, BEAT_HITS = 5.0, 8
NOTE_SEMITONES, NOTE_SHARE = 0.5, 0.85
RING_S = 1.0                                       # a plucked string is still heard this long over the notes after it
TEMPO_SHARE = 0.01
WINDOW = (8, 16)                                 # bars of the chorus
CLIP_DBFS, PEAK_DBFS, FADE_S = -18.0, -1.0, 0.005
VOICE_PARTS = ("voice", "lead", "backing")
DRUM_ROLES = ("kick", "snare", "hats", "percussion")
REAL_FAMILIES = ("zither", "strings", "mallet", "wind", "reed", "organ", "guitar", "piano", "lute", "fiddle", "brass", "epiano")
INSTRUMENT_WORDS = (                               # what a sound of those families is called; the first start that fits
    ("guitar.electric", "an electric guitar"), ("guitar.nylon", "a nylon-string guitar"), ("guitar.steel", "a steel-string guitar"),
    ("guitar", "a guitar"), ("epiano", "an electric piano"), ("piano", "a piano"), ("organ.accordion", "an accordion"),
    ("organ", "an organ"), ("strings.violin", "a violin"), ("strings", "strings"), ("brass", "brass"), ("fiddle.erhu", "an erhu"),
    ("fiddle", "a fiddle"), ("lute.sitar", "a sitar"), ("lute", "a lute"), ("mallet.balafon", "a balafon"),
    ("mallet.kalimba", "a kalimba"), ("mallet.made_kalimba", "a kalimba"), ("mallet.vibes", "a vibraphone"),
    ("mallet", "a marimba"), ("reed.oboe", "an oboe"), ("reed.sax", "a saxophone"), ("reed.chanter", "a bagpipe chanter"),
    ("wind.bamboo", "a bamboo flute"), ("wind", "a flute"), ("zither.qanun", "a qanun"), ("zither", "a zither"))
MELODY_BARS = 8
TUNE_IN_DROP = 4                                 # an instrument on the hook for less of a drop than this (or half a short one) is none
TUNE_BARS = 8                                    # the tune must be in the drops for this long, or the remix is not delivered
SHOWN_BARS = 4                                   # a piece of the hook or of a drop that is shown is never shorter
LENGTH_S = 0.25                                  # how far a version's length may be from what its bars say
NOTES_IN_KEY, TUNING_CENTS = 0.85, 25            # share of the new notes' time inside the singer's key; how far their tuning may be
MELODY = ("hook", "sung", "riff", "verse")          # which of the played tunes counts as "the melody"
PARTS = {"voice": "The singer", "drums": "Drums", "bass": "Bass", "melody": "Melody instruments"}
GM_DRUM = {"kick": 36, "snare": 38, "hats": 42, "percussion": 39}
PITCH_NAMES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
SHARPS = {0: 0, 7: 1, 2: 2, 9: 3, 4: 4, 11: 5, 6: 6, 5: -1, 10: -2, 3: -3, 8: -4, 1: -5}          # major scale -> key signature


def handed_on(run: Path) -> dict | None:
    """The report of the render that made ``run``'s remix, when the run kept it: the mix beside it is the remix byte for byte,
    its score is the best score, and the levels a stem is made at came back as numbers. The mended mix (``final``) first."""
    remix, best = run / "remix.flac", run / "best_score.json"
    for turn in [run / "final", *sorted((run / "turns").glob("*"), reverse=True)]:
        mix, report, score = turn / "mix.flac", turn / "mix.report.json", turn / "score.json"
        if not (mix.is_file() and report.is_file() and score.is_file() and filecmp.cmp(mix, remix, shallow=False)
                and _json(score) == _json(best)):
            continue
        got = _json(report)
        master = got.get("master") if isinstance(got, dict) else None
        if isinstance(master, dict) and all(isinstance(x, (int, float)) for x in
                                            [master.get("gain_db", 0), *(r.get("level_db") for r in master.get("sections") or [])]):
            return got
    return None


def _apart(mix_to: str, score: dict, material, told) -> None:
    """In a process of its own group: render the extended mix, keep its samples in ``mix_to``, say how it went."""
    from . import render, render_versions

    os.setpgrp()                                             # so that stopping it stops the processes it makes
    try:
        np.save(mix_to, render.render(render_versions.extended(score), material).mix)
        told.send(None)
    except BaseException as exc:  # noqa: BLE001 - whatever it was, it is said to the delivery, which stands
        told.send(f"{type(exc).__name__}: {exc}")


def longer_mix(score: dict, material) -> np.ndarray:
    """The samples of the extended mix, a whole render of its own, made in a process of its own where there is ``fork``: should
    that process die (no memory), the delivery that stands is not lost with it. ``RuntimeError`` says what went wrong."""
    if "fork" not in multiprocessing.get_all_start_methods():
        from . import render, render_versions

        return render.render(render_versions.extended(score), material).mix
    fork = multiprocessing.get_context("fork")
    with tempfile.TemporaryDirectory(prefix="djai-extended-") as folder:
        heard, told = fork.Pipe(duplex=False)
        process = fork.Process(target=_apart, args=(str(Path(folder) / "mix.npy"), score, material, told))
        process.start()
        told.close()
        answered = False
        try:
            try:
                said = heard.recv()
            except EOFError:                                 # it died without a word
                said = "the process that rendered it died"
            answered = True
            if said is not None:
                raise RuntimeError(said)
            return np.load(Path(folder) / "mix.npy")
        finally:
            if not answered:                                 # interrupted while it renders: stop it and what it made
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    process.kill()
            process.join()


def versions(score: dict, material, *, report: dict | None = None, mix: np.ndarray | None = None) -> dict:
    """The whole mix and the versions made with it, from the renderer: ``{"full", "radio": (a, b), "instrumental",
    "a_cappella"}``; the last two are None where no track is the singer's. ``report``, ``mix``: the finished remix of this very
    score (``handed_on``), which is then not rendered a second time. The extended mix is not among them: it follows the
    delivery (``_follow``)."""
    from . import render, render_parts, render_versions

    if report is None:
        full = render.render(score, material)
    else:
        clock = render_parts.Clock(float(score["bpm"]), material.rate)
        full = SimpleNamespace(rate=material.rate, mix=mix, report=report, at=lambda bar: clock.frame(bar))
    out = {"full": full, "radio": render_versions.radio(score), "instrumental": None, "a_cappella": None}
    if render_versions.voices(score):
        out["instrumental"] = render_versions.stem(score, material, "instrumental", full)
        out["a_cappella"] = render_versions.stem(score, material, "voice", full)
    return out


def words_kept(score: dict, material) -> int | None:
    """Per cent of the singer's words the remix keeps, by the voice's own count (``voice_plan.share``, the one count there
    is); None when no sung line was read in the song."""
    from . import voice_plan

    if not voice_plan.song_lines(material.song):
        return None
    return round(100 * voice_plan.share(material.song, [(t["a"], t["b"]) for t in _voice_takes(score)]))


class _Cut(Mapping):
    """The tracks of one render, from frame ``a`` up to ``b``."""

    def __init__(self, tracks: Mapping, a: int, b: int):
        self._tracks, self._a, self._b = tracks, a, b

    def __getitem__(self, name: str) -> np.ndarray:
        return np.array(self._tracks[name][self._a:self._b])

    def __iter__(self):
        return iter(self._tracks)

    def __len__(self):
        return len(self._tracks)


class _Whole:
    """One render of the whole remix, made when first asked for; every stretch shown is cut from its tracks. A stretch
    rendered alone costs what the whole does, and gives the same tracks. ``handed``: the report of the run's own render of
    this remix, whose levels are then taken and not looked for again."""

    def __init__(self, studio, score: dict, material, handed: dict | None):
        self._studio, self._score, self._material, self._handed = studio, score, material, handed
        self.rendered = None

    def stretch(self, a: float, b: float) -> SimpleNamespace:
        if self.rendered is None:
            more = {}
            if self._handed:
                from . import render

                names = frozenset(x["name"] for x in self._score["tracks"])
                more["stem"] = render.Stem(names, self._handed["master"], True)
            self.rendered = self._studio.render(self._score, self._material, **more)
        full = self.rendered
        return SimpleNamespace(tracks=_Cut(full.tracks, full.at(a), full.at(b)))


class Studio:
    """The neighbours this stands on; a test may stand in for any of them."""

    def __init__(self):
        from . import material, render, render_parts, sound_registry, tunes

        self.load, self.render = material.load, render.render
        self.notes_of, self.clock, self.signature = render_parts.notes_of, render_parts.Clock, render_parts.signature
        self.tune_rows, self.sounds, self.pitch_track = render_parts.tune_rows, sound_registry.sounds, tunes.pitch_track
        self.transposition = render_parts.transposition
        self.tempo = measured_tempo
        self.versions, self.longer = versions, longer_mix


class Refused(Exception):
    """A delivery that may not be made at all; the text says why."""


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _mono(x) -> np.ndarray:
    x = np.asarray(x, np.float32)
    return x.mean(axis=1) if x.ndim == 2 else x


def _db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt(np.mean(np.square(x, dtype=np.float64))) + 1e-12)) if len(x) else -240.0


# --------------------------------------------------------------------------- which places
def _voice_takes(score: dict) -> list[dict]:
    """``a, b`` song bars, ``at, end`` remix bars, ``s`` remix bars a song bar, ``pitch`` semitones it is moved, ``why`` the
    score gives (on the play or its track), for every take of the singer."""
    out = []
    for track in score.get("tracks") or []:
        if track.get("part") not in VOICE_PARTS:
            continue
        for play in track.get("play") or []:
            if "take" in play:
                (a, b), s = play["take"], play.get("stretch", 1)
                out.append({"a": a, "b": b, "at": play["at"], "s": s, "end": play["at"] + (b - a) * s, "pitch": play.get("pitch", 0),
                            "why": play.get("why") or track.get("why")})
    return out


def _before(material, part: str, a: float, b: float) -> np.ndarray:
    """Song bars a to b of one part exactly as the song has it: nothing cleaned, stretched or muted (``take`` mutes words its
    ends would cut, which can silence a whole span)."""
    song = material.song
    stem = {"voice": "voice" if "instrumental" in song.audio else "vocals", "melody": "other"}.get(part, part)
    return _mono(song.read(stem, int(round(song.at(a))), int(round(song.at(b)))))


def _drummed(score: dict, studio) -> set[int]:
    """The remix bars in which a drum track plays."""
    out: set[int] = set()
    for track in score.get("tracks") or []:
        if _group(track, studio) != "drums":
            continue
        for play in track.get("play") or []:
            if "take" in play:
                first, until = play["at"], play["at"] + (play["take"][1] - play["take"][0]) * play.get("stretch", 1)
            else:
                first, until = play.get("from", 1), play.get("to", 1)
            out.update(range(int(first), int(np.ceil(until))))
    return out


def _window(score: dict, material, studio) -> dict:
    """The chorus: ``{"a", "b"}`` song bars and ``{"from", "to"}`` remix bars of the same place, inside one take of the singer.
    Where the new beat plays under the singer; of those, the song's own chorus where the folder knows it, else the remix's
    chorus or drop where the most is sung."""
    takes = _voice_takes(score)
    if not takes:
        raise Refused("the singer is in no take of this score: there is nothing to show over the new beat")
    low, high = WINDOW
    choruses = [(s["from"], s["to"]) for s in material.sections if s.get("kind") == "chorus"]
    found = []
    for t in takes:
        for c1, c2 in choruses:
            a, b = max(t["a"], c1), min(t["b"], c2)
            if b > a:
                found.append((True, (b - a) * t["s"], t, a))
    big = [(s["from"], s["to"]) for s in score.get("sections") or [] if s.get("kind") in ("chorus", "drop")]
    for t in takes:
        inside = sum(max(0, min(t["end"], to) - max(t["at"], a)) for a, to in big)
        starts = [max(t["at"], a) for a, to in big if min(t["end"], to) > max(t["at"], a)] or [t["at"]]
        found.append((False, inside or (t["end"] - t["at"]) * 1e-3, t, t["a"] + (starts[0] - t["at"]) / t["s"]))
    drummed = _drummed(score, studio)

    def placed(own: bool, length: float, take: dict, a: float) -> tuple[tuple, dict]:
        n = min(max(length, low), high, take["end"] - take["at"])                    # remix bars
        a = max(take["a"], min(a, take["b"] - n / take["s"]))
        at = take["at"] + (a - take["a"]) * take["s"]
        bars = range(int(at), int(np.ceil(at + n)))
        beat = sum(bar in drummed for bar in bars) / max(len(bars), 1)
        return (beat >= 0.5, own, beat, length), {"a": a, "b": a + n / take["s"], "from": at, "to": at + n, "stretch": take["s"]}

    return max((placed(*x) for x in found), key=lambda x: x[0])[1]


# --------------------------------------------------------------------------- which bars the page plays
def _span(play: dict) -> tuple[float, float]:
    """The remix bars a play sounds in."""
    if "take" in play:
        a, b = play["take"]
        return float(play["at"]), float(play["at"]) + (b - a) * float(play.get("stretch", 1))
    return float(play.get("from", 1)), float(play.get("to", 1))


def _drops(score: dict) -> list[tuple[float, float]]:
    """``(from, to)`` remix bars of every drop: two drop sections end to end are one."""
    out: list[tuple[float, float]] = []
    for r in sorted(score.get("sections") or [], key=lambda x: x["from"]):
        if r.get("kind") == "drop":
            if out and r["from"] == out[-1][1]:
                out[-1] = (out[-1][0], r["to"])
            else:
                out.append((r["from"], r["to"]))
    return out


def places(score: dict) -> list[tuple[str, float]]:
    """``(label, seconds)`` of the places of the remix to jump to: the builds, the drops, the break, the mix-out."""
    rows = sorted(score.get("sections") or [], key=lambda x: x["from"])
    builds = [r["from"] for r in rows if r.get("kind") == "build"]
    drops = [a for a, _ in _drops(score)]
    breaks = [r["from"] for r in rows if r.get("kind") == "break"]
    after = [x for x in breaks if drops and x > drops[0]]
    outro = [r["from"] for r in rows if r.get("kind") == "outro"]
    found = [("First build", builds[:1]), ("First drop", drops[:1]), ("Break", (after or breaks)[:1]), ("Second build", builds[1:2]),
             ("Second drop", drops[1:2]), ("Mix-out", outro[-1:])]
    return sorted(((label, (at[0] - 1) * 240.0 / float(score["bpm"])) for label, at in found if at), key=lambda x: x[1])


def singer_pieces(score: dict, material, studio) -> tuple[list[tuple[int, int]], str]:
    """The remix bars that show the singer over the new beat, and what they are in words: eight bars of a verse and eight of the
    chorus where the beat plays under both, else up to sixteen of one stretch. Each piece lies in one take."""
    drummed, sung = _drummed(score, studio), {}
    for k, take in enumerate(_voice_takes(score)):
        for bar in range(int(np.ceil(take["at"])), int(take["end"])):
            if bar in drummed:
                at = take["a"] + (bar - take["at"]) / take["s"]
                sung.setdefault(bar, (k, next((x["kind"] for x in material.sections if x["from"] <= at < x["to"]), None)))

    def runs(kind: str | None) -> list[tuple[int, int]]:
        found: list[list[int]] = []
        last = None
        for bar in sorted(sung):
            take, its = sung[bar]
            if kind is not None and its != kind:
                continue
            if last == (bar - 1, take):
                found[-1][1] = bar + 1
            else:
                found.append([bar, bar + 1])
            last = (bar, take)
        return [(a, b) for a, b in found]

    verse = next((r for r in runs("verse") if r[1] - r[0] >= 8), None)
    chorus = next((r for r in runs("chorus") if r[1] - r[0] >= 8), None)
    if verse and chorus:
        return [(verse[0], verse[0] + 8), (chorus[0], chorus[0] + 8)], "16 bars: a verse line, then the chorus."
    if long := next((r for r in runs("chorus") if r[1] - r[0] >= 16), None):
        return [(long[0], long[0] + 16)], "16 bars of the chorus."
    if not sung:
        return [], ""
    a, b = max(runs(None), key=lambda r: r[1] - r[0])
    if b - a >= 16:
        return [(a, a + 16)], "16 bars with the singer over the new beat."
    return [(a, b)], f"{b - a} bars: the longest stretch where the singer is over the new beat."


def melody_window(score: dict, track: dict) -> tuple[float, float]:
    """The eight remix bars the melody is heard in: from the start of its phrase in the first drop it plays in, as long as it
    goes on without a gap."""
    spans = sorted(_span(p) for p in track.get("play") or [])
    drops = sorted((x["from"], x["to"]) for x in score.get("sections") or [] if x.get("kind") == "drop")
    start = next((max(a, float(lo)) for lo, hi in drops for a, b in spans if a < hi and b > lo), spans[0][0])
    end = start
    for a, b in spans:
        if a <= end + 1e-6 and b > end:
            end = b
    return start, min(end, start + MELODY_BARS)


def song_spans(track: dict, tune, first: float, last: float) -> list[tuple[float, float]]:
    """The song bars that sound in remix bars ``first`` to ``last`` of the melody's track, in that order: a take's own bars, a
    tune's bars going round. ``tune``: None for a recorded lead."""
    out, at = [], first
    while at < last - 1e-6:
        play = next((p for p in track.get("play") or [] if _span(p)[0] <= at + 1e-6 < _span(p)[1]), None)
        if play is None:
            break
        start, end = _span(play)
        if "take" in play:
            stretch = float(play.get("stretch", 1))
            a, n = play["take"][0] + (at - start) / stretch, (min(end, last) - at) / stretch
            at = min(end, last)
        else:
            offset = (at - start) % float(tune.bars)
            n = min(float(tune.bars) - offset, end - at, last - at)
            a, at = float(tune.from_) + offset, at + n
        out.append((a, a + n))
    return out


def _melody(score: dict, material) -> tuple[str, object, dict, dict]:
    """``(tune name, tune, the track that leads with it, its play)``: a new instrument on a tune read from the song, else the
    song's own recording of its instrument taken as the lead (the play is then a take, the tune its figure)."""
    tunes = {k: v for k, v in (material.tunes or {}).items() if not k.endswith("_raw")}
    if not tunes:
        raise Refused("no melody was read from the song, so none can be shown before or after")
    played = [(name, track, play) for track in score.get("tracks") or [] if "sound" in track
              for play in track.get("play") or [] if (name := play.get("tune")) in tunes]
    if not played:
        taken = [(track, play) for track in score.get("tracks") or [] if track.get("role") == "lead" or track.get("part") == "melody"
                 if "part" in track for play in track.get("play") or [] if "take" in play]
        if not taken:
            raise Refused("no new instrument plays the song's melody in this score: the melody after would be missing")
        track, play = min(taken, key=lambda x: (x[0].get("role") != "lead", x[1]["at"]))
        figure = next((tunes[n] for n in ("riff", "hook") if n in tunes and tunes[n].part not in VOICE_PARTS), next(iter(tunes.values())))
        return "recorded", figure, track, play
    name, track, play = min(played, key=lambda x: (MELODY.index(x[0]) if x[0] in MELODY else len(MELODY), x[2]["from"]))
    return name, tunes[name], track, play


def _role(track: dict, studio) -> str:
    if track.get("role"):
        return track["role"]
    if "part" in track:
        return "voice" if track["part"] in VOICE_PARTS else track["part"]
    sound = studio.sounds().get(track.get("sound"))
    return sound.role if sound else "lead"


def _group(track: dict, studio) -> str | None:
    role = _role(track, studio)
    return ("voice" if role == "voice" else "drums" if role in (*DRUM_ROLES, "drums") else "bass" if role == "bass"
            else "melody" if role in ("chords", "lead", "texture", "melody", "music", "song") else None)


def _sum(rendered, score: dict, studio, group: str) -> np.ndarray | None:
    names = [t["name"] for t in score["tracks"] if _group(t, studio) == group]
    parts = [_mono(rendered.tracks[n]) for n in names if n in rendered.tracks]
    return np.sum(parts, axis=0, dtype=np.float32) if parts else None


# --------------------------------------------------------------------------- the checks
def beat_offsets(score: dict, material) -> np.ndarray:
    """Ms each of the song's own kicks lies after the remix's grid, in every take of the singer, after the change of tempo.
    A piece of the song counts once however often it is played: this judges the grid and the change of tempo, and one bar
    whose drummer is late, looped through the drops, would otherwise outvote the rest of the song."""
    rate, bpm, found, read = material.rate, float(score["bpm"]), [], set()
    bar, beat = 240.0 / bpm, 60.0 / bpm
    for t in _voice_takes(score):
        if (piece := (round(t["a"], 3), round(t["b"], 3), t["s"])) in read:
            continue
        read.add(piece)
        drums = _mono(material.take("drums", t["a"], t["b"], bpm, stretch=t["s"]))
        when = (t["at"] - 1) * bar + kicks.times(drums, rate) / rate
        grid = beat * min(t["s"], 1.0)
        off = when - np.round(when / grid) * grid
        found += list(1000 * off[np.abs(off) <= min(0.06, grid / 4)])
    return np.asarray(found)


def placing(rendered_voice: np.ndarray, window: dict, score: dict, material) -> float | None:
    """Ms the rendered voice lies after where the score's take puts the song's voice; None when it cannot be told. The take is
    made whole, as the renderer makes it, and the window cut out of it."""
    rate, bpm = material.rate, float(score["bpm"])
    take = next(t for t in _voice_takes(score) if t["a"] - 1e-6 <= window["a"] and window["b"] <= t["b"] + 1e-6 and abs(t["at"] + (window["a"] - t["a"]) * t["s"] - window["from"]) < 1e-6)
    whole = _mono(material.take("voice", take["a"], take["b"], bpm, stretch=take["s"], **({"pitch": take["pitch"]} if take["pitch"] else {})))
    start = int(round((window["from"] - take["at"]) * 240.0 / bpm * rate))
    wanted = whole[start:start + len(rendered_voice)]
    n = min(len(wanted), len(rendered_voice))
    x, y = rendered_voice[:n].astype(np.float64), wanted[:n].astype(np.float64)
    if _db(x) < -60 or _db(y) < -60:
        return None
    reach, size = int(0.06 * rate), 1 << int(np.ceil(np.log2(2 * n)))
    cross = np.fft.irfft(np.fft.rfft(x, size) * np.conj(np.fft.rfft(y, size)), size)
    cross = np.concatenate([cross[-reach:], cross[:reach + 1]])
    return 1000.0 * (int(np.argmax(cross)) - reach) / rate


def notes_heard(audio: np.ndarray, rate: int, notes: list, start: int, pitch_track, struck: bool = False) -> tuple[int, int, int]:
    """``(right, heard, written)``: of the notes written for the instrument, how many a pitch could be read in, and how many of
    those are the written one (octaves aside). ``start``: the frame of the remix where ``audio`` begins. ``struck``: the sound
    is struck or plucked (its card), so a reading that is the pitch of a note struck just before, not the written one, is
    that string still ringing: nothing was read of the note. A held sound has no such excuse."""
    midi, _, step = pitch_track(audio, rate)
    spans = [((n.start - start) / rate, (n.start - start) / rate + n.length, n.pitch) for n in notes]
    alone = [(a, b, p) for i, (a, b, p) in enumerate(spans)
             if 0 <= a < len(audio) / rate and not any(j != i and c < b - 0.02 and d > a + 0.02 for j, (c, d, _) in enumerate(spans))]
    right = heard = 0
    def same(x: float, y: float) -> bool:
        return abs((x - y + 6) % 12 - 6) <= NOTE_SEMITONES

    for a, b, pitch in alone:
        inside = midi[int((a + 0.02) / step):max(int((b - 0.01) / step), int((a + 0.02) / step) + 1)]
        inside = inside[np.isfinite(inside)]
        if len(inside) < 3:
            continue
        read = float(np.median(inside))
        if struck and not same(read, pitch) and any(c < a and d > a - RING_S and same(read, before) for c, d, before in spans):
            continue
        heard += 1
        right += same(read, pitch)
    return right, heard, len(alone)


def notes_pass(right: int, heard: int, written: int) -> bool:
    """The line is the one written: at least half of the notes that stand alone were really read (else it is not known),
    and of those read ``NOTE_SHARE`` are right."""
    return bool(written) and heard * 2 >= written and right >= NOTE_SHARE * heard


@lru_cache(maxsize=1)
def _tracker():
    from beat_this.inference import Audio2Beats      # deferred: it pulls in torch

    return Audio2Beats(checkpoint_path="final0", device="cpu", dbn=False)


def measured_tempo(mono: np.ndarray, rate: int) -> float:
    """BPM of a recording as the beat tracker (Beat This) hears its beats, told nothing; 0 when it hears too few."""
    beats, _ = _tracker()(mono.astype(np.float32), rate)
    if len(beats) < 8:
        return 0.0
    gaps = np.diff(beats)
    n = np.round(gaps / np.median(gaps))                 # a missed beat counts as the two it is
    keep = (n >= 1) & (np.abs(gaps - n * np.median(gaps)) < 0.1 * np.median(gaps))
    return float(60.0 * n[keep].sum() / gaps[keep].sum())


def same_tempo(heard: float, claimed: float) -> bool:
    return any(abs(heard * k - claimed) <= TEMPO_SHARE * claimed for k in (0.5, 1.0, 2.0))


def same_key(found: dict, claimed: str, signature) -> bool:
    """The claimed key, or the one with the same notes (its relative), as the reader's first choice or, where it is unsure, its
    second."""
    heard = [found.get("key")] + ([(found.get("runner_up") or {}).get("key") if isinstance(found.get("runner_up"), dict) else found.get("runner_up")]
                                  if found.get("confidence", 1.0) < 0.15 else [])
    return any(k and signature(k) is not None and signature(k) == signature(claimed) for k in heard)


def fifth_off(found: dict, claimed: str | None, signature) -> bool:
    """The reader heard a key a fifth away from the claimed one, with the claimed one as its second reading: what a sound with
    strong overtones does to it."""
    runner = found.get("runner_up")
    a, b = signature(found.get("key")), signature(claimed)
    return a is not None and b is not None and (a - b) % 12 in (5, 7) and signature(runner.get("key") if isinstance(runner, dict) else runner) == b


def notes_in_key(score: dict, material, studio, move: float) -> tuple[float, int] | None:
    """``(share, notes)``: of the time the new pitched notes sound, how much lies in the song's key moved by ``move`` semitones
    as the singer is (a minor key takes its raised seventh too); None where the song's key is not read."""
    sig = studio.signature(material.key)
    if sig is None:
        return None
    scale = {(sig + move + step) % 12 for step in (0, 2, 4, 5, 7, 9, 11, *([8] if "min" in material.key.lower() else []))}
    clock, inside, total, count = studio.clock(float(score["bpm"]), material.rate), 0.0, 0.0, 0
    for track in score["tracks"]:
        sound = studio.sounds().get(track.get("sound"))
        if sound is None or sound.kind == "drum":
            continue
        for n in studio.notes_of(track, sound, score, material, clock, tuned=False):
            total, count = total + n.length, count + 1
            inside += n.length * (abs(n.pitch - round(n.pitch)) < 0.25 and round(n.pitch) % 12 in scale)
    return (inside / total if total else 1.0), count


def clicks(x: np.ndarray, rate: int) -> float | None:
    """Seconds of the first click: a jump of the wave a quarter of full scale high, ten times what is around it, a few samples
    wide (the rule of ``checks``). A click under a drum hit is not seen."""
    x = x if x.ndim == 2 else x[:, None]
    jump = np.abs(np.diff(x.astype(np.float64), 2, axis=0)).max(axis=1)
    around = np.sqrt(np.maximum(uniform_filter1d(jump ** 2, int(0.023 * rate)), 0))
    reach = rate // 200
    for p in np.flatnonzero((jump > 0.25) & (jump > 10 * around)):
        if (jump[max(p - reach, 0):p + reach] > 0.3 * jump[p]).sum() <= 10:
            return float(p / rate)
    return None


# --------------------------------------------------------------------------- MIDI
def _varlen(value: int) -> bytes:
    out = [value & 0x7F]
    while value := value >> 7:
        out.append(0x80 | value & 0x7F)
    return bytes(reversed(out))


def midi_file(tracks: list[tuple[str, int, list]], bpm: float, key: str | None, signature) -> bytes:
    """A standard MIDI file with tempo and key. ``tracks``: ``(name, channel, [(start beats, length beats, pitch, velocity)])``;
    a pitch between semitones is written as a pitch bend (the usual range of two semitones)."""
    tpq = 480

    def chunk(events: list[tuple[int, int, bytes]]) -> bytes:
        out, at = bytearray(), 0
        for tick, _, data in sorted(events, key=lambda e: (e[0], e[1])):
            out += _varlen(tick - at) + data
            at = tick
        out += b"\x00\xff\x2f\x00"
        return b"MTrk" + struct.pack(">I", len(out)) + bytes(out)

    head = [(0, 0, b"\xff\x51\x03" + int(round(60e6 / bpm)).to_bytes(3, "big")), (0, 0, b"\xff\x58\x04\x04\x02\x18\x08")]
    major = signature(key) if key else None
    if major is not None:
        minor = "min" in str(key).lower()
        head.append((0, 0, b"\xff\x59\x02" + struct.pack(">bB", SHARPS[major], minor)))
    chunks = [chunk(head)]
    for name, channel, notes in tracks:
        events = [(0, 0, b"\xff\x03" + _varlen(len(name.encode())) + name.encode())]
        for start, length, pitch, velocity in notes:
            number = int(np.clip(round(pitch), 0, 127))
            bend = int(np.clip(8192 + round((pitch - number) / 2 * 8192), 0, 16383))
            on, off = int(round(start * tpq)), int(round((start + length) * tpq))
            if channel != 9:
                events.append((on, 1, bytes((0xE0 | channel, bend & 0x7F, bend >> 7))))
            events.append((on, 2, bytes((0x90 | channel, number, int(np.clip(round(velocity * 127), 1, 127))))))
            events.append((max(off, on + 1), 0, bytes((0x80 | channel, number, 0))))
        chunks.append(chunk(events))
    return b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), tpq) + b"".join(chunks)


def _melody_midi(tune, material, studio) -> bytes:
    rows = studio.tune_rows(tune)
    notes = [((bar - 1) * 4 + (step - 1) / 4, length / 4, pitch, velocity) for bar, step, length, pitch, velocity in rows]
    return midi_file([("the song's melody", 0, notes)], material.bpm, material.key, studio.signature)


def _new_parts_midi(score: dict, material, studio) -> bytes:
    rate, bpm = material.rate, float(score["bpm"])
    clock, tracks, channel = studio.clock(bpm, rate), [], 0
    for track in score["tracks"]:
        if "sound" not in track:
            continue
        sound = studio.sounds().get(track["sound"])
        role = _role(track, studio)
        drum = sound is not None and sound.kind == "drum"
        notes = studio.notes_of(track, sound, score, material, clock, tuned=False)
        tracks.append((track["name"], 9 if drum else channel,
                       [(n.start / rate * bpm / 60, n.length * bpm / 60, GM_DRUM.get(role, 37) if drum else n.pitch, n.velocity) for n in notes]))
        if not drum:
            channel = (channel + 1) % 9
    return midi_file(tracks, bpm, score.get("key"), studio.signature)


def _clock(seconds: float) -> str:
    return f"{int(round(seconds)) // 60}:{int(round(seconds)) % 60:02d}"


def _versions(got: dict, bar_s: float, remix: np.ndarray) -> tuple[dict[str, np.ndarray], dict[str, float]]:
    """``(file stem -> audio, file stem -> the seconds it must last)`` of the versions; the radio edit is cut from the remix he
    gets."""
    full, rate = got["full"], got["full"].rate
    whole_s = len(full.mix) / rate
    a, b = got["radio"]
    radio = np.array(remix[full.at(a):full.at(b)], np.float32)
    edge = min(int(FADE_S * rate), len(radio) // 2)
    radio[:edge] *= np.linspace(0, 1, edge, dtype=np.float32)[:, None]
    radio[len(radio) - edge:] *= np.linspace(1, 0, edge, dtype=np.float32)[:, None]
    out = {"7_radio": radio}
    wanted = {"7_radio": (b - a) * bar_s}
    for key, stem in (("instrumental", "7_instrumental"), ("a_cappella", "7_a_cappella")):
        if got[key] is not None:
            out[stem], wanted[stem] = got[key].mix, whole_s
    return out, wanted


def read_midi(data: bytes) -> tuple[float, int]:
    """``(tempo BPM, how many notes are struck)`` of a MIDI file, read back from its bytes."""
    if data[:4] != b"MThd":
        raise ValueError("no MIDI header")
    bpm = 60e6 / int.from_bytes(data[data.index(b"\xff\x51\x03") + 3:][:3], "big")
    notes, k = 0, 14
    while k < len(data):
        end = k + 8 + int.from_bytes(data[k + 4:k + 8], "big")
        k += 8
        while k < end:
            while data[k] & 0x80:                       # the time before the event, in bytes of seven bits
                k += 1
            k += 1
            if data[k] == 0xFF:
                k += 3 + data[k + 2]
            else:
                notes += data[k] & 0xF0 == 0x90 and data[k + 2] > 0
                k += 3
    return bpm, notes


# --------------------------------------------------------------------------- the picture
def song_notes(rows: list, tune, spans: list) -> list[tuple[float, float, float]]:
    """The song's notes (``rows``: bar, step of sixteen, length in sixteenths, pitch, velocity; the tune's own bars) in the song
    bars ``spans`` laid end to end: ``(bar from the start, bars long, pitch)``. The figure goes round every ``tune.bars``."""
    out, at = [], 0.0
    for a, b in spans:
        for bar, step, length, pitch, _ in rows:
            x = (bar - 1) + (step - 1) / 16
            for k in range(int((a - tune.from_ - x) // tune.bars), int((b - tune.from_ - x) // tune.bars) + 2):
                place = tune.from_ + k * tune.bars + x
                if a - 1e-6 <= place < b - 1e-6:
                    out.append((round(at + place - a, 4), min(length / 16, b - place), pitch))
        at += b - a
    return sorted(out)


# --------------------------------------------------------------------------- who has the tune in each drop
def _hook_tunes(material) -> dict:
    """``"sung"`` and ``"figure"`` -> the hook as the singer sings it and as an instrument plays it, where either was read."""
    out = {}
    for name in ("sung", "riff", "hook"):
        tune = (material.tunes or {}).get(name)
        if tune is not None:
            out.setdefault("sung" if tune.part in VOICE_PARTS else "figure", tune)
    return out


def _read(tune) -> list[tuple[float, float]]:
    """The song bars where a tune was read."""
    return sorted((float(w), float(w) + float(tune.bars)) for w in {tune.from_, *(getattr(tune, "where", None) or [])})


def _places(material) -> dict:
    """Where the song's hook is, in song bars: ``material.hook_places``, the one list everything reads (the lead, 2 January).
    ``"chop"`` for the singer, ``"instrument"`` for what an instrument plays."""
    return {use: [(float(a), float(b)) for a, b in material.hook_places(use)] for use in ("chop", "instrument")}


def _on_hook(a: float, b: float, places: list) -> bool:
    """Song bars a to b lie mostly in these places."""
    return b > a and _union(places, a, b) >= (b - a) / 2


def _union(spans: list, a: float, b: float) -> float:
    """The bars of ``a`` to ``b`` that the spans cover, each counted once."""
    covered, end = 0.0, a
    for lo, hi in sorted(spans):
        covered, end = covered + max(0.0, min(hi, b) - max(lo, end)), max(end, min(hi, b))
    return covered


def _hook_plays(track: dict, score: dict, material, places: dict, move: float) -> tuple[str, list, str]:
    """``(kind, [(remix from, remix to, song bar, remix bars a song bar, pitch)], "sung" or "figure")`` of the plays of a track that
    sound the song's hook: an instrument (``"instrument"``: a new one on its notes, or the song's own recording of it) or the
    singer's own hook looped or chopped (``"singer"``). The song bar is None for a new instrument's notes. Judged by where
    the notes or the audio come from, never by the track's name; written notes carry no source and are not counted."""
    chopped, played = places["chop"], places["instrument"]
    either = chopped + played
    sound = str(track.get("sound", ""))
    found, which = [], set()
    if sound.startswith("chop."):
        chop = (score.get("chops") or {}).get(sound[5:]) or {}
        a, size = float(chop.get("from", 0)), float(chop.get("beats", 0)) / 4
        if chop.get("part", "voice") in VOICE_PARTS and _on_hook(a, a + size, chopped):
            for play in track.get("play") or []:
                lo, hi = _span(play)
                while size > 0 and lo < hi - 1e-6:
                    found.append((lo, min(lo + size, hi), a, 1.0, 0.0))
                    lo += size
        return "singer", found, "sung"
    if track.get("part") in VOICE_PARTS and "sound" not in track:
        for play in track.get("play") or []:
            if "take" in play and _on_hook(*map(float, play["take"]), chopped) and (float(play.get("pitch", 0)) - move) % 12 == 0:
                found.append((*_span(play), float(play["take"][0]), float(play.get("stretch", 1)), float(play.get("pitch", 0))))
        return "singer", found, "sung"
    card = None
    if sound:
        from . import sound_registry

        card = sound_registry.sounds().get(sound)
    if (track.get("role") or (card.role if card else None)) != "lead":
        return "instrument", [], "figure"
    for play in track.get("play") or []:
        if "sound" not in track:
            if track.get("part") in ("melody", "music") and "take" in play and _on_hook(*map(float, play["take"]), played):
                found.append((*_span(play), float(play["take"][0]), float(play.get("stretch", 1)), float(play.get("pitch", 0))))
                which.add("figure")
            continue
        tunes = material.tunes or {}
        of = None
        if "under" in play and "song" in play:
            a, b = map(float, play["song"])
            if play["under"] in (*VOICE_PARTS, "melody", "music") and _on_hook(a, b, either):
                of = "sung" if play["under"] in VOICE_PARTS else "figure"
        else:                                          # a tune read from the song: the hook where its own bars are
            tune = (tunes.get(play["tune"]) if play.get("tune") in ("riff", "hook", "sung") else
                    _hook_tunes(material).get("sung") if "hook" in play else None)
            if tune is not None and _on_hook(float(tune.from_), float(tune.from_) + float(tune.bars), either):
                of = "sung" if tune.part in VOICE_PARTS else "figure"
        if of:
            found.append((*_span(play), None, 1.0, 0.0))
            which.add(of)
    return "instrument", found, "figure" if "figure" in which or not which else "sung"


def drop_leads(score: dict, material, move: float = 0) -> list[dict]:
    """Every drop: ``{"drop": 1.., "from", "to", "kind": "instrument", "singer" or None, "bars": bars of it with the tune,
    "of": "sung" or "figure", "tracks": [(track, plays)]}``. An instrument on the hook counts from ``TUNE_IN_DROP`` bars (or
    half a shorter drop); the singer's own hook only over half the drop."""
    places, out = _places(material), []
    for k, (a, b) in enumerate(_drops(score), 1):
        here = {"instrument": [], "singer": []}
        for track in score.get("tracks") or []:
            kind, plays, of = _hook_plays(track, score, material, places, move)
            plays = [(max(lo, a), min(hi, b), None if s0 is None else s0 + (max(lo, a) - lo) / stretch, stretch, pitch)
                     for lo, hi, s0, stretch, pitch in plays if lo < b and hi > a]
            if plays:
                here[kind].append((track, plays, of))
        said = {"drop": k, "from": float(a), "to": float(b), "kind": None, "bars": 0, "of": None, "tracks": []}
        for kind, least in (("instrument", min(TUNE_IN_DROP, (b - a) / 2)), ("singer", (b - a) / 2)):
            bars = _union([(p[0], p[1]) for _, plays, _ in here[kind] for p in plays], a, b)
            if here[kind] and bars >= least - 1e-6:
                said.update(kind=kind, bars=bars, of=here[kind][0][2], tracks=[(track, plays) for track, plays, _ in here[kind]])
                break
        out.append(said)
    return out


def tune_bars(leads: list[dict]) -> float:
    """The bars of all the drops together in which the tune is there."""
    return sum(x["bars"] for x in leads)


def strongest(leads: list[dict]) -> dict | None:
    """The drop to show: one an instrument leads before one the singer does, then the one with the most bars of the tune."""
    led = [x for x in leads if x["kind"]]
    return max(led, key=lambda x: (x["kind"] == "instrument", x["bars"])) if led else None


def clip_window(best: dict) -> tuple[float, float]:
    """The remix bars of that drop that are heard: eight from where the tune starts, never under four."""
    start = min(p[0] for _, plays in best["tracks"] for p in plays)
    end = min(start + MELODY_BARS, best["to"])
    return float(max(best["from"], min(start, end - SHOWN_BARS))), float(end)


def hook_spans(material, best: dict) -> list[tuple[float, float]]:
    """The song bars of the hook that the drop is compared with: the place of the hook that the drop plays (else the first
    listed), a whole line of it and never under four bars."""
    places, tune = _places(material), _hook_tunes(material).get(best["of"])
    listed = places["chop"] if best["kind"] == "singer" or best["of"] == "sung" else places["instrument"]
    listed = listed or places["instrument"] or places["chop"]
    source = best["tracks"][0][1][0][2]                       # the song bar of the first piece; none for new notes
    if source is None:
        source = float(tune.from_)
    a, b = next(((a, b) for a, b in listed if a - 1e-6 <= source < b - 1e-6), listed[0])
    return [(a, a + max(b - a, SHOWN_BARS))]


def hook_tune(material, best: dict, span: tuple[float, float]):
    """The notes of the hook in ``span``: the tune read there; where the listed place has none, the notes read from the piece
    of the singer itself (``material.loop_notes``)."""
    a, b = span
    hooks = _hook_tunes(material)
    tune = hooks.get(best["of"]) or next(iter(hooks.values()), None)
    if (tune is None or not _union(_read(tune), a, b)) and hasattr(material, "loop_notes"):
        notes = material.loop_notes([a, b]).get("notes")
        if isinstance(notes, list) and notes:
            return SimpleNamespace(part="voice", from_=a, bars=b - a, notes=notes)
    return tune


def _who(track: dict) -> str:
    return _instrument(track) if "sound" in track else "the song's own recording"


def drop_melody(score: dict, material, move: float = 0) -> str:
    """Who has the tune in each drop, in the owner's words; a drop without it is named as such. "" without a drop."""
    leads, said = drop_leads(score, material, move), []
    for x in leads:
        who = " and ".join(dict.fromkeys(_who(track) for track, _ in x["tracks"]))
        said.append(f"Drop {x['drop']}: {who} plays the tune." if x["kind"] == "instrument" else
                    f"Drop {x['drop']}: the singer's own hook carries the tune." if x["kind"] else f"No melody in drop {x['drop']}.")
    kinds = {x["kind"] for x in leads} - {None}
    return " ".join(said + (["No instrument plays the tune anywhere."] if kinds == {"singer"} else []))


def piece_notes(rows: list, tune, plays: list, first: float, last: float) -> list[tuple[float, float, float]]:
    """The song's notes that sound in remix bars ``first`` to ``last`` of the looped or recorded plays, as ``song_notes``."""
    out = []
    for lo, hi, song, stretch, pitch in plays:
        a, b = max(lo, first), min(hi, last)
        if b <= a or song is None:
            continue
        s0 = song + (a - lo) / stretch
        out += [(a - first + x * stretch, n * stretch, p + pitch) for x, n, p in song_notes(rows, tune, [(s0, s0 + (b - a) / stretch)])]
    return sorted(out)


# --------------------------------------------------------------------------- the delivery
def _clip_of(x: np.ndarray, rate: int) -> np.ndarray:
    """A piece for listening: at one level so that before and after compare, its ends faded."""
    x = np.asarray(x, np.float32) * 10 ** ((CLIP_DBFS - _db(x)) / 20)
    peak = float(np.abs(x).max(initial=0))
    x = x * min(1.0, 10 ** (PEAK_DBFS / 20) / (peak + 1e-9))
    n = min(int(FADE_S * rate), len(x) // 2)
    ramp = np.linspace(0, 1, n, dtype=np.float32)
    x[:n] *= ramp
    x[len(x) - n:] *= ramp[::-1]
    return x


def _mp3(x: np.ndarray, rate: int, path: Path, kbps: int = 192) -> None:
    wav = path.with_suffix(".wav")
    audio_io.save_wav(wav, np.repeat(x[:, None], 2, axis=1) if x.ndim == 1 else x, rate)
    audio_io.encode_mp3(wav, path, f"{kbps}k")
    wav.unlink()


def _instrument(track: dict) -> str:
    """What plays, in the owner's words: a real instrument's name, else only that it is a new one."""
    family, _, what = str(track.get("sound", "")).partition(".")
    if family not in REAL_FAMILIES:
        return "a new instrument"
    return next((words for start, words in INSTRUMENT_WORDS if f"{family}.{what}".startswith(start)), "a new instrument")


def doubles(score: dict, track: dict, first: float, last: float) -> list[dict]:
    """The instrument tracks that lie under ``track``'s part in remix bars ``first`` to ``last``: heard with it."""
    return [x for x in score.get("tracks") or [] if "sound" in x and any(
        p.get("under") == track.get("part") and p.get("from", first) < last and p.get("to", last) > first for p in x.get("play") or [])]


def _plain_melody(recorded: bool, tune, track: dict, singers_too: bool) -> str:
    """Which melody the page shows, in the owner's words, for a remix without a drop."""
    if recorded:
        said = "The melody is the song's own recording."
    else:
        line = "the line the singer sings" if tune.part in VOICE_PARTS else "the returning line of the song"
        said = f"The melody is {line}, played in the remix on {_instrument(track)}."
    return " ".join(x for x in (said, "The singer's melody is there as notes too." if singers_too else "") if x)


def _sides(recorded: bool, part: str, track: dict, doubled: list = ()) -> tuple[str, str]:
    """What plays in the melody before and after. ``doubled``: the instruments playing along with a recorded lead."""
    before = "The singer, as in the original." if part == "voice" else "The song's own instrument, as in the original."
    by = _instrument(track)
    along = " and ".join(dict.fromkeys(_instrument(x) for x in doubled))
    after = (f"The same recording{f' with {along} playing along' if along else ''}, as the remix plays it." if recorded else
             f"{by[0].upper()}{by[1:]} playing {'the sung line' if part == 'voice' else 'the tune'}.")
    return before, after


def _joined(pieces: list[np.ndarray], rate: int) -> np.ndarray:
    """Pieces end to end, each end faded so that a join cannot click."""
    n, out = int(FADE_S * rate), []
    for x in pieces:
        x = np.array(x, np.float32)
        edge = min(n, len(x) // 2)
        ramp = np.linspace(0, 1, edge, dtype=np.float32)
        x[:edge] *= ramp
        x[len(x) - edge:] *= ramp[::-1]
        out.append(x)
    return np.concatenate(out) if out else np.zeros(0, np.float32)


def _alike(a: np.ndarray, b: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Two pieces for listening at one level: where a peak holds one back, the other comes down to it."""
    one, two = _clip_of(a, rate), _clip_of(b, rate)
    level = min(_db(one), _db(two))
    return one * 10 ** ((level - _db(one)) / 20), two * 10 ** ((level - _db(two)) / 20)


def _song_folder(run: Path, given) -> Path:
    record = _json(run / "run.json") if (run / "run.json").is_file() else {}
    folder = given or record.get("folder")
    if not folder:
        raise Refused("the run does not say where its song folder is: give it as the second argument")
    if record.get("song") and Path(folder).name != record["song"]:
        raise Refused(f"this run was made from the song folder named {record['song']!r}, not from {Path(folder).name!r}")
    return Path(folder)


def _follow(folder: Path, score: dict, material, studio, whole_s: float, bar_s: float, number: int | None, key_tempo: str,
            served: bool) -> str:
    """The extended mix, after the page has gone out: "ready", or "failed: why". Whatever happens here the delivery stands.
    ``served``: the page is rewritten to say which of the two it was; a page that is a file is left as it was handed over."""
    from . import render_versions

    rate, said = material.rate, "failed: stopped before it was made"
    try:
        mix = studio.longer(score, material)
        wanted = whole_s + (render_versions.extended(score)["bars"] - score["bars"]) * bar_s
        if abs(len(mix) / rate - wanted) > LENGTH_S:
            said = f"failed: it is {len(mix) / rate:.1f} s long, {wanted:.1f} s expected"
        elif _db(mix) < -55:
            said = "failed: it is silent"
        elif (at := clicks(mix, rate)) is not None:
            said = f"failed: a click at {at:.2f} s"
        else:
            _mp3(mix, rate, folder / "7_extended.new.mp3")
            (folder / "7_extended.new.mp3").replace(folder / "7_extended.mp3")
            owner_page.make_extended(folder / owner_page.long_name(number), number=number, sound=mix, rate=rate)
            with (folder / "5_key_and_tempo.txt").open("a", encoding="utf-8") as listed:
                listed.write(f"7_extended.mp3  {_clock(len(mix) / rate)}  {key_tempo}\n")
            said = "ready"
    except Exception as exc:  # noqa: BLE001 - no memory, a render that fails: the remix stays delivered
        logging.getLogger(__name__).warning("the extended mix failed", exc_info=True)
        said = f"failed: {exc}"
    finally:
        if served:
            owner_page.set_extended(folder / "page.html", "ready" if said == "ready" else "failed", number)
        record = json.loads((folder / "delivery.json").read_text(encoding="utf-8"))
        (folder / "delivery.json").write_text(json.dumps(record | {"extended": said}, indent=1), encoding="utf-8")
    return said


def make(run: str | Path, song_folder: str | Path | None = None, *, studio: Studio | None = None, number: int | None = None,
         ready=None, served: bool = False) -> dict:
    """``{"ok", "folder", "why", "checks", "extended"}``; see the module. ``checks``: ``{"name", "ok", "text"}``. ``number``: the
    owner's own number of the song, for the page's heading. ``ready``: called with the folder as soon as it holds the page,
    the remix, the instrumental, the melody and the key, to be handed over; the extended mix is made after that, and
    ``"extended"`` says how it went: "ready" or "failed: why" (the delivery stands either way). ``served``: the app serves the
    page from the folder, so it has the extended mix's button and is rewritten; else it is a file, which says only what stays
    true and is never changed."""
    import soundfile as sf

    run = Path(run)
    folder, refused = run / "delivery", run / "delivery_refused.json"
    checks: list[dict] = []

    def check(name: str, ok, text: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "text": text})

    def stop(why: list[str]) -> dict:
        refused.write_text(json.dumps({"why": why, "checks": checks}, indent=1), encoding="utf-8")
        return {"ok": False, "folder": None, "why": why, "checks": checks}

    try:
        if listen_page._inside_git(folder):
            raise Refused(f"{run} lies inside a Git work tree: a delivery holds song audio")
        if not ((run / "best_score.json").is_file() and (run / "remix.flac").is_file()):
            raise Refused(f"no finished remix in {run}: best_score.json and remix.flac are needed")
        studio = studio or Studio()
        score = _json(run / "best_score.json")
        song_folder = _song_folder(run, song_folder)
        material = studio.load(song_folder)
        window = _window(score, material, studio)
        move = studio.transposition(material.key, score.get("key"))
        leads = drop_leads(score, material, move)
        best = strongest(leads)
        if leads:
            bars = tune_bars(leads)
            check("tune in the drops", bars >= TUNE_BARS - 1e-6, drop_melody(score, material, move) +
                  f" The tune is in the drops for {bars:g} bars (at least {TUNE_BARS} are asked).")
            if not checks[-1]["ok"]:
                return stop([f"{checks[-1]['name']}: {checks[-1]['text']}"])
        try:
            name, tune, new_track, play = _melody(score, material)
        except Refused:
            if not best:
                raise
            new_track, plays = best["tracks"][0]                  # no new instrument anywhere: what leads the drop is it
            lo, hi, song_a, stretch, _ = plays[0]
            name, tune = best["of"], _hook_tunes(material)[best["of"]]
            play = {"take": [song_a, song_a + (hi - lo) / stretch], "at": lo, "stretch": stretch}
    except Refused as exc:
        return stop([str(exc)])

    rate, bpm = material.rate, float(score["bpm"])
    handed = handed_on(run) if sf.info(run / "remix.flac").samplerate == rate else None
    whole = _Whole(studio, score, material, handed)
    recorded = "take" in play                                # the melody is the song's own recording, not a new instrument
    taken = [float(v) for v in play["take"]] if recorded else [float(tune.from_), float(tune.from_) + max(float(tune.bars), 1.0)]
    bar_s, long = 240.0 / bpm, (taken[1] - taken[0]) * float(play.get("stretch", 1)) if recorded else max(float(tune.bars), 1.0)
    chorus = whole.stretch(window["from"], window["to"])
    first = float(play["at"] if recorded else play["from"])
    last = min(first + long, float(score["bars"] + 1 if recorded else play["to"]))
    alone = whole.stretch(first, last)

    # ---- what is shown
    before = {group: _before(material, group, window["a"], window["b"]) for group in PARTS}
    after = {group: _sum(chorus, score, studio, group) for group in PARTS}
    voice = after["voice"]
    part = "melody" if recorded or tune.part not in VOICE_PARTS else "voice"
    tune_after = _mono(alone.tracks[new_track["name"]])
    # the melody as he hears it: eight bars of the same music before and after
    m_first, m_last = melody_window(score, new_track)
    along = doubles(score, new_track, m_first, m_last) if recorded else []
    stretch = whole.stretch(m_first, m_last).tracks
    heard_after = np.sum([_mono(stretch[x["name"]]) for x in (new_track, *along)], axis=0, dtype=np.float32)
    heard_before = _joined([_before(material, part, a, b) for a, b in song_spans(new_track, None if recorded else tune, m_first, m_last)], rate)
    if best:                                                 # with drops: the hook in the song against the strongest drop
        m_first, m_last = clip_window(best)
        along, spans = [], hook_spans(material, best)
        stretch = whole.stretch(m_first, m_last).tracks
        heard_after = np.sum([_mono(stretch[track["name"]]) for track, _ in best["tracks"]], axis=0, dtype=np.float32)
        heard_before = _joined([_before(material, "voice" if best["of"] == "sung" else "melody", a, b) for a, b in spans], rate)
    # the singer over the new beat: a verse line and the chorus where the remix has both
    pieces, singer_words = singer_pieces(score, material, studio)
    sung_over, lags = [], []
    for a, b in pieces:
        got = whole.stretch(a, b)
        v, d = _sum(got, score, studio, "voice"), _sum(got, score, studio, "drums")
        if v is None or d is None or _db(v) <= -55 or _db(d) <= -55:
            continue
        sung_over.append(v + d)
        take = next(t for t in _voice_takes(score) if t["at"] <= a + 1e-6 and b <= t["end"] + 1e-6)
        song_a = take["a"] + (a - take["at"]) / take["s"]
        lags.append(placing(v, {"a": song_a, "b": song_a + (b - a) / take["s"], "from": a, "to": b, "stretch": take["s"]}, score, material))

    # ---- the checks
    off = beat_offsets(score, material)
    late = float(np.median(off)) if len(off) else None
    placed = None if voice is None else placing(voice, window, score, material)
    if placed is not None:                                   # the farthest of all the pieces of the singer that are shown
        placed = max([placed, *(x for x in lags if x is not None)], key=abs)
    check("beat", late is not None and len(off) >= BEAT_HITS and abs(late) <= BEAT_MS and placed is not None and abs(placed) <= BEAT_MS,
          ("too few of the song's drum hits to prove it" if len(off) < BEAT_HITS else f"the song's own kicks lie {late:+.1f} ms from the new beat "
           f"({len(off)} hits)") + ("; the rendered singer could not be compared with the take" if placed is None else
                                   f"; the rendered singer lies {placed:+.1f} ms from its take") + f" (at most {BEAT_MS:g} ms)")
    clock = studio.clock(bpm, rate)
    notes = [] if recorded else studio.notes_of(new_track, studio.sounds().get(new_track["sound"]), score, material, clock)
    if recorded:
        check("notes", True, "the melody is the song's or the singer's own recording: there are no new notes to check")
    else:
        card = studio.sounds().get(new_track["sound"])
        right, heard, written = notes_heard(tune_after, rate, notes, clock.frame(first), studio.pitch_track, bool(card and card.struck))
        check("notes", notes_pass(right, heard, written), f"the new instrument ({new_track['sound']}): " + (
            f"{right} of {heard} notes heard as written, {written} written alone" if heard * 2 >= written else
            f"not known: only {heard} of the {written} notes that stand alone could be read"))

    # ---- the singer's key: a take is moved only by its own ``pitch``; the song's tune on a new instrument follows the score's key
    takes = _voice_takes(score)
    moves = sorted({t["pitch"] for t in takes}, key=abs)
    far = [t["pitch"] for t in takes if abs(t["pitch"]) > SINGER_MOST and not t["why"]]
    if takes:
        check("singer moved", not far, f"the singer was moved by {', '.join(f'{p:+g}' for p in moves)} semitones" + (
            f": more than {SINGER_MOST} and the score gives no reason" if far else ""))
    shift = move
    tune_played = any("tune" in p for t in score.get("tracks") or [] if "sound" in t for p in t.get("play") or [])
    if takes and tune_played:
        apart = max(((shift - p + 6) % 12 - 6 for p in moves), key=abs)
        check("singer's key", not apart, "the singer and the song's tune on the new instruments are in one key" if not apart else
              f"the new instruments play the song's tune {abs(apart):g} semitones from where the singer sings it")
    maqam = getattr(material, "maqam", None)
    written_key = None if maqam else notes_in_key(score, material, studio, moves[0] if moves else 0)
    if written_key:
        share, count = written_key
        check("notes in key", share >= NOTES_IN_KEY, f"{share:.0%} of the time of the {count} new notes lies in the song's key" + (
            f" moved {moves[0]:+g} with the singer" if moves and moves[0] else "") + f" (at least {NOTES_IN_KEY:.0%})")
    if any("take" in p for t in score.get("tracks") or [] for p in t.get("play") or []):
        off_by = float(score.get("cents", 0)) - float(getattr(material, "cents", 0))
        check("tuning", abs(off_by) <= TUNING_CENTS, f"the new notes are tuned {off_by:+.0f} cents from where the song is (at most {TUNING_CENTS})")
    original = _mono(material.song.read("mix", 0, len(material.song.audio["mix"])))
    remix, remix_rate = sf.read(run / "remix.flac", dtype="float32", always_2d=True)
    keys = {}
    for which, x, x_rate, claimed_key, claimed_bpm in (("original", original, rate, material.key, float(material.bpm)),
                                                       ("remix", _mono(remix), remix_rate, score.get("key"), bpm)):
        found, tempo = estimate_key(x, x_rate), studio.tempo(x, x_rate)
        keys[which] = {"key_heard": found.get("key"), "key_claimed": claimed_key, "tempo_heard": round(tempo, 2), "tempo_claimed": claimed_bpm}
        if maqam:
            check(f"key of the {which}", True, f"the song is in a maqam ({maqam['name']}): its key is not checked in twelve notes")
        else:
            same = bool(claimed_key) and same_key(found, claimed_key, studio.signature)
            # the reader alone against the notes: a fifth heard where overtones are strong is not a moved remix
            unsure = (not same and which == "remix" and fifth_off(found, claimed_key, studio.signature)
                      and all(c["ok"] for c in checks if c["name"] in ("notes in key", "tuning", "singer's key")))
            keys[which]["unsure"] = unsure
            check(f"key of the {which}", same or unsure, ("unsure: " if unsure else "") + f"heard {found.get('key')}, claimed {claimed_key}" + (
                ", its second reading; the notes we wrote are in the key" if unsure else ""))
        check(f"tempo of the {which}", same_tempo(tempo, claimed_bpm), f"heard {tempo:.1f} BPM, claimed {claimed_bpm:g}")

    # the reader's first choice is another key than the one written: passed or not, the page says so (the lead, 2 January)
    doubts = [f"{words} is not sure: {heard} or {claimed}." for which, words in
              (("original", "Our key reading of the song before"), ("remix", "Our key reading"))
              if not maqam and (heard := keys[which]["key_heard"]) and (claimed := keys[which]["key_claimed"])
              and studio.signature(heard) != studio.signature(claimed)]

    # a machine without Surge XT makes the remix with the older sounds: never in silence
    missing = sorted(s.name for s in studio.sounds().values() if getattr(s, "needs", "") == "surge" and not s.ready())
    cheaper = ("SURGE XT IS NOT INSTALLED on the machine that made this remix: the newer leads, plucks, chords, strings, bell and "
               "pad could not be used, so it sounds cheaper than it should.") if missing else ""
    if missing:
        allowed = os.environ.get("DJAI_WITHOUT_SURGE") == "1"
        check("synthesizer", allowed, cheaper + (" Let through by DJAI_WITHOUT_SURGE=1." if allowed else
              " Install it (bash tools/ops/setup_surge.sh) and make the remix again, or set DJAI_WITHOUT_SURGE=1 to deliver it as it is."))

    if any(not c["ok"] for c in checks):                     # the versions take several renders: not for a remix already refused
        return stop([f"{c['name']}: {c['text']}" for c in checks if not c["ok"]])
    if best:
        tune = hook_tune(material, best, spans[0])           # the notes shown and written are the hook's
    midis = {"4_melody": _melody_midi(tune, material, studio), "4_new_parts": _new_parts_midi(score, material, studio)}
    struck = {"4_melody": (float(material.bpm), len(studio.tune_rows(tune))),
              "4_new_parts": (bpm, sum(len(studio.notes_of(t, studio.sounds().get(t["sound"]), score, material, clock)) for t in score["tracks"] if "sound" in t))}
    back = {name: read_midi(data) for name, data in midis.items()}
    check("midi", all(abs(back[n][0] - struck[n][0]) < 0.01 and back[n][1] == struck[n][1] for n in midis),
          "the MIDI files read back: " + ", ".join(f"{n} {back[n][1]} notes at {back[n][0]:.1f} BPM (written {struck[n][1]} at {struck[n][0]:.1f})" for n in midis))
    have = {"report": handed, "mix": np.asarray(remix, np.float32)} if handed else {
        "report": whole.rendered.report, "mix": whole.rendered.mix}    # this score's whole mix: not made twice
    made_of = studio.versions(score, material, **have)
    versions_, wanted = _versions(made_of, bar_s, np.asarray(remix, np.float32))
    wrong = [f"{n} is {len(x) / rate:.1f} s long, {wanted[n]:.1f} s expected" for n, x in versions_.items() if abs(len(x) / rate - wanted[n]) > LENGTH_S]
    wrong += [f"{n} is silent" for n, x in versions_.items() if _db(x) < -55]
    check("versions", not wrong, "; ".join(wrong) if wrong else ", ".join(f"{n[2:].replace('_', ' ')} {_clock(len(x) / rate)}" for n, x in versions_.items())
          + ": lengths as written, none silent")
    files: dict[str, np.ndarray] = {"1_remix": np.asarray(remix, np.float32)}
    over_beat = bool(sung_over) and len(sung_over) == len(pieces)
    if over_beat:
        files["2_singer_over_new_beat"] = _clip_of(_joined(sung_over, rate), rate)
    else:
        check("singer over the beat", False, "the singer is never heard over the new drums in this remix")
    files["3_melody_before"], files["3_melody_after"] = _alike(heard_before, heard_after, rate)
    rows = []
    for group, label in PARTS.items():
        files[f"6_{group}_before"] = _clip_of(before[group], rate) if _db(before[group]) > -55 else before[group]
        there = after[group] is not None and _db(after[group]) > -55
        if there:
            files[f"6_{group}_after"] = _clip_of(after[group], rate)
        rows.append((label, f"6_{group}_before", f"6_{group}_after" if there else None))
    # judged at the level each has in the remix: turning a quiet part up alone makes a pluck's attack look like a click
    made = {"1_remix": files["1_remix"], "3_melody_after": heard_after, **{f"6_{g}_after": x for g, x in after.items() if x is not None}, **versions_}
    if over_beat:
        made["2_singer_over_new_beat"] = _joined(sung_over, rate)
    theirs = {"3_melody_before": heard_before, **{f"6_{g}_before": x for g, x in before.items()}}
    ours, own = ([f"{stem} at {at:.2f} s" for stem, x in group.items() if (at := clicks(x, remix_rate if stem == "1_remix" else rate)) is not None]
                 for group in (made, theirs))
    check("clicks", not ours, ("a click in " + ", ".join(ours) if ours else "no click in anything we made")
          + (f"; the song's own sound has one in {', '.join(own)} (left as it is)" if own else ""))

    if bad := [f"{c['name']}: {c['text']}" for c in checks if not c["ok"]]:
        return stop(bad)

    # ---- written whole beside, then moved into place: never half a delivery
    work = run / "delivery.new"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    files.update(versions_)
    with ThreadPoolExecutor(os.cpu_count() or 1) as pool:        # the encoder is a program of its own for each file
        list(pool.map(lambda kv: _mp3(kv[1], remix_rate if kv[0] == "1_remix" else rate, work / f"{kv[0]}.mp3",
                                      320 if kv[0] == "1_remix" else 192), files.items()))
    for name_, data in midis.items():
        (work / f"{name_}.mid").write_bytes(data)
    said = [f"{title}: key {keys[w]['key_heard']} (claimed {keys[w]['key_claimed']}{', unsure: the claimed key is the second reading' if keys[w].get('unsure') else ''}), "
            f"tempo {keys[w]['tempo_heard']:.1f} BPM (claimed {keys[w]['tempo_claimed']:g})"
            for w, title in (("original", "The song before"), ("remix", "The remix"))]
    if best:
        sung_hook = best["of"] == "sung"
        who = " and ".join(dict.fromkeys(_who(track) for track, _ in best["tracks"]))
        there = (f"{who} playing the tune" if best["kind"] == "instrument" and who != "the song's own recording" else
                 "the song's own recording, as the remix plays it" if best["kind"] == "instrument" else
                 "the singer's own hook, as the remix plays it")
        sides = (("The singer's hook" if sung_hook else "The hook on the song's own instrument") + ", as in the original.",
                 f"In drop {best['drop']}: {there}.")
        hook_line = "the hook the singer sings" if sung_hook else "the returning line of the song"
        page_line = " ".join([f"The melody is {hook_line}.", drop_melody(score, material, move)])
        shown = [f"Melody shown: {hook_line}. After, in drop {best['drop']} of the remix: {there}.", drop_melody(score, material, move)]
    elif recorded:
        shown = ["Melody shown: the song's own recording of its instrument, as the remix plays it. No new instrument plays the tune."]
    else:
        line = "the line the singer sings" if tune.part in VOICE_PARTS else "the instrument's own figure"
        shown = [f"Melody shown: {line}, played in the remix by {new_track['sound'].split('.')[-1].replace('_', ' ')}."]
    sung = next((material.tunes[k] for k in ("sung", "hook", "verse") if k in material.tunes and material.tunes[k].part in VOICE_PARTS), None)
    # one line can be listed under two names (the sung line as "hook" and "sung", a figure as "hook" and "riff"): judged by its notes
    asked = {p.get("tune") for t in score.get("tracks") or [] if "sound" in t for p in t.get("play") or []}
    unplayed = lambda t: all(t["notes"] != material.tunes[n]["notes"] for n in asked if n in material.tunes)    # noqa: E731
    if tune.part not in VOICE_PARTS and sung is not None:
        (work / "4_singer_line.mid").write_bytes(_melody_midi(sung, material, studio))
        shown.append("The line the singer sings is in 4_singer_line.mid" + ("; no new instrument plays it." if unplayed(sung) else "."))
    hook = material.tunes.get("hook")
    if not recorded and hook is not None and unplayed(hook) and (hook.part not in VOICE_PARTS or tune.part in VOICE_PARTS):
        shown.append(f"No new instrument plays the {'sung ' if hook.part in VOICE_PARTS else 'song' + chr(39) + 's '}hook in this remix.")
    shown.append("The singer was not moved." if not any(moves) else f"The singer was moved by {', '.join(f'{p:+g}' for p in moves)} semitones.")
    if shift and tune_played:
        shown.append(f"The new instruments play the song's tune moved by {shift:+d} semitones.")
    if all(t.part in VOICE_PARTS for t in material.tunes.values()):
        shown.append("No instrument figure that returns was read in this song.")
    if "7_a_cappella" not in versions_:
        shown.append("No track of the remix is the singer's: there is no instrumental or a cappella.")
    if cheaper:
        shown.append("WARNING: " + cheaper)
    said += doubts
    before_is, after_is = f"{material.key}  {float(material.bpm):g} BPM", f"{score.get('key')}  {bpm:g} BPM"
    listed = [f"{stem}.mp3  {_clock(len(x) / (remix_rate if stem == '1_remix' else rate))}  {before_is if stem.endswith('_before') else after_is}"
              for stem, x in sorted(files.items())]
    listed += [f"{stem}.mid  {after_is if stem in ('4_new_parts', '4_melody_remix') else before_is}"
               for stem in sorted({m.stem for m in work.glob("*.mid")} | {"4_melody_remix"})]    # that one is written just below
    # the melody's notes over the eight bars heard: the song's as read, the remix's as written (a recording's are the song's)
    song_side = song_spans(new_track, None if recorded else tune, m_first, m_last)
    long_of = sum(b - a for a, b in song_side) or 1.0
    scale = (m_last - m_first) / long_of
    original_notes = [(x * scale, n * scale, p) for x, n, p in song_notes(studio.tune_rows(tune), tune, song_side)]
    remix_bar = 240.0 / bpm
    if recorded:
        moved = float(play.get("pitch", 0))
        remix_notes = [(x, n, p + moved) for x, n, p in original_notes]
    else:
        remix_notes = [((n.start - clock.frame(m_first)) / rate / remix_bar, n.length / remix_bar, n.pitch) for n in notes
                       if clock.frame(m_first) <= n.start < clock.frame(m_last)]
    roll_bars = int(round(m_last - m_first))
    if best:
        a, b = spans[0]                                     # the hook's notes only where the hook is, not in what follows it
        there = [(max(lo, a) - a, min(hi, b) - a, max(lo, a), 1.0, 0.0) for lo, hi in _read(tune) if lo < b and hi > a]
        original_notes = piece_notes(studio.tune_rows(tune), tune, there, 0, b - a)
        remix_notes = []
        for track, plays in best["tracks"]:
            if "sound" in track and not str(track["sound"]).startswith("chop."):
                remix_notes += [((n.start - clock.frame(m_first)) / rate / remix_bar, n.length / remix_bar, n.pitch)
                                for n in studio.notes_of(track, studio.sounds().get(track["sound"]), score, material, clock)
                                if clock.frame(m_first) <= n.start < clock.frame(m_last)]
            else:
                remix_notes += piece_notes(studio.tune_rows(tune), tune, plays, m_first, m_last)
        remix_notes.sort()
        roll_bars = {"before": int(np.ceil(sum(b - a for a, b in spans))), "after": int(np.ceil(m_last - m_first))}
    rolls = {"before": original_notes, "after": remix_notes}
    (work / "4_melody_remix.mid").write_bytes(midi_file([("the melody in the remix", 0, [(x * 4, n * 4, p, 0.8) for x, n, p in remix_notes])],
                                                        bpm, score.get("key"), studio.signature))
    (work / "5_key_and_tempo.txt").write_text("\n".join([*said, "Key and tempo were read from the two recordings themselves.", *shown, "",
                                                         "Files (length, key, tempo):", *listed, ""]), encoding="utf-8")

    kept = words_kept(score, material)
    read = {c["name"] for c in checks if c["ok"]}
    measured = {name for name, there in (
        ("singer", "beat" in read), ("clicks", "clicks" in read), ("tempo", {"tempo of the original", "tempo of the remix"} <= read),
        ("key", not maqam and not doubts and not keys["remix"].get("unsure") and {"key of the original", "key of the remix"} <= read)) if there}
    midi_links = {"before": midis["4_melody"], "after": (work / "4_melody_remix.mid").read_bytes()}
    if (work / "4_singer_line.mid").is_file():
        midi_links["singer"] = (work / "4_singer_line.mid").read_bytes()
    if not best:
        sides, page_line = _sides(recorded, part, new_track, along), _plain_melody(recorded, tune, new_track, "singer" in midi_links)
    elif "singer" in midi_links:
        page_line += " The singer's melody is there as notes too."
    instrumental = files.get("7_instrumental")
    page = owner_page.make(work / "page.html", number=number, rate=rate, midis=midi_links,
                           rolls=rolls, bars=roll_bars,
                           sounds={"remix": files["1_remix"] if remix_rate == rate else soxr.resample(files["1_remix"], remix_rate, rate),
                                   "singer": files.get("2_singer_over_new_beat"), "before": files["3_melody_before"],
                                   "after": files["3_melody_after"], "instrumental": instrumental},
                           keys={"original": (keys["original"]["key_claimed"], float(material.bpm), False),
                                 "remix": (keys["remix"]["key_claimed"], bpm, bool(keys["remix"].get("unsure")))},
                           melody=page_line, places=places(score), singer_words=singer_words, sides=sides,
                           words_kept=kept, measured=measured, served=served, key_doubt=" ".join(doubts))
    if instrumental is not None:
        page["instrumental"] = owner_page.make_instrumental(work / "page_instrumental.html", number=number, sound=instrumental, rate=rate)
    (work / "delivery.json").write_text(json.dumps({"song": str(material.song.no), "melody": name, "chorus": window, "keys": keys, "checks": checks, "page": page,
                                            "singer_bars": pieces, "melody_bars": [m_first, m_last], "words_kept": kept,
                                            "render_handed_on": handed is not None, "extended": "being made"}, indent=1),
                                        encoding="utf-8")
    shutil.rmtree(folder, ignore_errors=True)
    work.replace(folder)
    refused.unlink(missing_ok=True)
    if ready:
        ready(folder)
    extended = _follow(folder, score, material, studio, len(remix) / remix_rate, bar_s, number, after_is, served)
    return {"ok": True, "folder": folder, "why": [], "checks": checks, "extended": extended, "bar_s": bar_s}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.delivery")
    ap.add_argument("run", help="a finished run of the producer")
    ap.add_argument("song", nargs="?", help="the song's booth folder, when the run does not say")
    ap.add_argument("--number", type=int, help="the owner's number of the song, for the page's heading")
    ap.add_argument("--served", action="store_true", help="the app serves the page: it gets the extended mix's button")
    args = ap.parse_args(argv)
    handed = lambda folder: print(f"page ready to hand over: {folder / 'page.html'}", flush=True)    # noqa: E731
    got = make(args.run, args.song, number=args.number, ready=handed, served=args.served)
    for c in got["checks"]:
        print(f"{'ok    ' if c['ok'] else 'FAILED'} {c['name']}: {c['text']}")
    print(f"written: {got['folder']} (extended mix {got['extended']})" if got["ok"] else "nothing written: " + "; ".join(got["why"]))
    return 0 if got["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
