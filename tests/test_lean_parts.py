"""Sections and bars from made-up sung lines (DJAI-569)."""
from djai.lean.structure.parts import Grid, Line, on_borders, phrase_phase, sections, start_bar

GRID = Grid(first_s=0.0, bpm=120.0, bars=64)          # a bar is 2 s


def block(words: str, bar: int, stanza: int | None, grade: str = "sure") -> list[Line]:
    """One line a bar from ``bar``; ``words``: one letter a line."""
    return [Line(w, (bar + n) * 2.0 + 0.05, (bar + n) * 2.0 + 1.8, grade, stanza) for n, w in enumerate(words)]


def test_a_song_gets_intro_verses_choruses_and_outro():
    lines = block("abcd", 8, 0) + block("xyzw", 12, 1) + block("efgh", 16, 2) + block("xyzw", 20, 1) \
        + block("ij", 24, 3) + block("xyzw", 28, 1)
    got = sections(lines, GRID, phase=0)
    assert [(p.label, p.start_bar, p.end_bar) for p in got] == [
        ("intro", 0, 8), ("verse", 8, 12), ("chorus", 12, 16), ("verse", 16, 20), ("chorus", 20, 24),
        ("bridge", 24, 28), ("chorus", 28, 32), ("outro", 32, 64)]
    assert {p.certainty for p in got if p.lines} == {"sure"}


def test_a_block_that_leads_into_the_chorus_each_time_is_a_prechorus():
    lines = block("ab", 0, 0) + block("pq", 2, 1) + block("xy", 4, 2) + block("cd", 6, 3) + block("pq", 8, 1) \
        + block("xy", 10, 2) + block("xy", 12, 2)
    assert [p.label for p in sections(lines, GRID) if p.lines] == [
        "verse", "prechorus", "chorus", "verse", "prechorus", "chorus", "chorus"]


def test_a_short_rest_stays_in_its_part_and_a_long_one_is_instrumental():
    lines = block("ab", 0, 0) + block("cd", 3, 0) + block("ef", 20, 1)
    got = sections(lines, GRID)
    assert [(p.label, p.start_bar, p.end_bar) for p in got[:4]] == [
        ("verse", 0, 5), ("instrumental", 5, 20), ("verse", 20, 22), ("outro", 22, 64)]
    assert got[-1].label == "outro" and got[-1].end_bar == 64
    assert all(a.end_bar == b.start_bar for a, b in zip(got, got[1:]))


def test_without_stanzas_repeated_lines_find_the_chorus():
    lines = block("abcd", 0, None) + block("xyz", 4, None) + block("efgh", 7, None) + block("xyz", 11, None)
    assert [p.label for p in sections(lines, GRID) if p.lines] == ["verse", "chorus", "verse", "chorus"]


def test_a_pickup_belongs_to_the_next_bar_and_the_phase_pulls_one_bar():
    assert start_bar(7.4, GRID, None) == 4                  # 0.6 s before bar 4: a pickup
    assert start_bar(6.5, GRID, None) == 3
    assert start_bar(10.1, GRID, 0) == 4                    # first word in bar 5, the phrase starts at bar 4
    assert start_bar(12.1, GRID, 0) == 6                    # two bars off the phrase: left where it is sung


def test_the_phrase_phase_is_where_the_levels_change():
    drums = [-20.0 if (i + 2) // 4 % 2 else -8.0 for i in range(32)]
    phase, clear = phrase_phase([drums])
    assert phase == 2 and clear == 1.0
    assert phrase_phase([[-10.0] * 16]) == (0, 0.0)


def test_grades_add_up_and_no_lines_is_said():
    lines = block("abcd", 0, 0, "unsure") + block("efgh", 4, 1, "likely")
    assert [p.certainty for p in sections(lines, GRID) if p.lines] == ["unsure", "likely"]
    assert sections([], GRID)[0].certainty == "unsure"
    assert sections(lines, Grid(0, 120, 0)) == []


def test_borders_come_from_the_music_and_names_from_the_words():
    lines = block("abcd", 8, 0) + block("xyzw", 13, 1) + block("efgh", 24, 2) + block("xyzw", 28, 1)
    # the music changes at bar 8, 12 (one bar before the chorus is sung), 24, 28 and 40
    got = on_borders(lines, GRID, [8, 12, 24, 28, 40])
    assert [(p.label, p.start_bar, p.end_bar) for p in got] == [
        ("intro", 0, 8), ("verse", 8, 12), ("chorus", 12, 24), ("verse", 24, 28), ("chorus", 28, 40),
        ("outro", 40, 64)]
    assert got[2].certainty == "sure" and got[2].first_word_s == 26.05


def test_a_change_of_name_the_music_missed_is_marked_and_not_sure():
    lines = block("abcd", 0, 0) + block("xyzw", 8, 1) + block("efgh", 16, 2) + block("xyzw", 20, 1)
    got = on_borders(lines, GRID, [16])
    assert [(p.label, p.start_bar) for p in got if p.lines] == [("verse", 0), ("chorus", 8), ("verse", 16), ("chorus", 20)]
    assert got[1].certainty == "likely" and got[1].why == ("border from the words alone",)
