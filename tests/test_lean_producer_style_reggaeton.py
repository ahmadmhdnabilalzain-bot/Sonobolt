"""The reggaeton style file (DJAI-685): the dembow never moves, and its patterns land where they are written when the booth's
drum machine plays them."""
import numpy as np
import pytest
from scipy.signal import fftconvolve

from djai.lean import SAMPLE_RATE
from djai.lean.booth import drummachine
from djai.lean.producer import score, styles

STYLE = styles.style("reggaeton")
LANE = {"kick": "kick", "snare": "snare", "hats": "hat", "percussion": "hat"}     # the drum machine's nearest voice
DEMBOW, BACKBEAT = {3, 6, 11, 14}, {4, 12}                                        # steps from 0


def _bars(pattern: str) -> list[dict[int, float]]:
    return [{s: v for b, s, v in score.hits(pattern) if b == n} for n in range(pattern.count("|") + 1)]


def _onsets(audio: np.ndarray, voice: str, most: int) -> list[int]:
    """Where that drum voice starts, in samples: the best match is found and taken out, again and again."""
    left, hit = audio.copy(), drummachine.hit(voice)
    found, loudest = [], None
    for _ in range(most + 1):
        match = fftconvolve(left, hit[::-1])[len(hit) - 1:len(hit) - 1 + len(left)]
        at = int(np.argmax(match))
        gain = match[at] / np.dot(hit, hit)
        loudest = loudest or gain
        if gain < 0.4 * loudest:
            break
        found.append(at)
        n = min(len(hit), len(left) - at)
        left[at:at + n] -= gain * hit[:n]
    return sorted(found)


def _measure(bar: dict[int, float], role: str, bpm: float, swing: float = 0.0) -> float:
    """The largest distance in ms between a hit of the rendered bar and its written place."""
    row = "".join("." if s not in bar else "X" if bar[s] == 1.0 else "x" for s in range(score.STEPS))
    voice = LANE[role]
    audio = drummachine.render({voice: row}, bpm, 1, swing=(1 + swing) / 2)[:, 0]
    step = 240 / bpm / score.STEPS * SAMPLE_RATE
    written = [round((s + (swing if s % 2 else 0)) * step) for s in sorted(bar)]
    heard = _onsets(audio, voice, len(written))
    assert len(heard) == len(written), (role, row, heard, written)
    return max(abs(a - b) for a, b in zip(heard, written)) / SAMPLE_RATE * 1000


@pytest.mark.parametrize("bpm", [STYLE.tempo.usual, 108.0])
def test_every_pattern_lands_where_it_is_written(bpm):
    assert max(_measure(bar, p.role, bpm) for p in STYLE.drums for bar in _bars(p.pattern) if bar) < 1.0


def test_swing_moves_the_second_sixteenths_only():
    for p in STYLE.drums:
        if p.role in ("hats", "percussion"):
            assert max(_measure(bar, p.role, STYLE.tempo.usual, STYLE.swing["most"]) for bar in _bars(p.pattern)) < 1.0


def test_the_dembow_never_moves():
    snares = [p for p in STYLE.drums if p.role == "snare" and not p.fill]
    for p in snares:
        for bar in _bars(p.pattern):
            assert {3, 11} <= set(bar), p.name
            assert p.name == "clap on 4 and 12" or DEMBOW <= set(bar), p.name
            assert not any(bar.get(s, 0) >= 0.55 for s in BACKBEAT), p.name        # nothing like a snare on 2 and 4


def test_enough_variants_of_every_layer():
    loops = [p for p in STYLE.drums if not p.fill]
    assert len([p for p in loops if p.role == "kick"]) >= 4
    assert len([p for p in loops if p.role == "snare"]) >= 4
    assert len([p for p in loops if p.role == "hats"]) >= 4
    assert len([p for p in loops if p.name.startswith("shaker")]) >= 4
    assert len([p for p in loops if p.sound.startswith("perc.")]) >= 4                  # hand drums besides the shakers
    assert len([p for p in STYLE.drums if p.fill and "timbale" in p.name]) >= 4


def test_arrangements_end_higher_than_they_start_and_the_voice_has_room():
    for a in STYLE.arrangements:
        sung = [s for s in a.sections if "voice" in s.roles]
        assert sung and sung[-1].energy > a.sections[0].energy, a.name


def test_a_variant_keeps_to_itself():
    assert STYLE.variants == ("classic", "moombahton", "perreo", "pop")
    for variant in STYLE.variants:
        mine = styles.style("reggaeton", variant)
        assert {p.variant for p in mine.drums} <= {"", variant} and [a.variant for a in mine.arrangements] == [variant]
        assert mine.tempo.low <= mine.tempo.usual <= mine.tempo.high


def test_tempo_decides_how_a_source_is_taken():
    def fit(bpm):
        return {n: (h, why) for n, h, why in styles.fits({"bpm": bpm})}["reggaeton"]

    assert fit(95)[0] > 0.85 and fit(108)[0] > 0.85
    assert fit(48)[0] > 0.5 and "half time" in fit(48)[1]
    assert fit(180)[0] > 0.5 and "double time" in fit(180)[1]
    assert fit(72)[0] < 0.3 and fit(140)[0] < 0.3


def test_the_worked_example_keeps_the_style_rules():
    """The example teaches the producer: it must not break what the style asks (a stand-in song, nothing rendered)."""
    from types import SimpleNamespace

    from djai.lean.producer import examples, style_rules

    figure = SimpleNamespace(part="melody", from_=41.0, bars=4, where=[41.0])
    song = SimpleNamespace(parts=["voice", "music", "melody"], tunes={"riff": figure, "hook": figure}, song=None)
    the = examples.example("reggaeton")
    the["why"] = "the stand-in song has no tempo or mood to choose a style from"
    # style_rules counts a chop as the singer and holds the song's instruments 8 to 10 dB under it too; reported to its owner
    the["tracks"] = [t for t in the["tracks"] if not t.get("sound", "").startswith("chop.")]
    assert style_rules.faults(the, song) == []


def test_the_draft_puts_cuts_only_between_the_singers_takes():
    from djai.lean.producer import reggaeton_draft as draft

    takes = [{"take": [9, 10], "at": 79.875}, {"take": [9, 10], "at": 81.875}]
    assert draft.free_step(takes, 80) == 15                       # the take before ends on its 15th sixteenth
    assert draft.free_step(takes, 82) == 15
    assert draft.free_step(takes, 79) == 11                       # the take starts on the 15th
    assert draft.free_step([{"take": [1, 5], "at": 1}], 2) is None


def test_the_draft_level_rows_hold_and_the_later_section_wins():
    from djai.lean.producer import reggaeton_draft as draft

    rows = draft.level_rows([(87, 93, 0.0), (93, 103, -3.0)])
    at = [r[0] for r in rows]
    assert at == sorted(set(at))
    assert dict((r[0], r[1]) for r in rows)[93] == -3.0 and rows[-1][:2] == [103, 0]


def test_the_draft_takes_a_fast_song_to_moombahton():
    from djai.lean.producer import reggaeton_draft as draft

    assert draft.variant_for(124) == ("moombahton", 112.0)
    assert draft.variant_for(94)[0] == "pop"


def test_the_song_chooses_and_chooses_the_same_each_time():
    from types import SimpleNamespace

    from djai.lean.producer import reggaeton_draft as draft

    def song(bpm, key, chords, steps):
        tune = {"bars": 1, "notes": [[1, step, 1, "A4", 0.8] for step in range(1, steps + 1)]}
        return SimpleNamespace(bpm=bpm, bars=96, key=key, cents=0, chords=[[i + 1, c] for i, c in enumerate(chords)],
                               parts=["drums"], tunes={"riff": tune})          # no audio: the number made from the song decides

    style = styles.style("reggaeton", "moombahton")
    songs = [song(124, "G minor", ["Gm", "Eb"], 3), song(122, "D minor", ["Dm", "Bb"], 9), song(118, "A minor", ["Am", "F"], 4),
             song(126, "C major", ["C", "G"], 4), *(song(120 + i, "E minor", ["Em", "C"], 4) for i in range(6))]
    got = [draft.song_choice(m, style) for m in songs]
    assert draft.song_choice(songs[0], style) == got[0]
    for one in ("shaker", "hand drums", "lead", "chords", "loud snare"):
        assert len({str(g[one]) for g in got}) > 1, one
    assert got[1]["bass"] == "halves" and got[0]["bass"] == "tresillo"        # a busy hook gets the sparser bass


def test_the_draft_takes_the_first_form_that_holds_the_singing(monkeypatch):
    from djai.lean.producer import reggaeton_draft as draft

    kept = {name: 0.3 for name in draft.FORMS} | {"sung long, short drops": 0.75, "long mix": 0.8}
    bars = {name: 98 for name in draft.FORMS} | {"long mix": 200}
    monkeypatch.setattr(draft.forms, "plan", lambda name, material, length, bpm: {"form": name, "kept": kept[name], "bars": bars[name]})
    assert {draft.choose_form(None, 112, n)["form"] for n in range(5)} == {"sung long, short drops"}   # the long one is too long
    kept["sung long, short drops"] = 0.2
    assert draft.choose_form(None, 112, 0)["form"] == "long mix"                                       # none holds: the most kept


def test_the_clap_lies_under_the_snare_in_the_file_and_in_the_draft():
    from djai.lean.producer import reggaeton_draft as draft

    rows = [p for p in STYLE.drums if p.sound == "kit.reggaeton_clap"]
    assert len(rows) == 2 and all("4.5 dB under the snare" in p.want for p in rows)   # a row has no level of its own yet
    assert draft.CLAP_DB == -4.5
