"""The builder behind the loop: ``groove_build`` with the repairs it can really do (DJAI-660).

A repair is an action of ``groove_build.Rebuilder`` (``decide.DOES``), built again from the first build's song at its tempo (``remade``), so that
nothing but the repair changes. ``own_opening`` asks the loop stage for the song's own first eight bars, run into bar 9 without a join: the song
from its first bar, at its one tempo.

Limits: what the builder cannot do is not offered: bars off the grid are mended by the build itself (``bar_mend``) and there is no second
way but to lay named bars again from the untouched song (``lay_bars``) or all of it from a named bar on (``new_phase``); the tempo map, the section names, the key and the hand-over bar are not repairs either. Every one of these is a need when he names it.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..groove_types import Song
from .. import audio_io, decide, groove_build, groove_deck, intro_state, lay_bars, new_phase, remade, song_repair

NAME_LONG = 120
LEVEL_LINES = ("intro_level", "intro_bass")
OWN = {"tier": "o", "segments": [[0, 8, "lead"]], "entry_bar": 8, "melody": True, "chosen": True, "beat": "none"}
OWN_SAYS = "give up on a made intro: the song keeps its own first bars, unchanged"


def with_origin(report: dict, work: Path, source: Path | None = None, stems: Path | None = None, beats: list | None = None,
                structure: Path | None = None) -> dict:
    """``report`` with ``can`` (the repairs its build left open), ``beats`` and ``origin``: the untouched song and its drums. ``source`` and ``stems`` default to
    what the build noted in ``work``; ``origin`` is None when the song is not there. ``structure``: the song's folder of ``structure.prepare``, for its sung lines."""
    try:
        meta = intro_state.load(work)
    except (OSError, ValueError):
        meta = {}
    source, stems = Path(source or meta.get("source") or ""), Path(stems or meta.get("stems") or "")
    beats = beats or meta.get("beats")
    drums, voice = (next((p for p in (stems / f"{part}{x}" for x in (".wav", ".flac", ".mp3")) if p.is_file()), None) for part in ("drums", "vocals"))
    origin = {"source": str(source), "drums": str(drums) if drums else None, "vocals": str(voice) if voice else None, "first_beat_s": float(beats[0][0]) if beats and len(beats[0]) else 0.0,
              "structure": str(structure) if structure else None}
    return {**report, "can": [*(meta.get("can") or []), *(meta.get("repairs") or [])], "beats": beats, "intro_from": meta.get("intro_bars"), "origin": origin if source.is_file() else None}


class Builder:
    """One song and its stems. Every build goes to its own folder under ``out``. No audio leaves the machine."""

    def __init__(self, source: Path, stems: Path, out: Path, *, sections: bool = True, structure: Path | None = None, four_parts: bool = False):
        self.source, self.stems, self.out, self.sections = Path(source), Path(stems), Path(out), sections
        self.structure, self.four_parts = structure, four_parts   # ``four_parts``: the folder has no played files, and the build is told so
        self.beats = None                                         # of the first build, so that a repair keeps the grid
        self.remade = self.out / "remade"                         # the first build's song at its tempo: repairs start from its samples

    def close(self) -> None:
        """The round is over: the kept song goes (hundreds of MB). A round that waits for an answer keeps it."""
        remade.drop(self.remade)

    def song(self, actions: list[str]) -> Song | None:
        """The kept song at its tempo, counted as these orders count it; None when it is not kept any more."""
        kept = remade.load(self.remade)
        for action in actions if kept is not None else ():
            if (beats := song_repair.count_beats(action)) is not None:
                kept = song_repair.move_count(kept, beats)
            elif action in song_repair.TEMPO:
                kept = song_repair.recount(kept, song_repair.TEMPO[action])
        return kept

    def _run(self, name: str, **more) -> dict:
        if len(name) > NAME_LONG:                                 # a folder's name has its limit
            name = f"build-{hashlib.sha256(name.encode()).hexdigest()[:16]}"
        folder = self.out / name
        done = folder / f"{self.source.stem}_qa.json"
        if done.is_file():                                        # a run that stopped at a question goes on here
            return self._kept(folder, json.loads(done.read_text(encoding="utf-8")))
        report = groove_build.build_song(self.source, self.stems, folder, listen=False, sections=self.sections, deck=True, remade=self.remade, four_parts=self.four_parts, **more)
        return self._kept(folder, report)

    def _kept(self, folder: Path, report: dict) -> dict:
        report = with_origin(report, folder / f"{self.source.stem}_work", self.source, self.stems, self.beats, self.structure)
        self.beats = self.beats or report.pop("beats")
        return report

    def build(self, actions: list[str]) -> dict:
        name = "-".join(["build", *actions])
        if not actions:
            return self._run(name)
        report = self._run(name, replay={"beats": self.beats, "actions": list(actions), "history": []})
        laid = (report.get("one_tempo") or {}).get("laid_bars")
        if laid and (runs := lay_bars.runs_of(actions[-1])):      # what came of the order he just gave
            shift = groove_deck.INTRO_BARS - int(report["entry_bar"])
            report["told"] = "; ".join(f"bars {x['bars'][0] + shift} to {x['bars'][1] + shift}: {'done' if x['done'] else 'not done'}, {x['why']}" for x in laid[-len(runs):])
        if new_phase.bar_of(actions[-1]) is not None:
            came = report["one_tempo"]["new_phases"][-1]
            report["told"] = f"{'done' if came['done'] else 'not done'} (its bars counted without the intro), {came['why']}"
        return report

    def action(self, said: dict, report: dict) -> str:
        """His order as the build takes it. Bars are told by the finished file and laid by the song's own count."""
        if said["repair"] == song_repair.SHIFT:
            return song_repair.shift_name(said["sixteenths"])
        if said["repair"] not in (lay_bars.ORDER, new_phase.ORDER):
            return said["repair"]
        shift = int(report["entry_bar"]) - groove_deck.INTRO_BARS
        if said["repair"] == new_phase.ORDER:
            return new_phase.name(said["bars"][0][0] + shift)
        return lay_bars.name([(a + shift, b + shift) for a, b in said["bars"]])

    def own_opening(self, actions: list[str] = ()) -> dict:
        """``actions``: the repairs so far. What was mended of the song itself, its count and its way out, stays."""
        kept = [a for a in actions if song_repair.of_the_song(a) or lay_bars.runs_of(a) or new_phase.bar_of(a)]
        if not kept:
            return self._run("own_opening", intro=OWN)
        return self._run("-".join(["own_opening", *kept]), intro=OWN, replay={"beats": self.beats, "actions": kept, "history": []})

    def offers(self, report: dict, actions: list[str]) -> dict[str, str]:
        says = {**decide.DOES, **song_repair.DOES, "level_up": decide.DOES["level_up"] + "; the limiter holds its peaks under the ceiling"}
        can = [*(a for a in report.get("can") or [] if a in says), *_counts(report, actions), *_tempos(report, actions), *_exits(report), *_softer(report, actions)]
        failed = {c["name"]: c for c in report.get("checks", []) if c["judged"] and not c["passed"] and not c["advisory"]}
        for check, action in (("clicks", "declick"), ("intro_steady", "even_bars"), ("intro_steady", "opening_four_later")):      # a spike or a swell of the song's own is no fault to mend
            if check not in failed and action in can:
                can.remove(action)
        for line in LEVEL_LINES:                                  # a level step only where a reading asks for it
            if line in failed and failed[line]["value"]:
                can.append("level_up" if failed[line]["value"] < 0 else "level_down")
                break
        if report.get("origin"):                                  # whether it helps is measured when it is done
            can += [lay_bars.ORDER, new_phase.ORDER]
        return {**{a: says[a] for a in dict.fromkeys(can)}, "own_opening": OWN_SAYS}


def _counts(report: dict, actions: list[str]) -> list[str]:
    """The count can be moved while any reading doubts where the 1 is, and once only: a second move would be a guess on a guess."""
    if any(song_repair.count_beats(a) is not None for a in actions):
        return []
    start = next((c for c in report.get("checks", []) if c["name"] == "beat_one"), None)
    one = (report.get("one_tempo") or {}).get("beat_one")
    sure = start is not None and start["judged"] and start["passed"] and one is not None and one["known"] and not one["shift_beats"]
    told = report.get("one_tempo") or {}
    doubted = bool(told.get("count_chosen")) or (told.get("count_place") or {}).get("state") in ("off", "split")
    return [] if sure and not doubted else [*song_repair.COUNT, song_repair.SHIFT]


def _tempos(report: dict, actions: list[str]) -> list[str]:
    """Half or double, once: whether to is his to say, no rule of ours."""
    if any(a in song_repair.TEMPO for a in actions) or not report.get("bpm"):
        return []
    return [a for a, factor in song_repair.TEMPO.items() if song_repair.TEMPO_FROM <= float(report["bpm"]) * factor <= song_repair.TEMPO_TO]


def _softer(report: dict, actions: list[str]) -> list[str]:
    """Less of our own beat after the entry, where the build laid one there, twice at most."""
    runs, entry = ((report.get("groove") or {}).get("beat_under") or {}).get("runs") or [], int(report.get("entry_bar") or 0)
    ours = any(r.get("bars") and set(range(max(r["bars"][0], entry), r["bars"][1] + 1)) - set(r.get("own_drums_bars") or []) for r in runs)
    return [song_repair.LESS_BEAT] if ours and actions.count(song_repair.LESS_BEAT) < 2 else []


def _exits(report: dict) -> list[str]:
    """Another way out, where the voice leaves one open."""
    deck = groove_deck.load(report["deck"]) if report.get("deck") else None
    if deck is None or deck.exit_bar is None:
        return []
    ways = song_repair.ways_out(deck.vocals, audio_io.SAMPLE_RATE, groove_deck.grid_of(deck), groove_deck.INTRO_BARS, len(deck.bar_frames) - 1)
    off = [song_repair.VOICE_OFF] if song_repair.voice_off(deck.vocals, audio_io.SAMPLE_RATE, groove_deck.grid_of(deck), int(deck.exit_bar))[0] is not None else []
    return [*(a for a, step in song_repair.EXIT.items() if song_repair.leave(ways, int(deck.exit_bar), step) is not None), *off]
