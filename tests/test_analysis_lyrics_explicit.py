"""PR-8: lyrics record, explicit matcher, word list and policy (analysis_record/1). Synthetic ASR words only.

Offensive test strings are not written here: they come from the list file (``_terms``) and are picked by the
property they need (verb, exact, category, context rule), so this file stays readable. The innocent look-alikes
(Scunthorpe-type words, ordinary uses of ambiguous words) are written out because they are ordinary words.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from djai.lean.analysis import explicit, lyrics_record, record, schema
from djai.lean.analysis.explicit import load_policy, load_wordlist, lookup

LISTS = Path(explicit.WORDLIST_DIR)


def _raw() -> list[tuple[str, str, list, dict]]:
    """(term, category, plain flags, {"needs": [...], "unless": [...]}) for every list line."""
    out = []
    for ln in (LISTS / "en.txt").read_text(encoding="utf-8").splitlines():
        if not ln.strip() or ln.startswith("#"):
            continue
        parts = [p.strip() for p in ln.split("|")]
        flags = [f.strip() for p in parts[2:] for f in p.split(",") if f.strip()]
        ctx = {k: f[len(k) + 1:].split("/") for f in flags for k in ("needs", "unless") if f.startswith(k + ":")}
        out.append((parts[0], parts[1], [f for f in flags if ":" not in f], ctx))
    return out


def _terms(category=None, has=(), lacks=(), ctx=None):
    return [t for t, cat, fl, c in _raw()
            if "phrase" not in fl and (category is None or cat == category) and set(has) <= set(fl) and not set(lacks) & set(fl)
            and (ctx is None or bool(c) == ctx)]


def _w(texts, start=0.0, step=0.4, lang=None):
    """Synthetic ASR words with ids and times, as ``lyrics_record.build`` would give them."""
    words = []
    for i, t in enumerate(texts):
        w = {"id": i, "text": t, "start_s": round(start + i * step, 3), "end_s": round(start + i * step + 0.3, 3),
             "p": 0.9, "explicit": False}
        if lang:
            w["lang"] = lang
        words.append(w)
    return words


def _find(texts, **kw):
    return explicit.find(_w(texts), **kw)


EN_VERB = _terms(has={"verb"})[0]
EN_PLAIN = _terms("profanity", lacks={"verb", "exact", "fuzzy"}, ctx=False)[0]
EN_EXACT = next(t for t in _terms(has={"exact"}, ctx=False) if t + "s" not in _terms())
EN_SLUR = _terms("slur", lacks={"exact"})[0]
CATEGORIES = ["profanity", "slur", "religious_expletive", "sexual", "drug_alcohol", "lgbt"]


def _ctx_entry(category=None, kind="needs"):
    for t, cat, _fl, c in _raw():
        if kind in c and (category is None or cat == category):
            return t, c
    raise AssertionError("no such entry")


# ------------------------------------------------------------------ the list and the policy
def test_every_listed_term_matches_itself():
    assert load_wordlist("en").entries
    for term, _cat, fl, _ctx in _raw():
        if "phrase" in fl:
            assert _find(term.split()), term
        else:
            assert lookup(term) is not None


def test_list_hygiene_categories_and_no_arabic_list():
    wl = load_wordlist("en")
    terms = [e.term for e in wl.entries]
    assert len(terms) == len(set(terms)), "duplicate entries after normalisation"
    actions = load_policy().actions
    for term, cat, _fl, _ctx in _raw():
        assert cat in actions, f"category {cat!r} of a list entry is missing from policy.json"
        assert explicit.script_lang(term) == "en" and ((" " in term) == ("phrase" in _fl))
    assert {cat for _t, cat, *_ in _raw()} >= set(CATEGORIES)
    assert not (LISTS / "ar.txt").exists() and explicit.LANGS == ("en",)


def test_policy_is_a_table_of_trim_or_keep_and_violence_is_kept():
    p = load_policy()
    assert p.version == "policy-v1" and set(p.actions.values()) <= {"trim", "keep"}
    assert p.actions["violence"] == "keep"
    assert all(p.actions[c] == "trim" for c in CATEGORIES)
    assert not any(cat == "violence" for _t, cat, *_ in _raw()), "violence has no entries"


def test_list_versions_and_hashes_are_recorded():
    text = (LISTS / "en.txt").read_text(encoding="utf-8")
    wl = load_wordlist("en")
    assert wl.version == "en-v1"
    assert wl.sha256 == hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()
    raw = (LISTS / "policy.json").read_text(encoding="utf-8")
    assert load_policy().sha256 == hashlib.sha256(raw.encode("utf-8")).hexdigest()


def test_readme_records_source_licence_and_date_of_every_list_file():
    readme = (LISTS / "SOURCES.md").read_text(encoding="utf-8")
    for f in sorted(p.name for p in LISTS.glob("*.txt")):
        row = next((ln for ln in readme.splitlines() if ln.startswith(f"| `{f}`")), None)
        assert row, f"{f} has no row in SOURCES.md"
        cells = [c.strip() for c in row.strip("|").split("|")]
        assert len(cells) == 7 and all(cells), "version, entries, source, licence, status, date"
        assert cells[6].endswith("2026")
    assert "CC BY 4.0" in readme and "none of its entries were copied" in readme
    assert "arabic_song_clean_by_policy" in readme and "coordinator's call" in readme
    assert not (LISTS / "README.md").exists()
    for word in ("dick", "pussy", "chink", "gay", "weed"):
        assert word in readme and "ambiguous, kept" in readme


# ------------------------------------------------------------------ English matching
def test_whole_word_match_with_times_category_and_unfilled_aligned_fields():
    hits = _find(["we", "going", EN_PLAIN, "tonight"])
    assert len(hits) == 1
    h = hits[0]
    assert h["word_ids"] == [2] and h["term_id"] == f"en:{EN_PLAIN}" and h["lang"] == "en"
    assert (h["start_s"], h["end_s"]) == (0.8, 1.1) and h["list"] == "en-v1"
    assert h["category"] == "profanity" and h["action"] == "trim"
    assert h["aligned_start_s"] is None and h["aligned_end_s"] is None and h["time_source"] == "asr"


def test_case_punctuation_and_accents_are_ignored():
    for variant in (EN_PLAIN.upper(), EN_PLAIN.capitalize() + ",", "(" + EN_PLAIN + ")!", EN_PLAIN + "?"):
        assert _find([variant]), variant
    assert lookup("fücking") is not None


def test_inflections_of_verbs_and_plurals():
    for suffix in ("s", "ed", "ing", "in", "er", "ers"):
        assert lookup(EN_VERB + suffix), suffix
    assert lookup(EN_VERB + "in'")
    assert lookup(EN_PLAIN + "s") and lookup(EN_PLAIN + "es")
    assert lookup(EN_EXACT) and EN_EXACT + "s" not in load_wordlist("en").forms


def test_stretched_letters_in_singing_still_match():
    stretched = EN_PLAIN[0] + EN_PLAIN[1] * 4 + EN_PLAIN[2:]
    assert lookup(stretched)
    assert not lookup("heeello") and not lookup("loooove")


def test_fuzzy_only_for_entries_flagged_fuzzy_and_long_terms():
    fuzzy = _terms(has={"fuzzy"})
    assert fuzzy and all(len(t) >= explicit.FUZZY_MIN_LEN for t in fuzzy)
    t = fuzzy[0]
    assert lookup(t[:4] + t[5:]) and lookup(t[:3] + "x" + t[4:])
    assert not lookup(t[:4] + t[6:])
    plain_long = next(t for t in _terms(lacks={"fuzzy", "verb", "exact"}, ctx=False) if len(t) >= 7)
    assert not lookup(plain_long[:-1] + "q")


@pytest.mark.parametrize("word", ["Scunthorpe", "assassin", "classic", "passage", "cocktail", "peacock", "Dickens",
                                  "cocker", "shiitake", "analysis", "bassist", "Essex", "glass", "assume",
                                  "hello", "therapist", "pussycat", "Hancock", "title", "grape", "bitcoin",
                                  "shell", "hellish", "drugstore", "winery", "beersé", "gayle", "pottery",
                                  "joints", "coker", "weedy"])
def test_innocent_words_that_contain_list_strings_do_not_match(word):
    assert _find(["the", word, "song"]) == []


def test_no_substring_matching_for_any_term():
    for term in _terms(lacks={"fuzzy"}):
        for variant in ("zq" + term, term + "xq", "un" + term + "ly"):
            assert not lookup(variant), variant


def test_contractions_do_not_create_listed_words_and_possessives_still_match():
    assert _find(["who're", "you", "calling"]) == []
    assert _find([EN_PLAIN + "'s"])
    assert _find(["don't", "stop"]) == []


# ------------------------------------------------------------------ categories and the policy table
@pytest.mark.parametrize("category", CATEGORIES)
def test_every_category_has_a_term_that_is_found_in_a_plain_line(category):
    term = _terms(category, ctx=False)[0]
    hit = _find(["so", term, "now"])[0]
    assert hit["category"] == category


def test_policy_table_switches_a_category_off_and_unknown_categories_default_to_trim():
    term = _terms("drug_alcohol", ctx=False)[0]
    assert _find([term])
    assert _find([term], policy={**load_policy().actions, "drug_alcohol": "keep"}) == []
    assert _find([term], policy={})[0]["action"] == "trim"
    other = _terms("profanity", ctx=False)[0]
    assert _find([other], policy={**load_policy().actions, "drug_alcohol": "keep"})


def test_a_kept_category_is_not_flagged_by_apply(monkeypatch):
    term = _terms("drug_alcohol", ctx=False)[0]
    block = lyrics_record.build(Ctx({"model": "m", "language": "en", "words": [
        {"word": term, "start": 1.0, "end": 1.3, "p": 0.9}]}))
    assert explicit.apply(None, block)["explicit"] is True
    pol = explicit.Policy("policy-test", "0" * 64, {**load_policy().actions, "drug_alcohol": "keep"})
    monkeypatch.setattr(explicit, "load_policy", lambda: pol)
    assert explicit.apply(None, block)["explicit"] is False


# ------------------------------------------------------------------ context rules
def test_needs_context_flags_the_word_only_near_a_context_word():
    term, ctx = _ctx_entry("drug_alcohol")
    near = ctx["needs"][0]
    assert _find([near, "all", term]) and _find([term, "and", near])        # within 3 words, either side
    assert _find([term, "and", "the", "garden"]) == []                       # ordinary use, no context
    assert _find([near, "a", "b", "c", term]) == []                          # too far away
    assert _find([near]) == []                                               # the context word itself is not cut


@pytest.mark.parametrize("words", [["pulling", "weed", "in", "the", "garden"], ["a", "joint", "venture"],
                                   ["cola", "and", "coke", "zero"], ["a", "blunt", "answer"], ["the", "pot", "of", "gold"],
                                   ["a", "crack", "in", "the", "wall"], ["the", "gay", "apparel"],
                                   ["a", "queer", "feeling"], ["the", "donkey", "ass"], ["burning", "in", "hell"]])
def test_ordinary_uses_of_ambiguous_words_are_left_alone(words):
    assert _find(words) == []


def test_unless_context_blocks_the_ordinary_sense_only():
    term, ctx = _ctx_entry("lgbt", kind="unless")
    assert _find(["I", "am", term])
    assert _find([ctx["unless"][0], "and", term]) == []


def test_ambiguous_drug_words_are_flagged_with_their_context():
    for words in (["smoking", "weed", "tonight"], ["snort", "the", "coke"], ["roll", "a", "joint"],
                  ["popping", "pills"]):
        assert _find(words), words


def test_listed_words_are_not_cut_by_the_context_words_themselves():
    hits = _find(["smoking", "weed", "tonight"])
    assert [h["word_ids"] for h in hits] == [[1]]


# ------------------------------------------------------------------ splits and spans
def test_asr_split_word_is_joined_and_reported_as_one_span():
    term = next(t for t in _terms(lacks={"exact", "fuzzy"}, ctx=False) if len(t) >= 8)
    a, b = term[:len(term) // 2], term[len(term) // 2:]
    words = _w(["no", a, b, "more"], start=5.0, step=0.31)
    hits = explicit.find(words)
    assert len(hits) == 1 and hits[0]["word_ids"] == [1, 2] and hits[0]["term_id"] == f"en:{term}"
    assert hits[0]["start_s"] == words[1]["start_s"] and hits[0]["end_s"] == words[2]["end_s"]


def test_a_gap_between_two_tokens_prevents_a_join():
    term = next(t for t in _terms(lacks={"exact", "fuzzy"}, ctx=False) if len(t) >= 8)
    assert explicit.find(_w([term[:len(term) // 2], term[len(term) // 2:]], step=1.0)) == []


def test_join_is_refused_when_both_parts_are_ordinary_short_words():
    assert not explicit._joinable("pen", "is") and not explicit._joinable("is", "it")
    assert explicit._joinable("sh", "it") and explicit._joinable("bit", "ch")


def test_a_word_already_matched_alone_is_not_consumed_by_a_join():
    assert [h["word_ids"] for h in explicit.find(_w([EN_PLAIN, EN_PLAIN], step=0.31))] == [[0], [1]]


def test_span_has_exactly_the_documented_fields():
    span = _find([EN_PLAIN])[0]
    assert set(span) == {"word_ids", "start_s", "end_s", "aligned_start_s", "aligned_end_s", "time_source",
                         "term_id", "lang", "list", "category", "action"}


# ------------------------------------------------------------------ Arabic songs are clean by policy
AR_WORDS = ["يا", "حبيبي", "قلبي", "عيونك"]


def test_arabic_share_and_song_decision():
    assert explicit.arabic_share(_w(AR_WORDS)) == 1.0
    assert explicit.arabic_share([]) == 0.0 and explicit.arabic_share(_w(["...", "123"])) == 0.0
    assert explicit.is_arabic_song(_w(AR_WORDS + ["baby"]))                      # 4 of 5
    assert not explicit.is_arabic_song(_w(AR_WORDS[:2] + ["baby", "baby"]))      # exactly half is not "mainly"
    assert not explicit.is_arabic_song(_w(["love", "me"]))


def test_a_mainly_arabic_song_is_explicit_false_with_the_policy_reason_even_with_english_words():
    block = lyrics_record.build(Ctx({"model": "m", "language": "ar", "words": [
        {"word": w, "start": float(i), "end": i + 0.3, "p": 0.9} for i, w in enumerate(AR_WORDS + [EN_PLAIN])]}))
    out = explicit.apply(None, block)
    assert out["explicit"] is False and out["explicit_spans"] == []
    assert out["explicit_reason"] == "arabic_song_clean_by_policy"
    assert not any(w["explicit"] for w in out["words"])


def test_an_english_song_with_a_few_arabic_words_still_gets_the_english_matcher():
    block = lyrics_record.build(Ctx({"model": "m", "language": "en", "words": [
        {"word": w, "start": float(i), "end": i + 0.3, "p": 0.9}
        for i, w in enumerate(["baby", EN_PLAIN, AR_WORDS[0], "tonight", "again"])]}))
    out = explicit.apply(None, block)
    assert out["explicit"] is True and "explicit_reason" not in out


def test_no_arabic_word_is_ever_matched():
    assert _find(AR_WORDS + ["كس"]) == []


# ------------------------------------------------------------------ apply() and lyrics_record.build
ASR = {"model": "faster-whisper-large-v3-turbo", "language": "en", "language_probability": 0.97,
       "words": [{"word": "hey", "start": 1.0, "end": 1.2, "p": 0.9},
                 {"word": "baby", "start": 1.3, "end": 1.6, "p": 0.8},
                 {"word": EN_PLAIN, "start": 3.0, "end": 3.3, "p": 0.6},
                 {"word": _terms("sexual", ctx=False)[0], "start": 4.0, "end": 4.4, "p": 0.7}]}


class Ctx:
    def __init__(self, asr):
        self.asr = asr


def test_build_makes_ids_times_and_languages_from_the_asr_words():
    block = lyrics_record.build(Ctx({**ASR, "words": ASR["words"][:2] + [
        {"word": AR_WORDS[0], "start": 2.0, "end": 2.4, "p": 0.7}]}))
    assert block["language"] == "en" and block["model"] == "faster-whisper-large-v3-turbo"
    assert [w["id"] for w in block["words"]] == [0, 1, 2]
    assert [w["lang"] for w in block["words"]] == ["en", "en", "ar"]
    assert block["words"][2] == {"id": 2, "text": AR_WORDS[0], "start_s": 2.0, "end_s": 2.4, "p": 0.7,
                                 "explicit": False, "lang": "ar"}
    assert block["explicit"] is False and block["clean"]["available"] is False


def test_build_sorts_skips_bad_entries_and_drops_caption_hallucinations():
    asr = {"model": "m", "language": "en", "words": [
        {"word": "b", "start": 2.0, "end": 1.5}, {"word": "a", "start": 1.0, "end": 1.2},
        {"word": "", "start": 3.0, "end": 3.1}, {"word": "x", "start": "?", "end": 4.0}, "junk",
        {"word": "thanks", "start": 50.0, "end": 50.2}, {"word": "for", "start": 50.3, "end": 50.4},
        {"word": "watching", "start": 50.5, "end": 50.9}]}
    block = lyrics_record.build(Ctx(asr))
    assert [w["text"] for w in block["words"]] == ["a", "b"]
    assert block["words"][1]["end_s"] >= block["words"][1]["start_s"] and block["words"][0]["p"] is None


def test_build_without_asr_is_not_run_and_with_no_words_says_so():
    assert lyrics_record.build(None)["status"] == "not_run"
    assert lyrics_record.build(Ctx(None))["status"] == "not_run"
    assert lyrics_record.build(Ctx({"words": "oops"}))["status"] == "not_run"
    empty = lyrics_record.build(Ctx({"model": "m", "language": "en", "words": []}))
    assert empty["words"] == [] and any("no words" in x for x in empty["limits"])


def test_build_notes_a_song_language_the_list_does_not_cover():
    block = lyrics_record.build(Ctx({"model": "m", "language": "fr", "words": []}))
    assert any("English words only" in x for x in block["limits"])


def test_apply_flags_words_spans_and_hashes_without_mutating_the_input():
    block = lyrics_record.build(Ctx(ASR))
    before = json.dumps(block, sort_keys=True)
    out = explicit.apply(None, block)
    assert json.dumps(block, sort_keys=True) == before
    assert out["explicit"] is True
    assert [w["explicit"] for w in out["words"]] == [False, False, True, True]
    assert [s["word_ids"] for s in out["explicit_spans"]] == [[2], [3]]
    assert (out["explicit_spans"][0]["start_s"], out["explicit_spans"][0]["end_s"]) == (3.0, 3.3)
    assert set(out["wordlists"]) == {"en", "policy"} and out["wordlists"]["en"].startswith("en-v1 sha256:")
    assert out["wordlists"]["policy"].startswith("policy-v1 sha256:")
    assert explicit.apply(None, out)["limits"] == out["limits"], "limits are not duplicated on a second run"


def test_apply_on_clean_lyrics_says_false_and_on_nothing_says_false():
    clean = lyrics_record.build(Ctx({"model": "m", "language": "en", "words": [
        {"word": "love", "start": 1.0, "end": 1.4, "p": 0.9}]}))
    out = explicit.apply(None, clean)
    assert out["explicit"] is False and out["explicit_spans"] == [] and "explicit_reason" not in out
    assert explicit.apply(None, {"words": []})["explicit"] is False


def test_apply_reports_a_failed_marker_when_the_list_cannot_be_read(monkeypatch):
    explicit.clear_caches()
    monkeypatch.setattr(explicit, "WORDLIST_DIR", LISTS / "missing")
    try:
        out = explicit.apply(None, {"words": []})
    finally:
        explicit.clear_caches()
    assert out["explicit"] == {"status": "failed", "reason": "word list unavailable"}
    assert str(LISTS) not in json.dumps(out)


# ------------------------------------------------------------------ the assembled record
def _track(tmp_path, asr):
    d = tmp_path / "01"
    d.mkdir()
    (d / "analysis.json").write_text(json.dumps({"source": {"sha256": "ab" * 32, "duration_s": 120.0,
                                                            "sample_rate": 44100},
                                                 "lyrics": {"model": "faster-whisper-large-v3-turbo",
                                                            "language": asr["language"]}}), encoding="utf-8")
    (d / "asr.json").write_text(json.dumps(asr, ensure_ascii=False), encoding="utf-8")
    return d


def test_assembled_record_with_asr_is_valid_and_carries_the_lyrics_block(tmp_path):
    rec = record.assemble(_track(tmp_path, ASR))
    assert schema.validate(rec) == [] and schema.leaks(rec) == []
    lyr = rec["lyrics"]
    assert lyr["explicit"] is True and len(lyr["explicit_spans"]) == 2
    assert lyr["clean"]["available"] is True and lyr["clean"]["edited_spans"] == 2        # PR-9: censor spans planned
    assert "lyrics_not_run" not in rec["qa"]["flags"]


def test_assembled_record_for_an_arabic_song_is_valid_and_clean(tmp_path):
    asr = {"model": "m", "language": "ar", "words": [
        {"word": w, "start": float(i), "end": i + 0.3, "p": 0.9} for i, w in enumerate(AR_WORDS)]}
    rec = record.assemble(_track(tmp_path, asr))
    assert schema.validate(rec) == []
    assert rec["lyrics"]["explicit"] is False and rec["lyrics"]["explicit_reason"] == "arabic_song_clean_by_policy"


def test_assembled_record_without_asr_degrades_to_not_run(tmp_path):
    d = tmp_path / "02"
    d.mkdir()
    rec = record.assemble(d)
    assert rec["lyrics"]["status"] == "not_run" and "asr_cache_missing" in rec["qa"]["flags"]


# ------------------------------------------------------------------ religious expletives are phrases only
PHRASES = [t for t, _c, fl, _x in _raw() if "phrase" in fl]


def test_religious_expletives_are_fixed_phrases_never_single_words():
    assert {"oh my god", "god damn", "jesus christ", "for god's sake", "for christ's sake", "swear to god",
            "christ almighty", "oh lord"} <= set(PHRASES)
    for single in ("god", "jesus", "christ", "lord", "damn", "damned", "hell", "dammit"):
        assert _find(["oh", "well", single, "and", "so"]) == [], single
        assert _find(["what", "the", single]) == [], single
    assert not any(c == "religious_expletive" and " " not in t and t not in ("omg", "goddamn", "goddamnit", "goddammit")
                   for t, c, *_ in _raw())


@pytest.mark.parametrize("phrase", PHRASES)
def test_each_phrase_is_one_span_over_all_its_words(phrase):
    words = phrase.split()
    hits = _find(["so", *words, "now"])
    assert len(hits) == 1 and hits[0]["word_ids"] == list(range(1, 1 + len(words)))
    assert hits[0]["term_id"] == "en:" + " ".join(explicit.normalize_en(w) for w in words)
    assert hits[0]["category"] == "religious_expletive"
    assert (hits[0]["start_s"], hits[0]["end_s"]) == (0.4, round(0.4 * len(words) + 0.3, 3))


def test_phrases_match_with_case_punctuation_and_possessive_apostrophes():
    assert _find(["Oh,", "my", "God!"]) and _find(["OMG"]) and _find(["For", "God\u2019s", "sake"])
    assert _find(["Goddamn"]) and _find(["god-damn"])


def test_a_phrase_needs_all_its_words_in_order_and_adjacent():
    assert _find(["oh", "my", "love"]) == [] and _find(["my", "god", "oh"]) == []
    assert _find(["jesus", "loves", "christ"]) == [] and _find(["swear", "on", "god"]) == []
    assert _find(["oh", "lord", "have", "mercy"])        # "oh lord" as an exclamation is the listed phrase
    assert _find(["the", "lord", "is", "my", "shepherd"]) == [] and _find(["jesus", "loves", "me"]) == []


def test_sex_sexy_sexual_are_not_trimmed():
    assert _find(["sex", "sexy", "sexual", "sexually"]) == []


def test_explicit_reason_is_an_optional_enum_in_the_schema():
    prop = schema.SCHEMA["properties"]["lyrics"]["oneOf"][1]["properties"]["explicit_reason"]
    assert prop == {"enum": ["arabic_song_clean_by_policy"]}
    block = {"language": "ar", "model": "m", "words": [], "explicit": False, "clean": {}, "limits": [],
             "explicit_reason": "something_else"}
    from djai.lean.analysis import schema as s
    errors: list[str] = []
    s._check(block, schema.SCHEMA["properties"]["lyrics"]["oneOf"][1], schema.SCHEMA, "$", errors)
    assert any("explicit_reason" in e for e in errors)
