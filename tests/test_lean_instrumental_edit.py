"""The DJ edit of an instrumental: no "verse" and no loud phrase pasted to the front as if it were a sung chorus."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import djedit
from djai.lean.grid import Grid
from djai.lean.structure.sections import sections_from_analysis

NOBODY = {"note": "no sustained vocal entry"}                        # what analyze and upgrade record when nobody sings
SUNG = {"onset_s": 0.1, "onset_beat": 1.2, "pickup": False, "cue_bar": 0}


def _record(entry: dict) -> dict:
    bars = [2.0 * k for k in range(65)]
    occ = [{"start_bar": 16, "end_bar": 24}, {"start_bar": 32, "end_bar": 40}]
    return {"grid": {"bars": bars}, "chorus": {"occurrences": occ}, "first_vocal_bar": 0, "vocal_entry": entry,
            "bars": {"mix_db": [-10.0] * 64}}


def _plan(record: dict, structure: dict):
    grid = Grid(beats=np.arange(0, 130, 0.5), bar_beat_index=0, beats_per_bar=4, bpm=120.0, regular=True, drift_s=0.0,
                duration=130.0, phase_votes=[1, 0, 0, 0], method="constant_fit")
    return djedit.plan_edit(structure, record, grid, words=[])


def _from_sections(record: dict) -> dict:
    """The structure.json the web job writes when there are no lyrics."""
    from djai.lean.structure.checks import pick_cues
    verse1, choruses, mix = pick_cues(sections_from_analysis(record)[0])
    return {"sections": sections_from_analysis(record)[0], "verse1": verse1, "choruses": choruses, "mix_chorus": mix}


@pytest.mark.parametrize("structure", [lambda r: djedit.derive_structure(r, []), _from_sections],
                         ids=["derived", "sections"])
def test_an_instrumental_has_no_verse_and_nothing_pasted_in_front(structure):
    record = _record(NOBODY)
    st = structure(record)
    assert st["verse1"] is None and not any(s["label"] == "verse" for s in st["sections"])
    plan = _plan(record, st)
    assert [s.kind for s in plan.segments] == ["intro", "body"]
    assert (plan.segments[1].src_start_bar, plan.segments[1].src_end_bar) == (16, 40)


@pytest.mark.parametrize("structure", [lambda r: djedit.derive_structure(r, []), _from_sections],
                         ids=["derived", "sections"])
def test_a_song_sung_from_bar_one_keeps_its_verse_and_its_order(structure):
    record = _record(SUNG)
    st = structure(record)
    assert st["verse1"]["start_bar"] == 0
    plan = _plan(record, st)                             # DJAI-482: verse 1 through chorus 2, nothing pasted in front
    assert [s.kind for s in plan.segments] == ["intro", "body"]
    assert (plan.segments[1].src_start_bar, plan.segments[1].src_end_bar) == (0, 40)
