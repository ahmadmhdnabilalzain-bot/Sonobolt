"""The builder behind the loop: ``groove_build`` with the repairs it can really do (DJAI-660).

A repair is an action of ``groove_build.Rebuilder`` (``decide.DOES``), built again from the stems with the beats of the first build, so that
nothing but the repair changes. ``own_opening`` asks the loop stage for the song's own first eight bars, run into bar 9 without a join: the song
from its first bar, at its one tempo.

Limits: what the builder cannot do is not offered: bars off the grid are mended by the build itself (``bar_mend``) and there is no second
way; the tempo map, the section names, the key and the hand-over bar are not repairs either. Every one of these is a need when he names it.
"""
from __future__ import annotations

import json
from pathlib import Path

from .. import decide, groove_build, intro_state

LEVEL_LINES = ("intro_level", "intro_bass")
OWN = {"tier": "o", "segments": [[0, 8, "lead"]], "entry_bar": 8, "melody": True, "chosen": True, "beat": "none"}
OWN_SAYS = "give up on a made intro: the song keeps its own first bars, unchanged"


def with_origin(report: dict, work: Path, source: Path | None = None, stems: Path | None = None, beats: list | None = None) -> dict:
    """``report`` with ``can`` (the repairs its build left open), ``beats`` and ``origin``: the untouched song and its drums. ``source`` and ``stems`` default to
    what the build noted in ``work``; ``origin`` is None when the song is not there."""
    try:
        meta = intro_state.load(work)
    except (OSError, ValueError):
        meta = {}
    source, stems = Path(source or meta.get("source") or ""), Path(stems or meta.get("stems") or "")
    beats = beats or meta.get("beats")
    drums = next((p for p in (stems / f"drums{x}" for x in (".wav", ".flac", ".mp3")) if p.is_file()), None)
    origin = {"source": str(source), "drums": str(drums) if drums else None, "first_beat_s": float(beats[0][0]) if beats and len(beats[0]) else 0.0}
    return {**report, "can": meta.get("can") or [], "beats": beats, "origin": origin if source.is_file() else None}


class Builder:
    """One song and its stems. Every build goes to its own folder under ``out``. No audio leaves the machine."""

    def __init__(self, source: Path, stems: Path, out: Path, *, sections: bool = True):
        self.source, self.stems, self.out, self.sections = Path(source), Path(stems), Path(out), sections
        self.beats = None                                         # of the first build, so that a repair keeps the grid

    def _run(self, name: str, **more) -> dict:
        folder = self.out / name
        done = folder / f"{self.source.stem}_qa.json"
        if done.is_file():                                        # a run that stopped at a question goes on here
            return self._kept(folder, json.loads(done.read_text(encoding="utf-8")))
        report = groove_build.build_song(self.source, self.stems, folder, listen=False, sections=self.sections, deck=True, **more)
        return self._kept(folder, report)

    def _kept(self, folder: Path, report: dict) -> dict:
        report = with_origin(report, folder / f"{self.source.stem}_work", self.source, self.stems, self.beats)
        self.beats = self.beats or report.pop("beats")
        return report

    def build(self, actions: list[str]) -> dict:
        name = "-".join(["build", *actions])
        if not actions:
            return self._run(name)
        return self._run(name, replay={"beats": self.beats, "actions": list(actions), "history": []})

    def own_opening(self) -> dict:
        return self._run("own_opening", intro=OWN)

    def offers(self, report: dict, actions: list[str]) -> dict[str, str]:
        can = [a for a in report.get("can") or [] if a in decide.DOES]
        failed = {c["name"]: c for c in report.get("checks", []) if c["judged"] and not c["passed"] and not c["advisory"]}
        for line in LEVEL_LINES:                                  # a level step only where a reading asks for it
            if line in failed and failed[line]["value"]:
                can.append("level_up" if failed[line]["value"] < 0 else "level_down")
                break
        return {**{a: decide.DOES[a] for a in dict.fromkeys(can)}, "own_opening": OWN_SAYS}
