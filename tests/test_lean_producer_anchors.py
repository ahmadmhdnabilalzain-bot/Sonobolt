"""What a remix keeps (DJAI-683): the instrument hook, the singer's loops and the lyric map, on a made song."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import anchors

RATE, BPM, BARS = 44100, 120.0, 24
BAR, STEP = 2.0, 0.125


def pluck(midi: float, seconds: float, level: float = 0.3) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    hz = 440 * 2 ** ((midi - 69) / 12)
    x = sum(a * np.sin(2 * np.pi * hz * (k + 1) * t) for k, a in enumerate((1, 0.4, 0.2)))
    return (level * x * np.exp(-t * 6) * np.minimum(1, t / 0.005)).astype(np.float32)


def vowel(midi: float, seconds: float, shape: int) -> np.ndarray:
    """A sung syllable: ``shape`` picks which harmonics ring, as another vowel would."""
    t = np.arange(int(seconds * RATE)) / RATE
    hz = 440 * 2 ** ((midi - 69) / 12)
    x = sum((1.0 if k in (shape, shape + 3) else 0.1) * np.sin(2 * np.pi * hz * (k + 1) * t) for k in range(10))
    return (0.15 * x * np.minimum(1, np.minimum(t / 0.02, t[::-1] / 0.03))).astype(np.float32)


# a two-bar figure, as (sixteenth, midi): G . Bb . . G . . . . C . G . . . | G . Bb . . G . . C . D . Eb . G .
FIGURE = [(0, 67), (2, 70), (5, 67), (10, 72), (12, 67), (16, 67), (18, 70), (21, 67), (24, 72), (26, 74), (28, 75), (30, 67)]
# two sung lines of two bars: (beat, beats, midi, vowel)
LINE_A = [(0, 1, 62, 1), (1, 1, 64, 2), (2, 1.5, 65, 3), (4, 1, 67, 1), (5, 2, 65, 4)]
LINE_B = [(0, 2, 69, 5), (2, 1, 67, 2), (3, 1, 65, 5), (4, 3, 62, 4)]


def place(out: np.ndarray, x: np.ndarray, at_s: float) -> None:
    a = int(round(at_s * RATE))
    out[a:a + len(x)] += x[:len(out) - a]


def made_song():
    """Bars 1-8 sung (A B A B), bars 9-16 the figure alone, bars 17-24 sung (A A B A) over the figure."""
    n = int(BARS * BAR * RATE) + RATE // 10
    voice, other = (np.zeros(n, np.float32) for _ in range(2))
    for bar, line in ((0, LINE_A), (2, LINE_B), (4, LINE_A), (6, LINE_B), (16, LINE_A), (18, LINE_A), (20, LINE_B), (22, LINE_A)):
        for beat, long, midi, shape in line:
            place(voice, vowel(midi, long * 0.5 * 0.92, shape), bar * BAR + beat * 0.5)
    for bar in (*range(8, 16, 2), *range(16, 24, 2)):
        for step, midi in FIGURE:
            place(other, pluck(midi, 0.22), bar * BAR + step * STEP)
    rng = np.random.default_rng(1)
    for bar in range(8):                                  # the first verse has chords of its own, no figure
        for midi in (50, 53, 57):
            t = np.arange(int(BAR * RATE)) / RATE
            place(other, (0.05 * np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * t) * np.minimum(1, t[::-1] / 0.1)).astype(np.float32), bar * BAR)
    other += 0.0005 * rng.standard_normal(n).astype(np.float32)
    voice += 0.0002 * rng.standard_normal(n).astype(np.float32)
    audio = {k: np.stack([v, v], 1) for k, v in (("vocals", voice), ("other", other), ("bass", 0 * other), ("mix", voice + other))}
    sections = [{"kind": k, "from": a, "to": b} for k, a, b in (("verse", 1, 9), ("break", 9, 17), ("chorus", 17, 25))]
    return DeckSong("3", BPM, 0, BARS, audio), sections


@pytest.fixture(scope="module")
def song():
    return made_song()


@pytest.fixture(scope="module")
def figure(song):
    return anchors.figure(song[0], song[1], 0, [0, 300, 500, 700, 800, 1000])


def test_the_hook_is_the_figure_that_returns_where_nobody_sings(figure):
    assert figure["state"] == "sure" and figure["bars"] == 2 and figure["part"] == "melody"
    assert figure["where"] == [9, 11, 13, 15, 17, 19, 21, 23]
    got = {round((n[0] - 1) * 16 + n[1] - 1): round(n[3]) for n in figure["pitches"]}
    want = {step: midi for step, midi in FIGURE}
    hit = [s for s in want if got.get(s) == want[s]]
    assert len(hit) >= 10 and len(got) <= len(want) + 2, (got, want)
    assert figure["take"] == [figure["take"][0], figure["take"][0] + 2] and 9 <= figure["take"][0] < 15
    assert figure["range"] == ["G4", "Eb5"]


def test_noise_and_a_held_chord_make_no_hook():
    n = int(8 * BAR * RATE)
    t = np.arange(n) / RATE
    pad = sum(np.sin(2 * np.pi * 440 * 2 ** ((m - 69) / 12) * t) for m in (60, 64, 67)).astype(np.float32) * 0.1
    audio = {k: np.stack([pad, pad], 1) for k in ("other", "mix")}
    audio |= {k: np.zeros((n, 2), np.float32) for k in ("vocals", "bass")}
    assert anchors.figure(DeckSong("2", BPM, 0, 8, audio), [], 0, []) is None


def test_the_singers_loops_are_ranked_by_how_often_they_return(song):
    loops = anchors.loops(song[0], song[1], [], [[1, "Dm"]], None)
    two = [x for x in loops if x["bars"] == 2]
    assert int(round(two[0]["bar"])) in (1, 5, 17, 19, 23) and two[0]["where"] == [1, 5, 17, 19, 23]
    assert two[0]["clean_start"] and two[0]["clean_end"]
    assert two[0]["score"] >= max(x["score"] for x in two)
    assert {x["bars"] for x in loops} == {1, 2, 4}


def test_the_lyric_map_counts_distinct_lines_and_what_a_plan_keeps():
    words = []
    for bar, line in ((1, "we go home"), (3, "all night long"), (5, "we go home"), (17, "we go home!"), (19, "say my name")):
        words += [{"from": bar + k * 0.25, "to": bar + k * 0.25 + 0.2, "word": w} for k, w in enumerate(line.split())]
    found = anchors.lyric_map(words, [[1, 2], [3, 4], [5, 6], [17, 18], [19, 20]])
    assert found["by"] == "words" and len(found["lines"]) == 3
    assert found["lines"][0]["text"] == "we go home" and [p[0] for p in found["lines"][0]["places"]] == [1, 5, 17]
    share, lost = anchors.kept(found, [(1, 3), (19, 21)])
    assert share == pytest.approx(2 / 3) and [x["text"] for x in lost] == ["all night long"]


def test_without_words_the_lines_are_told_apart_by_sound(song):
    phrases = [[1, 3], [3, 5], [5, 7], [7, 9], [17, 19], [19, 21], [21, 23], [23, 25]]
    groups = anchors.sound_groups(song[0], phrases)
    assert groups[0] == groups[2] == groups[4] == groups[5] == groups[7]
    assert groups[1] == groups[3] == groups[6] != groups[0]
    found = anchors.lyric_map([], phrases, groups)
    assert found["by"] == "sound" and len(found["lines"]) == 2
    share, _ = anchors.kept(found, [(1, 3)])
    assert share == 0.5


def test_sections_come_from_the_levels_where_no_words_name_them(song):
    found = anchors.block_sections(song[0])
    assert [s["from"] for s in found][0] == 1 and found[-1]["to"] == BARS + 1
    assert all(s["sure"] == "unsure" for s in found)
    assert next(s for s in found if s["from"] <= 12 < s["to"])["kind"] == "break"
    assert next(s for s in found if s["from"] <= 20 < s["to"])["kind"] in ("verse", "chorus")


def test_a_note_read_an_octave_off_goes_back_among_its_neighbours():
    assert anchors.gathered([67, 55, 70, 67, 48, 74, 79, 67]) == [67, 67, 70, 67, 72, 74, 67, 67]


def test_a_faint_phrase_never_leads_the_loops(song):
    deck, sections = song
    voice = deck.audio["vocals"].copy()
    bar = int(BAR * RATE)
    voice[10 * bar:16 * bar] = np.tile(voice[:2 * bar], (3, 1)) * 0.08        # the first lines again, 22 dB down, in the break
    loops = anchors.loops(DeckSong("3", BPM, 0, BARS, {**deck.audio, "vocals": voice}), sections, [], [], None)
    for length in (1, 2, 4):
        first = next(x for x in loops if x["bars"] == length)
        assert first["strength"] >= anchors.FAINT and not 11 <= first["bar"] < 16
    assert all(x["state"] == "unsure" for x in loops if x["strength"] < anchors.FAINT)


def test_the_hooks_note_starts_are_the_strokes_of_the_recording_swing_and_all():
    deck, sections = made_song()
    other = np.zeros_like(deck.audio["other"][:, 0])
    for bar in (*range(8, 16, 2), *range(16, 24, 2)):
        for step, midi in FIGURE:
            place(other, pluck(midi, 0.22), bar * BAR + step * STEP + (0.025 if step % 2 else 0.0))
    swung = DeckSong("3", BPM, 0, BARS, {**deck.audio, "other": np.stack([other, other], 1)})
    found = anchors.figure(swung, sections, 0, [0, 300, 500, 700, 800, 1000])
    late = {int((n[0] - 1) * 16 + n[1] - 1): ((n[0] - 1) * 16 + n[1] - 1) % 1 * STEP for n in found["notes"]}
    assert all(abs(late[s] - 0.025) < 0.008 for s, _ in FIGURE if s % 2 and s in late), late
    assert all(min(late[s], STEP - late[s]) < 0.008 for s, _ in FIGURE if not s % 2 and s in late), late
    assert [s for s, _ in FIGURE if s % 2 and s in late] == [5, 21]                   # the figure has two off-beat notes


def test_a_stroke_a_hair_before_the_bar_line_opens_the_next_bar():
    assert anchors.placed(15.999) == (2, 1.0) and anchors.placed(15.5) == (1, 16.5) and anchors.placed(0.0) == (1, 1.0)


def test_a_figure_that_stands_alone_beats_one_only_heard_under_the_singer():
    deck, sections = made_song()
    other = np.zeros_like(deck.audio["other"][:, 0])
    covered = [(0, 62), (3, 65), (6, 69), (8, 65), (12, 62), (16, 60), (19, 65), (22, 69), (24, 65), (28, 60)]
    for bar in range(8, 16, 2):                                                      # alone, four times
        for step, midi in FIGURE:
            place(other, pluck(midi, 0.22), bar * BAR + step * STEP)
    for bar in (0, 2, 4, 6, 16, 18, 20, 22):                                         # under the singer, eight times
        for step, midi in covered:
            place(other, pluck(midi, 0.22), bar * BAR + step * STEP)
    song = DeckSong("3", BPM, 0, BARS, {**deck.audio, "other": np.stack([other, other], 1)})
    found = anchors.figure(song, sections, 0, [0, 200, 400, 500, 700, 900])
    assert found["where"] == [9, 11, 13, 15] and found["take_voice"] == 0.0 and found["state"] == "sure"


def test_a_player_who_is_never_quite_on_time_and_a_grid_on_the_edge_still_give_the_figure():
    deck, sections = made_song()
    other = np.zeros_like(deck.audio["other"][:, 0])
    rng = np.random.default_rng(7)
    for bar in (*range(8, 16, 2), *range(16, 24, 2)):
        for step, midi in FIGURE:
            place(other, pluck(midi, 0.22), bar * BAR + step * STEP + rng.uniform(-0.012, 0.012))
    audio = {**deck.audio, "other": np.stack([other, other], 1)}
    # the grid 31 ms late puts every stroke on the edge between two sixteenths
    found = anchors.figure(DeckSong("3", BPM, int(0.031 * RATE), BARS, audio), sections, 0, [0, 200, 300, 500, 700, 800, 1000])
    assert found["state"] == "sure" and found["bars"] == 2 and found["where"][:4] == [9, 11, 13, 15]


def test_one_bin_phase_holds_most_of_a_stroke_wherever_the_grid_lies():
    deck, _ = made_song()
    for late_ms in (0, 16, 31, 47):
        moved = DeckSong("3", BPM, int(late_ms / 1000 * RATE), BARS, deck.audio)
        _, phases = anchors._spectra(moved, "other", 48, 4)
        assert len(phases) == len(anchors.PHASES)
        note = 8 * 16 + 5                                   # a lone note of the figure, its neighbours two sixteenths off
        held = [(around := p.sum(axis=0)[note - 1:note + 2]).max() / (around.sum() + 1e-9) for p in phases]
        assert max(held) >= 0.6, (late_ms, held)          # the analysis window is long: no bin holds a rise whole


def test_two_notes_that_barely_match_are_no_melody_figure():
    assert not anchors.carries(2, 0.57) and anchors.carries(3, 0.57) and anchors.carries(2, 0.8)
