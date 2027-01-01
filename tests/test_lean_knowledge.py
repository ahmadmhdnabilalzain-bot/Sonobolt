"""The knowledge pool: every topic file is sound, and a judgement gets what bears on it (DJAI-513)."""
import re
from pathlib import Path

import pytest

from djai.lean import knowledge as kn
from djai.lean.reason import rules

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
    assert "[intros.melody-leaves-room] (owner; DJAI-505, DJAI-531 and DJAI-013)" in text and "Unless:" in text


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


def test_craft_and_house_rules_can_be_asked_for_apart():
    everything = {e.id for e in kn.pool()}
    craft, house = ({line.split("]")[0][1:] for line in kn.catalogue(kind=k).splitlines()} for k in kn.KINDS)
    assert craft | house == everything and not craft & house and "transitions.regular-first" in house
    found = kn.look_up("mix", limit=999, styles=kn.STYLES, kind="craft")
    assert all(e.basis != "owner" for e in found) and "showcase.tone-play-how" in {e.id for e in found}
    with pytest.raises(ValueError, match="kitchen"):
        kn.look_up("mix", kind="kitchen")


def test_closed_and_live_craft_never_reaches_a_customers_mix_unasked():
    shut = {e.id for e in kn.pool() if e.closed or e.setting}
    assert {"showcase.quick-mix", "transitions.wedding-moments"} <= shut and "scratching.crab" not in shut
    for stage in set(kn.STAGES) - {"scratch"}:
        assert not shut & {e.id for e in kn.look_up(stage, limit=999, styles=kn.STYLES)}
    assert "House limit: Closed (DJAI-521" in kn.brief(kn.entries(["showcase.quick-mix"])[0])
    assert "closed for our mixes" in next(x for x in kn.catalogue().splitlines() if x.startswith("[showcase.quick-mix]"))


def test_the_craft_speaks_without_house_rules():
    for e in kn.pool():
        if e.kind == "craft":
            assert not re.search(r"DJAI-|\b(the|his) owner\b(?! unnoticed)", " ".join((e.when, e.unless, e.do, e.because, e.listen_for))), e.id


@pytest.mark.parametrize("line, says", [('setting = "moon"', "setting"), ('limit = "x"', "only craft")])
def test_a_limit_belongs_to_craft_and_a_setting_is_live(tmp_path, line, says):
    text = GOOD.replace("practice", "owner") if "limit" in line else GOOD
    with pytest.raises(ValueError, match=says):
        _topic(tmp_path, text + line + "\n")


def test_an_entry_on_one_witness_says_so():
    one, more = (next(e for e in kn.pool() if e.kind == "craft" and (e.witnesses == 1) is w) for w in (True, False))
    assert f"({one.basis}, one source; " in kn.brief([one]) and "one source" not in kn.brief([more])
    assert all(e.witnesses or (e.basis == "judgement" and e.own) for e in kn.pool())


def test_what_is_our_own_is_told_apart_from_the_source():
    entry = next(e for e in kn.pool() if e.own and e.kind == "craft")
    assert f"Our own, not the source's: {entry.own}" in kn.brief([entry]) and "Our own" in kn.review_brief([entry])


def test_the_reserved_sites_are_not_cited():
    for e in kn.pool():
        assert not re.search(r"mixmag\.|mixedinkey\.|crossfader\.co\.uk", e.source + e.because), e.id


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
    assert "DJAI-555" in known["scratching.off-until-approved"].source and "No quota" in known["scratching.off-until-approved"].do
    assert "exactly 8 bars" in known["intros.eight-bars-then-voice"].do
    assert "2 minutes" in known["sets.two-minutes-a-song"].do


# --- how he thinks, and worked examples
SHOW_FACTS = {"minutes", "genres", "same_word", "lone_notes", "same_key", "two_copies", "voice_clean", "peaked_early", "clean", "flat_out", "gap_bpm"}
INTRO_FACTS = {"own_drums", "kick_heard", "opening_bars", "styles"}
REMIX_FACTS = {"bpm", "target", "feel", "styles", "quarter_tones", "free_time_opening", "voice_clean", "hook_sure", "chords_sure"}
JOIN = dict(a="a", b="b", gap_pct=1.0, gap_bpm=1.0, relation="direct", same_meter=True, exit_line_clean=True, b_has_line=True, pickup_s=0.0,
            entry_db=0.0, entry_peak_db=0.0, hook_at_entry=False, a_has_kick=True, hold="vocal", stems_drop_db=12.0, a_bars=32,
            b_bars=32, tempo_trusted=True)


def _one_case(fits):
    """Facts in the middle of what an example asks for."""
    fits = {k: w[-1] if not isinstance(w, bool) and isinstance(w[0], list) else w for k, w in fits.items()}
    return {k: w if isinstance(w, bool) else w[0] if isinstance(w[0], str) else (w[0] + w[1]) / 2 for k, w in fits.items()}


@pytest.mark.parametrize("step", kn.STEPS)
def test_every_worked_example_rests_on_entries_and_is_found_by_its_facts(step):
    ids = {e.id for e in kn.pool()}
    allowed = {"mix": set(rules.JoinFacts.__dataclass_fields__), "set": {*kn.SYMPTOMS, "songs", "styles"},
               "intro": {*kn.SYMPTOMS, *kn.CHECKS, *INTRO_FACTS}, "showcase": SHOW_FACTS, "remix": REMIX_FACTS}[step]
    found = kn._examples(step)
    assert len(found) >= 8 and len({x.id for x in found}) == len(found)
    for x in found:
        assert set(x.entries) <= ids and set(x.fits) <= allowed and x.id.startswith(step + "."), x.id
        assert x in kn.examples(step, _one_case(x.fits), limit=99), x.id


def test_a_worked_example_never_picks_what_the_rulebook_refuses():
    for x in kn._examples("mix"):
        case = _one_case(x.fits)
        if case.get("hold") == "none":
            case["hold"] = None
        case.setdefault("gap_pct", case.get("gap_bpm", 1.0))
        refused = rules.decide(rules.JoinFacts(**{**JOIN, **case})).refused
        assert x.pick not in refused, f"{x.id}: {refused.get(x.pick)}"
        if x.pick.startswith("regular"):
            assert "long_blend" not in refused, x.id


def test_an_example_is_not_offered_on_a_fact_nobody_measured():
    assert "intro.no-drums-no-kick" in [x.id for x in kn.examples("intro", {"own_drums": False, "kick_heard": False})]
    assert kn.examples("intro", {"own_drums": False}) == kn.examples("intro", {"own_drums": False, "kick_heard": None}) == []
    with pytest.raises(ValueError, match="kitchen"):
        kn.examples("kitchen", {})


def test_a_situation_opens_the_entries_its_examples_rest_on_first():
    found, opened = kn.for_situation("set", {"set_sameness": True, "songs": 9}, ["set_sameness"], limit=8)
    assert found[0].id == "set.same-singer" and [e.id for e in opened][:2] == list(found[0].entries) and len(opened) == 8
    text = kn.lessons(found)
    assert found[0].pick in text and found[0].turns_on in text and "Another pick if" in text
    assert kn.for_situation("set", {}) == ([], [])


def test_the_mentality_is_short_enough_to_be_read_every_time():
    assert 800 < len(kn.mentality()) < 2500


def test_a_source_that_was_not_opened_says_so_and_never_stands_as_a_standard():
    extracts = [e for e in kn.pool() if "(search extract)" in e.source]
    assert extracts and all(e.basis != "standard" and "http" in e.source for e in extracts)


def test_a_page_nobody_could_open_leaves_only_our_own_judgement():
    unread = [e for e in kn.pool() if "(not readable)" in e.source]
    assert unread and all(e.basis == "judgement" and e.own and e.witnesses == 0 for e in unread)


def test_what_the_first_mixes_allow_is_said_once_and_only_beside_craft_about_joins():
    cut, house = kn.entries(["transitions.cut-on-the-one"])[0], kn.entries(["transitions.regular-first"])[0]
    assert kn.brief(cut * 2).count(kn.FIRST_MIXES) == 1 and kn.FIRST_MIXES not in kn.brief(house)
    assert not any(e.limit.startswith("Only where the regular transition cannot be played") for e in kn.pool())


def test_what_is_expected_is_read_first_and_no_scratch_has_a_length_limit():
    from djai.lean.booth import dj

    for competition in (True, False):
        text = dj.whole_pool(competition)
        assert text.startswith("WHAT IS EXPECTED OF YOU") and text.index("[expected.") < text.index("WHAT THE PROFESSION KNOWS")
        assert all(text.count(f"[{e.id}] (") == 1 for e in kn.dj_pool())
    known = {e.id: e for e in kn.pool()}
    pool = " ".join(" ".join((e.unless, e.do, e.limit)) for e in kn.pool() if e.topic in ("expected", "scratching"))
    assert not re.search(r"1\.5 to 2 seconds|up to 3\.7", pool)                       # no limit on a scratch's length (28 December 2026)
    assert "2 seconds or 20" in known["scratching.short-build-into-the-one"].because
    assert all("listened" in e.own or "by ear" in e.own for e in kn.pool() if e.topic == "expected" and e.basis == "measured")
