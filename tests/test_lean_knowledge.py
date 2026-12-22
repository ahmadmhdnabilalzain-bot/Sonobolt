"""The knowledge pool: every topic file is sound, and a judgement gets what bears on it (DJAI-513)."""
import re

import pytest

from djai.lean import knowledge as kn

GOOD = """[[entry]]
id = "drums.x"
stages = ["intro"]
symptoms = ["dull"]
when = "w"
unless = ""
do = "d"
because = "b"
listen_for = "l"
basis = "practice"
source = "s"
"""


def _topic(tmp_path, text):
    path = tmp_path / "drums.toml"
    path.write_text(text, encoding="utf-8")
    return kn.read_topic(path)


def test_every_topic_file_of_the_pool_is_sound():
    assert kn.pool()
    for e in kn.pool():
        assert re.match(r"https?://|DJAI-\d+|docs/", e.source), f"{e.id}: a source must be findable"


@pytest.mark.parametrize("old, new, says", [
    ('basis = "practice"', 'basis = "sure"', "unknown basis"), ('id = "drums.x"', 'id = "bass.x"', "start with the topic"),
    ('["dull"]', '["boring"]', "unknown stage or symptom"), ('do = "d"', 'do = ""', "empty"),
    ('do = "d"\n', "", "missing"), ('do = "d"', 'do = "d"\nweight = 3', "unknown field")])
def test_a_broken_entry_is_refused_by_name(tmp_path, old, new, says):
    assert _topic(tmp_path, GOOD)[0].topic == "drums"
    with pytest.raises(ValueError, match=says):
        _topic(tmp_path, GOOD.replace(old, new))


def test_a_look_up_gives_what_shares_most_symptoms_then_the_owners_word():
    found = kn.look_up("intro", ["phrase_out_of_step", "cut_phrase"])
    assert found[0].id == "intros.own-phrase-line"
    assert all({"phrase_out_of_step", "cut_phrase"} & set(e.symptoms) for e in found)
    bases = [kn.BASES.index(e.basis) for e in kn.look_up("intro", limit=99)]
    assert bases == sorted(bases)


def test_an_unknown_question_is_an_error_not_an_empty_answer():
    with pytest.raises(ValueError, match="nonsense"):
        kn.look_up("intro", "nonsense")
    with pytest.raises(ValueError, match="kitchen"):
        kn.look_up("kitchen")


def test_the_brief_names_each_entry_and_how_it_is_known():
    text = kn.brief(kn.look_up("intro", "too_full"))
    assert "[intros.melody-leaves-room] (owner; DJAI-505)" in text and "Unless:" in text
