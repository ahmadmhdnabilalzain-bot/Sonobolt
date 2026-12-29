"""Labelled published lyrics matched to the sung lines, on made-up words (DJAI-668)."""
from djai.lean.structure import labelled
from djai.lean.structure.parts import Grid, Line, Part

SHEET = """[Verse 1]
purple kettles hum
seven paper boats
Pre-Chorus:
backing vocalist
a lamp for the road
chorus
hold the silver rope
Music
[Chorus: somebody]
purple kettles hum
seven paper boats
[Outro]
purple kettles hum
seven paper boats
"""


def test_the_sheet_gives_blocks_singers_and_breaks():
    got = labelled.parse(SHEET)
    assert [(b.name, len(b.lines)) for b in got] == [("verse", 2), ("prechorus", 1), ("chorus", 1),
                                                     ("instrumental", 0), ("chorus", 2), ("outro", 2)]
    assert got[1].singer == "backing vocalist"
    assert labelled.parse("just words\nand more") == []
    assert [b.name for b in labelled.parse("المذهب\nقمر فوق البحر\nكوبليه 2\nنور على الماء")] == ["chorus", "verse"]


def test_the_same_words_take_the_name_of_their_place_in_the_order():
    blocks = labelled.parse(SHEET)
    a, b, c, d = "purple kettles hum", "seven paper boats", "a lamp for the road", "hold the silver rope"
    assert labelled.place_names([a, b, c, d, a, b, a, b], blocks) == [0, 0, 1, 2, 4, 4, 5, 5]
    assert labelled.place_names([a, b, a, b], blocks[:1] + blocks[4:]) == [0, 0, 1, 1]
    assert labelled.place_names([c, d, c, d], blocks) == [1, 2, 1, 2]          # sung twice over
    assert labelled.place_names(["something else entirely"], blocks) == [None]


def test_parts_are_renamed_cut_where_the_name_changes_and_kept_where_nothing_matches():
    words = ["purple kettles hum", "a lamp for the road", "hold the silver rope", "la la never written"]
    lines = [Line(w, at, at + 1, "sure") for w, at in zip(words, (2.0, 8.0, 12.0, 20.0))]
    parts = [Part("verse", 0, 8, (0, 1, 2), 2.0, "likely"), Part("chorus", 8, 12, (3,), 20.0, "likely"),
             Part("instrumental", 12, 16, (), None, "unsure")]
    got = labelled.apply(parts, lines, labelled.parse(SHEET), Grid(0.0, 120.0, 16))
    assert [(p.label, p.start_bar, p.end_bar, p.lines) for p in got] == [
        ("verse", 0, 4, (0,)), ("prechorus", 4, 6, (1,)), ("chorus", 6, 8, (2,)), ("chorus", 8, 12, (3,)),
        ("instrumental", 12, 16, ())]
    assert got[3].why[-1] == "not found in the published order" and got[0].why[-1] == "named by the published order"


def test_a_labelled_text_names_the_parts_of_a_record():
    from test_lean_structure_folder import GRID, LEVELS, SUNG, HOOK, VERSE, hear, voice

    from djai.lean.structure import folder

    sheet = "\n".join(["[Verse]", *VERSE, "[Pre-Chorus]", *HOOK, "[Verse]", "fig dice", "hid beg", "[Outro]", *HOOK])
    texts, blocks = folder.labelled_text(sheet, "test")
    got = folder.analyse(voice(), GRID, LEVELS, texts, hear(SUNG), published=blocks)
    assert [s["label"] for s in got["sections"] if s["lines"]] == ["verse", "prechorus", "verse", "outro"]
    assert folder.labelled_text("\n".join(VERSE), "test") == ([], [])
