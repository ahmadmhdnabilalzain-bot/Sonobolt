"""The older sounds leave the defaults and the producer's list where a newer one can play, and a machine without Surge XT says so."""
from __future__ import annotations

import dataclasses

from djai.lean.producer import render_cache, score, sound_registry, surge_door


def _with(ready: bool, monkeypatch):
    every = {n: dataclasses.replace(s, ready=lambda: ready) if s.needs == "surge" else s for n, s in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: every)
    return every


def _listed(text: str) -> set[str]:
    return {line[2:].split(" ")[0] for line in text.splitlines() if line.startswith("- ")}


def test_the_older_sounds_are_listed_only_where_the_newer_cannot_play(monkeypatch):
    every = _with(True, monkeypatch)
    assert set(sound_registry.OLDER) <= set(every) and set(sound_registry.OLDER.values()) <= set(every)
    listed = _listed(sound_registry.manual())
    assert not listed & set(sound_registry.OLDER) and set(sound_registry.OLDER.values()) <= listed
    assert set(sound_registry.OLDER) <= _listed(sound_registry.manual(everything=True))
    assert "SURGE" not in sound_registry.manual() and sound_registry.current("lead.pluck") == "pluck.pop"
    assert all("Surge XT" in every[n].words for n in sound_registry.OLDER)


def test_without_surge_the_list_says_so_and_a_score_is_told_why(monkeypatch):
    every = _with(False, monkeypatch)
    text = sound_registry.manual()
    assert set(sound_registry.OLDER) <= _listed(text) and "SURGE XT IS NOT INSTALLED" in text
    assert sound_registry.current("lead.pluck") == "lead.pluck" and "lead.club" in sound_registry.without_surge()
    said = score._away(every["chords.wide"])
    assert "Surge XT" in said and "setup_surge.sh" in said and "'chords.supersaw'" in said


def test_a_track_kept_from_a_machine_without_surge_is_not_played_where_surge_is(monkeypatch):
    seen = set()
    for there in (True, False):
        monkeypatch.setattr(surge_door, "ready", lambda there=there: there)
        render_cache.fingerprint.cache_clear()
        seen.add(render_cache.fingerprint())
    render_cache.fingerprint.cache_clear()
    assert len(seen) == 2
