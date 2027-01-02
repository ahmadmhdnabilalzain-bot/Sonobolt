"""The amapiano style file (DJAI-685): what it holds, and that its patterns sound where they are written.

The render check plays each pattern through ``generative/compose`` (its synthetic drums and its log drum), finds the hits in
the audio without being told where they are, and compares. It says the notation lands on the grid, not that it grooves:
nobody has heard it. Run as a script for the figures: ``python tests/test_lean_producer_style_amapiano.py``.
"""
import numpy as np
import pytest

from test_lean_producer_draft import recorded  # noqa: F401 (fixture)
from djai.lean.generative.compose.events import Arrangement, Note
from djai.lean.generative.compose.render import _Clock, _render_track
from djai.lean.producer import score, sound_registry

styles = pytest.importorskip("djai.lean.producer.styles")
if not hasattr(styles, "style"):     # styles.py is another builder's; without it the name is only the folder of the .toml files
    pytest.skip("producer/styles.py is not here yet", allow_module_level=True)

RATE, BPM, SWING = 44100, 113.0, 0.1
STEP = 60.0 / BPM / 4
VOICES = {"kit.amapiano_kick": "kick", "kit.amapiano_clap": "clap", "snare.rim": "rim", "kit.amapiano_perc": "perc_hi",
          "kit.amapiano_shaker": "shaker", "hat.open": "ohat", "kit.amapiano_hat": "hat"}
ROOT = 33      # A1, the chord root the log drum phrases are tried on
DEGREE = {d: s for d, s in zip(styles.DEGREES, (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12))}


def style():
    return styles.style("amapiano")


def onsets(x: np.ndarray) -> np.ndarray:
    """Seconds where the level jumps: a 1 ms envelope above everything of the 8 ms before it, at least 60 ms apart."""
    hop = RATE // 1000
    env = np.abs(x).max(axis=1)[: len(x) // hop * hop].reshape(-1, hop).max(axis=1)
    floor, found = 0.02 * env.max(), []
    for i, e in enumerate(env):
        before = env[max(0, i - 9): max(0, i - 1)]
        if e > floor and e > 1.8 * (before.max() if len(before) else 0.0) and (not found or i - found[-1] > 60):
            found.append(i)
    return np.array(found) * hop / RATE


def play(track: str, notes: list[Note], bars: int, swing: float) -> np.ndarray:
    arr = Arrangement(bars * 16, BPM, style="amapiano", swing=swing, notes=notes)
    clock = _Clock(arr, np.arange(bars + 1) * 16 * STEP, RATE)
    return _render_track(track, notes, clock, RATE, int((bars * 16 * STEP + 1) * RATE), "amapiano", 1)[0]


def drum_errors(p) -> tuple[int, int, float]:
    """``(hits written, hits found, largest distance in ms)`` of one drum pattern."""
    swing = 0.0 if p.role == "kick" else SWING
    hits = score.hits(p.pattern)
    notes = [Note("drums", b * 16 + s, 1, 36, v, VOICES[p.sound]) for b, s, v in hits]
    found = onsets(play("drums", notes, p.pattern.count("|") + 1, swing))
    want = np.array([(n.step + swing * (n.step % 2)) * STEP for n in notes])
    worst = max((np.abs(found - t).min() for t in want), default=0.0) if len(found) else np.inf
    return len(want), len(found), 1000 * float(worst)


def log_errors(clip) -> tuple[float, float]:
    """``(largest distance of a note's start in ms, largest pitch error in cents)`` of one log drum phrase on A, as one voice:
    every note is cut where the next begins, so slides are not rendered (this voice has none)."""
    notes = sorted(clip.notes, key=lambda n: (n[0], n[1]))
    starts = [((n[0] - 1) * 16 + n[1] - 1) for n in notes]
    events = [Note("bass", int(s), max(1, int(n[2])), ROOT + (DEGREE[n[3].removeprefix("-")] - (12 if n[3].startswith("-") else 0)),
                   n[4], "log") for s, n in zip(starts, notes)]
    late, cents = 0.0, 0.0
    for i, e in enumerate(events):                                   # one note at a time: a mono voice cuts the one before
        x = play("bass", [e], clip.bars, SWING)[:, 0]
        t = (e.step + SWING * (e.step % 2)) * STEP
        first = int(np.argmax(np.abs(x) > 0.02 * np.abs(x).max()))
        late = max(late, 1000 * abs(first / RATE - t))
        a = int((t + 0.08) * RATE)
        part = x[a: a + int(0.25 * RATE)] * np.hanning(int(0.25 * RATE))
        spec = np.abs(np.fft.rfft(part, 1 << 20))
        hz = np.fft.rfftfreq(1 << 20, 1 / RATE)
        f = 440.0 * 2 ** ((e.pitch - 69) / 12)
        near = (hz > f / 1.4) & (hz < f * 1.4)
        cents = max(cents, abs(1200 * np.log2(hz[near][spec[near].argmax()] / f)))
    return late, cents


def test_the_file_is_sound():
    assert styles.problems("amapiano") == []


def test_it_holds_what_was_asked_for():
    s = style()
    for role in styles.DRUMS:
        assert len([p for p in s.drums if p.role == role and not p.fill]) >= 4, role
        assert any(p.fill for p in s.drums if p.role == role), role
    assert len([p for p in s.drums if p.sound == "kit.amapiano_shaker" and not p.fill]) >= 4
    assert len(s.bass["patterns"]) >= 8 and all(2 <= c.bars <= 4 for c in s.bass["patterns"])
    assert len(s.arrangements) >= 3
    for c in s.bass["patterns"]:                          # a phrase leaves room: fewer than half of its sixteenths start a note
        assert len(c.notes) < 8 * c.bars, c.name
        assert all((n[0] - 1) * 16 + n[1] - 1 < c.bars * 16 for n in c.notes)


@pytest.mark.parametrize("bpm, best", [(113, True), (125, True), (56, True), (75, False), (90, False), (150, False)])
def test_which_source_tempos_it_takes(bpm, best):
    how = {n: h for n, h, _ in styles.fits({"bpm": bpm})}["amapiano"]
    assert (how > 0.5) == best, how


@pytest.mark.parametrize("variant", ["soulful", "club", "pop"])
def test_each_of_the_three_kinds_is_whole(variant):
    s = styles.style("amapiano", variant)
    assert s.arrangements[0].variant == variant and s.bass["patterns"]
    for a in s.arrangements:
        for section in a.sections:
            for role in set(section.roles) & {*styles.DRUMS, "bass", "chords"}:
                assert s.patterns(role, section.energy, a.variant), (a.name, section.kind, role)


def test_drum_patterns_sound_where_written():
    for p in style().drums:
        written, found, worst = drum_errors(p)
        assert found == written and worst <= 5.0, (p.name, written, found, worst)


def test_log_drum_phrases_sound_where_written_and_in_tune():
    for c in style().bass["patterns"]:
        late, cents = log_errors(c)
        assert late <= 5.0 and cents <= 35.0, (c.name, late, cents)


def test_log_drum_phrases_suit_the_log_drum():
    """Any chord root E1 to D#2 keeps every note inside the instrument, and no note slides by accident under the most swing."""
    log = sound_registry.sounds().get("bass.log")
    if log is None:
        pytest.skip("the basses module is not here yet")
    most = style().swing["most"]
    for c in style().bass["patterns"]:
        notes = sorted(c.notes, key=lambda n: (n[0], n[1]))
        for root in range(28, 40):
            played = [root + DEGREE["5" if n[3] == "-5" and root < 33 else n[3].removeprefix("-")] - (12 if n[3] == "-5" and root >= 33 else 0)
                      for n in notes]
            assert all(log.low <= m <= log.high for m in played), (c.name, root, played)
        at = [(n[0] - 1) * 16 + n[1] - 1 for n in notes]
        for i, (n, b) in enumerate(zip(notes, at[1:] + [at[0] + c.bars * 16])):
            over = at[i] + most * (at[i] % 2) + n[2] - (b + most * (b % 2))
            assert over < 0 or over >= 0.5, (c.name, n, over)        # clear of the next note, or plainly a slide into it


if __name__ == "__main__":
    rows = [drum_errors(p) for p in style().drums]
    print(f"drums: {len(rows)} patterns, {sum(r[0] for r in rows)} hits written, {sum(r[1] for r in rows)} found, "
          f"worst {max(r[2] for r in rows):.1f} ms")
    for p, r in zip(style().drums, rows):
        if r[0] != r[1] or r[2] > 5:
            print("  ", p.role, p.name, r)
    for c in style().bass["patterns"]:
        late, cents = log_errors(c)
        print(f"log drum {c.name}: {len(c.notes)} notes in {c.bars} bars, worst start {late:.1f} ms, worst pitch {cents:.0f} cents")


@pytest.mark.parametrize("variant, sound", [(None, "bass.log"), ("soulful", "bass.log_deep"), ("club", "bass.log_dirt"), ("pop", "bass.log_wood")])
def test_each_kind_has_its_own_log_drum(variant, sound):
    if sound not in sound_registry.sounds():
        pytest.skip(f"{sound} is not in this tree")
    assert styles.style("amapiano", variant).bass["sound"] == sound
    assert (sound_registry.sounds()[sound].low, sound_registry.sounds()[sound].high) == (28, 60)


def test_it_keeps_the_general_rules_that_hold_for_it_and_not_the_one_that_does_not():
    rules = style().rules
    assert rules["drop_lead"][0] == "recorded hook" and rules["bass_with_beat"] is True and rules["lines_kept"] == 0.7
    assert "under_singer_db" not in rules          # the new backing is the log drum and keys, not the song's own instruments
    assert styles.problems("amapiano") == []


def test_the_low_end_runs_under_the_singer():
    # DJAI-711: almost no low bass was heard under the sung parts of the first full remix
    for a in style().arrangements:
        parts = getattr(a, "sections", None) or a["sections"]
        for s in parts:
            roles = getattr(s, "roles", None) or s["roles"]
            if "voice" in roles:
                assert "bass" in roles, (getattr(a, "name", ""), s)


def test_the_drum_bus_is_set_in_the_table_and_no_clipper_takes_over_two_db():
    # one owner of clip depth: no stage over 2 dB; the rest is the compressor's
    import tomllib
    from djai.lean.producer import devices

    strip = tomllib.loads((styles.FOLDER / "amapiano.toml").read_text(encoding="utf-8"))["drum_bus"]["strip"]
    assert devices.problems(strip) == []
    clips = [d for d in strip if d["kind"] == "clip"]
    assert len(clips) == 1 and clips[0]["relative"] and -2 <= clips[0]["ceiling_db"] < 0
    assert any(d["kind"] == "compressor" and d["ratio"] >= 3 for d in strip)
    assert styles.problems("amapiano") == []


def test_the_drum_bus_gives_back_its_level():
    import tomllib

    bus = tomllib.loads((styles.FOLDER / "amapiano.toml").read_text(encoding="utf-8"))["drum_bus"]
    assert next(d for d in bus["strip"] if d["kind"] == "compressor")["makeup_db"] >= 5        # the strip takes about 7 dB


def test_it_names_the_forms_the_draft_chooses_among_and_reads_whole():
    from djai.lean.producer import forms

    mine = styles.style("amapiano").forms
    assert mine[0] == "verses held back" and "built drops" not in mine        # that one never held a song (6 tried)
    assert {forms.form(n).drop for n in mine} == set(forms.IDEAS)          # the chooser can give a song any drop idea
    assert styles.problems("amapiano") == []

# ------------------------------------------------------------------------------- the draft plays the log drum, not the song's bass
def _log(**more):
    from test_lean_producer_draft import drafted

    got = drafted("amapiano", **more)
    return got["score"], [t for t in got["score"]["tracks"] if str(t.get("sound")).startswith("bass.log")]


def test_the_draft_writes_the_log_drum_from_the_style_phrases_and_no_other_bass():
    score, log = _log(mix=lambda *a: None)
    assert len(log) == 1 and log[0]["role"] == "bass" and "bass_line" not in score
    assert not [t for t in score["tracks"] if t.get("role") == "bass" and t is not log[0]]
    pitches = [n[3] for p in log[0]["play"] for n in p["notes"]]
    assert pitches and min(pitches) >= 28 and max(pitches) <= 52                 # the log drum's own range
    assert log[0]["level"] == 3.0                                                # the kick tool's answer for the bass


def test_the_log_drum_plays_every_section_that_has_a_bass_and_leaves_before_a_drop():
    score, log = _log(mix=lambda *a: None)
    plays = log[0]["play"]
    for s in score["sections"]:
        here = [p for p in plays if s["from"] <= p["from"] < s["to"]]
        silent = s["kind"] == "build" or "no bass" in s.get("why", "")
        assert bool(here) != silent, s["name"]
    for s, after in zip(score["sections"], score["sections"][1:]):
        for p in plays:
            if p["from"] == s["from"] and after["kind"] == "drop" and s["kind"] != "drop":   # a drop runs into the next
                last = max((n[0] - 1) + (n[1] - 1) / 16 for n in p["notes"])
                assert last < p["bars"] - 1                                       # the bar before the drop is empty (gap = 1)


def test_another_song_gets_other_log_drum_phrases(monkeypatch):
    from djai.lean.producer import styles as loaded

    def rhythms(number):
        monkeypatch.setattr(loaded, "_number", lambda material: number)
        _, log = _log(mix=lambda *a: None)
        return [[(n[0], n[1]) for n in p["notes"]] for p in log[0]["play"]]

    assert rhythms(0) != rhythms(1)


def test_under_the_singer_the_log_drum_keeps_a_verse_phrase_not_the_tease(monkeypatch):
    from djai.lean.producer import draft, forms

    real = forms.plan

    def quiet(*a, **k):
        made = real(*a, **k)
        for s in made["sections"]:
            s["energy"] = 0.2                                      # a break as the forms write it: very quiet, still sung
        return made

    monkeypatch.setattr(draft.forms, "plan", quiet)
    from test_lean_producer_draft import drafted

    got = drafted("amapiano", mix=lambda *a: None)
    assert "tease" not in next(c["answer"] for c in got["choices"] if c["what"] == "bass")


def test_the_draft_levels_the_log_drum_from_the_low_end(monkeypatch):
    from djai.lean.producer import bass_line, draft

    asked = []

    def measured(score, material, render=None, names=bass_line.OWN):
        asked.append(names)
        tracks = [{**t, "moves": {"level": [[1, 2.0]]}, "why": "set from the low end"} if t["name"] in names else t
                  for t in score["tracks"]]
        return {**score, "tracks": tracks}, ["verse: +2 dB"]

    monkeypatch.setattr(draft.bass_line, "levelled", measured)
    score, log = _log(mix=lambda *a: None)
    assert asked == [(log[0]["name"],)] and log[0]["moves"] == {"level": [[1, 2.0]]}


def test_the_bass_tool_levels_a_track_of_another_name():
    from djai.lean.producer import bass_line

    score = {"tracks": [{"name": "log drum", "play": [{"from": 1}]}], "sections": []}
    assert bass_line.levelled(score, None, names=("log drum",), render=lambda *a: (_ for _ in ()).throw(RuntimeError("no audio")))[1] \
        == ["bass not levelled: RuntimeError: no audio"]


def test_the_soft_kick_of_a_log_drum_style_has_its_own_peaks_clipped():
    from test_lean_producer_draft import drafted

    got = drafted("amapiano", mix=lambda *a: None)
    kick = next(t for t in got["score"]["tracks"] if t["name"] == "kick")
    from djai.lean.producer import devices_presets

    assert kick["strip"] == [devices_presets.SOFT_KICK_CLIP]
    assert any(c["what"] == "kick peaks" for c in got["choices"])
    house = drafted("house", mix=lambda *a: None)["score"]
    assert "strip" not in next(t for t in house["tracks"] if t["name"] == "kick")


def test_in_a_mix_in_of_16_bars_or_more_the_low_end_enters_at_its_ninth_bar(monkeypatch):
    from djai.lean.producer import draft, forms

    real = forms.plan

    def long_mix_in(*a, **k):
        made = real(*a, **k)
        first = made["sections"][0]
        grow = 16 - (first["to"] - first["from"])
        first["plays"] = [x for x in first["plays"] if x != "bass"] + ["kick"]
        first["why"] = "the form leaves it out"
        first["job"] = "mix-in"
        if grow > 0:                                              # the sections after it move up
            first["to"] += grow
            for s in made["sections"][1:]:
                s["from"], s["to"] = s["from"] + grow, s["to"] + grow
                for t in s["takes"]:
                    t["at"] += grow
            made["bars"] += grow
        return made

    monkeypatch.setattr(draft.forms, "plan", long_mix_in)
    score, log = _log(mix=lambda *a: None)
    first = score["sections"][0]
    low = [p for p in log[0]["play"] if p["from"] < first["to"]]
    assert [(p["from"], p["to"]) for p in low] == [(first["from"] + 8, first["to"])]
    assert "bar 9" in first["why"] and "no bass" not in first["why"]
    per_bar = len(low[0]["notes"]) / (low[0]["to"] - low[0]["from"])
    assert 1 <= per_bar <= 2                                          # the thinnest pattern: enough to be a low end


def test_the_shaker_takes_the_level_its_sound_asks_for(recorded):   # the shaker is a recording  # noqa: F811
    from test_lean_producer_draft import drafted

    got = drafted("amapiano", mix=lambda *a: None)
    shaker = next(t for t in got["score"]["tracks"] if t["name"] == "shaker")
    assert shaker["sound"] == "kit.amapiano_shaker" and shaker["level"] == -9      # the kit shaker is recorded 9 dB hot


def test_the_pocket_phrase_keeps_out_of_the_drops():
    """It rests before two kicks of four, so the level finder turned the whole log drum up over the kick (store song 95)."""
    table = styles.style("amapiano")
    drops = {s.energy for a in table.arrangements for s in a.sections if s.kind == "drop"}
    for energy in sorted(drops):
        assert "pop: chorus pocket" not in [c.name for c in table.patterns("bass", energy, "pop")], energy
        assert table.patterns("bass", energy, "pop"), energy
    assert "pop: chorus pocket" in [c.name for c in table.patterns("bass", 0.7, "pop")]          # a hook outside a drop keeps it


# ---------------------------------------------- the log drum may not stand more than 3 dB over the kick in a drop


def _unlevelled(monkeypatch):
    """The bass tool's levelling stood for, so that only the choice of phrase is read; how often it was asked."""
    from djai.lean.producer import bass_line, draft

    asked = []

    def measured(score, material, render=None, names=bass_line.OWN):
        asked.append(names)
        tracks = [{**t, "moves": {"level": [[1, 0.0]]}, "why": "set"} if t["name"] in names else t for t in score["tracks"]]
        return {**score, "tracks": tracks}, ["verse: +0 dB"]

    monkeypatch.setattr(draft.bass_line, "levelled", measured)
    return draft, asked


def _played(score, log, section):
    at = next(s for s in score["sections"] if s["name"] == section)
    return next(p["notes"] for p in log["play"] if at["from"] <= p["from"] < at["to"])


def test_a_drop_whose_log_drum_stands_over_the_kick_takes_another_phrase(monkeypatch):
    from test_lean_producer_draft import drafted

    draft, asked = _unlevelled(monkeypatch)
    monkeypatch.setattr(draft, "log_over_kick", lambda score, material, name: {})
    first, logs = _log(mix=lambda *a: None)
    drops = [s["name"] for s in first["sections"] if s["kind"] == "drop"]
    loud = drops[0]
    reads = iter([{loud: 7.2}, {loud: 0.5}])
    monkeypatch.setattr(draft, "log_over_kick", lambda score, material, name: next(reads))
    asked.clear()
    got = drafted("amapiano", mix=lambda *a: None)
    score = got["score"]
    log = next(t for t in score["tracks"] if str(t.get("sound")).startswith("bass.log"))
    assert len(asked) == 2 and log["moves"] and len([t for t in score["tracks"] if str(t.get("sound")).startswith("bass.log")]) == 1
    assert _played(score, log, loud) != _played(first, logs[0], loud)
    assert all(_played(score, log, d) == _played(first, logs[0], d) for d in drops[1:])
    assert any("over the kick" in c["answer"] for c in got["choices"])
    assert not [x for x in got["not_known"] if "over the kick" in x["why"]]


def test_a_drop_no_phrase_brings_under_the_line_is_named_and_the_search_ends(monkeypatch):
    from test_lean_producer_draft import drafted

    draft, asked = _unlevelled(monkeypatch)
    monkeypatch.setattr(draft, "log_over_kick",
                        lambda score, material, name: {s["name"]: 7.0 for s in score["sections"] if s["kind"] == "drop"})
    got = drafted("amapiano", mix=lambda *a: None)
    assert len(asked) == 3                                              # the first level and two other phrases
    assert [x for x in got["not_known"] if "over the kick" in x["why"] and "7" in x["why"]]


def test_the_log_drum_over_the_kick_is_read_from_the_two_rendered_tracks():
    from djai.lean.producer import draft

    class Song:
        rate, bpm, bars, parts, tunes, chords, sections, words, key, cents = 44100, 117.0, 16, (), {}, [], [], [], "A minor", 0

        def facts(self):
            return {"bars": self.bars, "parts": self.parts, "tunes": []}

    notes = [[1, 3, 2, "A1", 0.8], [1, 11, 2, "A1", 0.8]]
    score = {"bpm": 117, "bars": 16, "key": "A minor", "sections": [
        {"name": "intro", "kind": "intro", "from": 1, "to": 9, "energy": 0.4},
        {"name": "drop-hook 1", "kind": "drop", "from": 9, "to": 17, "energy": 1.0}], "tracks": [
        {"name": "kick", "sound": "kick.house", "role": "kick", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 17}]},
        {"name": "log drum", "sound": "bass.log", "role": "bass", "play": [{"notes": notes, "bars": 1, "from": 1, "to": 17}]}]}
    read = {}
    for db in (-6.0, 6.0):
        score["tracks"][1]["moves"] = {"level": [[1, db]]}
        read[db] = draft.log_over_kick(score, Song(), "log drum")
    assert set(read[6.0]) == {"drop-hook 1"}                                   # drops only
    assert read[6.0]["drop-hook 1"] - read[-6.0]["drop-hook 1"] == pytest.approx(12.0, abs=1.0)


def test_the_bright_shaker_is_written_lower(recorded, monkeypatch):  # noqa: F811
    """As loud as the other shakers it stood over the releases at 12.8 kHz (store song 66)."""
    from test_lean_producer_draft import drafted

    from djai.lean.producer import drum_sets

    monkeypatch.setitem(drum_sets._SHAKERS, "amapiano", ("shaker.bright",) * 4)
    got = drafted("amapiano", mix=lambda *a: None)
    shaker = next(t for t in got["score"]["tracks"] if t["name"] == "shaker")
    assert shaker["sound"] == "shaker.bright" and shaker["level"] == -3
