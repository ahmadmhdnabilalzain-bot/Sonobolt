"""The knowledge pool: every topic file is sound, and a judgement gets what bears on it (DJAI-513)."""
import re
from pathlib import Path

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
    assert found[0].basis == "owner" and {"phrase_out_of_step", "cut_phrase"} <= set(found[0].symptoms)
    assert "intros.own-phrase-line" in [e.id for e in found[:3]]
    assert all({"phrase_out_of_step", "cut_phrase"} & set(e.symptoms) for e in found)
    bases = [kn.BASES.index(e.basis) for e in kn.look_up("intro", limit=99)]
    assert bases == sorted(bases)


def test_advice_for_one_kind_of_song_comes_only_when_that_kind_is_named():
    def ids(*styles):
        return {e.id for e in kn.look_up("intro", limit=999, styles=styles)}

    assert not [i for i in ids() if i.startswith("genres.")]
    assert "genres.trap-added-drums" in ids("trap") and "genres.arabic-pitch" not in ids("trap")
    assert {"genres.khaleeji-three-three-two", "genres.arabic-pitch"} <= ids("khaleeji")      # Khaleeji is Arabic too
    assert "genres.khaleeji-three-three-two" not in ids("arabic")
    with pytest.raises(ValueError, match="polka"):
        kn.look_up("intro", styles="polka")


def test_an_unknown_question_is_an_error_not_an_empty_answer():
    with pytest.raises(ValueError, match="nonsense"):
        kn.look_up("intro", "nonsense")
    with pytest.raises(ValueError, match="kitchen"):
        kn.look_up("kitchen")


def test_the_brief_names_each_entry_and_how_it_is_known():
    text = kn.brief(kn.look_up("intro", "too_full"))
    assert "[intros.melody-leaves-room] (owner; DJAI-505 and DJAI-013)" in text and "Unless:" in text


def test_the_reviewer_gets_what_to_listen_for_and_the_cases_not_what_was_to_be_done():
    entry = kn.entries(["scratching.level"])[0][0]
    text = kn.review_brief([entry])
    assert entry.listen_for in text and entry.cases[0] in text and entry.unless in text and entry.do not in text


def test_catalogue_puts_every_entry_in_reach():
    whole = kn.catalogue()
    assert all(f"[{e.id}]" in whole for e in kn.pool())
    for stage in kn.STAGES:
        listed = {line.split("]")[0][1:] for line in kn.catalogue(stage).splitlines() if line.startswith("[")}
        assert listed == {e.id for e in kn.pool() if stage in e.stages}
    with pytest.raises(ValueError):
        kn.catalogue("no such stage")


def test_entries_opens_what_was_named_and_reports_invented_ids():
    first, second = kn.pool()[:2]
    found, unknown = kn.entries([second.id, "made.up", first.id, second.id])
    assert found == [second, first] and unknown == ["made.up"]
    assert len(kn.entries([e.id for e in kn.pool()], limit=5)[0]) == 5


# --- the pool against the owner's ledger (docs/KNOWLEDGE-AUDIT-20261227.md; how to keep it: docs/KNOWLEDGE-POOL.md)
DOCS = Path(__file__).resolve().parent.parent / "docs"
AUDIT = (DOCS / "KNOWLEDGE-AUDIT-20261227.md").read_text(encoding="utf-8")
CURRENT = {m[1]: m[2].split(", ") for m in re.finditer(r"^\| (DJAI-\d+) \| [^|]+ \| [^|]+ \| ([^|]+) \|$", AUDIT, re.M)}
REPLACED = {m[1] for m in re.finditer(r"^\| (DJAI-\d+) \| [^|]+ \|$", AUDIT, re.M)}


def _rows(entry):
    return set(re.findall(r"DJAI-\d+", entry.source))


def test_every_current_musical_rule_of_the_owner_is_carried_by_an_entry():
    known = {e.id: e for e in kn.pool()}
    assert len(CURRENT) > 100 and not CURRENT.keys() & REPLACED
    for rule, ids in CURRENT.items():
        assert ids and all(i in known and rule in _rows(known[i]) for i in ids), f"{rule}: {ids}"


def test_no_entry_rests_only_on_a_rule_that_was_replaced():
    assert len(REPLACED) > 10
    for e in kn.pool():
        assert not _rows(e) or _rows(e) - REPLACED or "http" in e.source or "docs/" in e.source, e.id
        assert e.basis != "owner" or _rows(e) - REPLACED, f"{e.id}: on the owner's word, but no row of his that still holds"


def test_every_source_in_this_repository_exists():
    ledger = set(re.findall(r"^\| (DJAI-\d+) \|", (DOCS / "USER-REQUIREMENTS-LEDGER.md").read_text(encoding="utf-8"), re.M))
    for e in kn.pool():
        assert _rows(e) <= ledger, e.id
        assert all((DOCS.parent / path).is_file() for path in re.findall(r"docs/[\w./-]+\.md", e.source)), e.id


def test_every_stage_a_decision_uses_has_entries_and_every_symptom_an_answer():
    for stage in kn.STAGES:
        assert len(kn.look_up(stage, limit=999, styles=kn.STYLES)) >= 10, stage
    for symptom in kn.SYMPTOMS:
        assert any(symptom in e.symptoms for e in kn.pool()), symptom


@pytest.mark.parametrize("symptom", ["set_flat", "set_fatigue", "set_sameness", "wrong_neighbour", "tempo_gap", "weak_opening",
                                     "weak_ending", "energy_drop"])
def test_a_planned_order_gets_advice_about_the_set(symptom):
    assert any(e.topic in ("sets", "songs") for e in kn.look_up("set", symptom))


def test_the_latest_word_leads_where_rules_changed():
    assert kn.look_up("mix", "bass_clash")[0].basis == "owner"
    known = {e.id: e for e in kn.pool()}
    assert "all 8 bars" in known["groove.one-bass-swap-on-a-phrase"].do
    assert "Do not play one in a customer's mix" in known["scratching.off-until-approved"].do
    assert "exactly 8 bars" in known["intros.eight-bars-then-voice"].do
    assert "2 minutes" in known["sets.two-minutes-a-song"].do
