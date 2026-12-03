"""PR-8: lyrics record, explicit matcher and word lists (analysis_record/1). Synthetic ASR words only.

Offensive test strings are not written here: they come from the list files (``_terms``) and are picked by the
property they need (verb, exact, slur, Arabic clitic), so this file stays readable. The innocent look-alikes
(Scunthorpe-type words) are written out because they are ordinary words.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from djai.lean.analysis import explicit, lyrics_record, record, schema
from djai.lean.analysis.explicit import load_wordlist, lookup

LISTS = Path(explicit.WORDLIST_DIR)


def _raw(lang: str) -> list[tuple[str, str, set]]:
    out = []
    for ln in (LISTS / f"{lang}.txt").read_text(encoding="utf-8").splitlines():
        if ln.strip() and not ln.startswith("#"):
            parts = [p.strip() for p in ln.split("|")]
            flags = {f.strip() for f in parts[2].split(",")} if len(parts) > 2 else set()
            out.append((parts[0], parts[1], flags))
    return out


def _terms(lang: str, severity=None, has=(), lacks=()):
    return [t for t, sev, fl in _raw(lang)
            if (severity is None or sev == severity) and set(has) <= fl and not set(lacks) & fl]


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
    return explicit.find(_w(texts, **kw))


EN_VERB = _terms("en", has={"verb"})[0]                    # a listed verb stem
EN_PLAIN = _terms("en", has=(), lacks={"verb", "exact", "fuzzy"})[0]
EN_EXACT = next(t for t in _terms("en", has={"exact"}) if t + "s" not in _terms("en"))
EN_SLUR = _terms("en", severity="slur", lacks={"exact"})[0]
AR_PLAIN = _terms("ar", lacks={"exact"})[0]                # takes clitics
AR_EXACT = _terms("ar", has={"exact"})[0]


# ------------------------------------------------------------------ the lists themselves
@pytest.mark.parametrize("lang", ["en", "ar"])
def test_every_listed_term_matches_itself(lang):
    wl = load_wordlist(lang)
    assert wl.entries
    for term, _sev, _fl in _raw(lang):
        assert lookup(term, lang) is not None, "a listed term must match itself"


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_list_hygiene(lang):
    rows = _raw(lang)
    wl = load_wordlist(lang)
    norm = [e.term for e in wl.entries]
    assert len(norm) == len(set(norm)), "duplicate entries after normalisation"
    assert {sev for _t, sev, _f in rows} <= {"strong", "slur"}, "v1 lists strong words and slurs only"
    for term, _sev, _fl in rows:
        letters = explicit.script_lang(term)
        assert letters == lang, f"{lang} list holds a {letters} token"
        assert " " not in term


def test_list_versions_and_hash_are_recorded():
    for lang in ("en", "ar"):
        text = (LISTS / f"{lang}.txt").read_text(encoding="utf-8")
        wl = load_wordlist(lang)
        assert wl.version == f"{lang}-v1"
        assert wl.sha256 == hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def test_arabic_list_is_marked_pending_review_everywhere():
    head = (LISTS / "ar.txt").read_text(encoding="utf-8").splitlines()[:6]
    assert any("PENDING NATIVE-SPEAKER REVIEW" in ln for ln in head)
    readme = " ".join((LISTS / "README.md").read_text(encoding="utf-8").split())
    assert "Pending native-speaker review" in readme and "must not sell Arabic clean versions" in readme
    assert any("pending native-speaker review" in x.lower() for x in explicit.LIMITS)


def test_readme_records_source_licence_and_date_of_every_list_file():
    readme = (LISTS / "README.md").read_text(encoding="utf-8")
    for f in sorted(p.name for p in LISTS.glob("*.txt")):
        row = next((ln for ln in readme.splitlines() if ln.startswith(f"| `{f}`")), None)
        assert row, f"{f} has no row in README.md"
        cells = [c.strip() for c in row.strip("|").split("|")]
        assert len(cells) == 7 and all(cells), "version, entries, source, licence, status, date"
        assert cells[3] and cells[6].endswith("2026")
    assert "CC BY 4.0" in readme and "none of its entries were copied" in readme


# ------------------------------------------------------------------ English
def test_english_whole_word_match_with_times_and_term_id():
    hits = _find(["we", "going", EN_PLAIN, "tonight"], start=10.0)
    assert len(hits) == 1
    h = hits[0]
    assert h["word_ids"] == [2] and h["term_id"] == f"en:{EN_PLAIN}" and h["lang"] == "en"
    assert (h["start_s"], h["end_s"]) == (10.8, 11.1) and h["list"] == "en-v1" and h["severity"] == "strong"


def test_english_case_punctuation_and_accents_are_ignored():
    for variant in (EN_PLAIN.upper(), EN_PLAIN.capitalize() + ",", "(" + EN_PLAIN + ")!", EN_PLAIN[:-1] + "́"
                    if False else EN_PLAIN + "?"):
        assert _find([variant]), variant
    assert lookup("fücking", "en") is not None        # u with diaeresis


def test_english_inflections_of_verbs_and_plurals():
    for suffix in ("s", "ed", "ing", "in", "er", "ers"):
        assert lookup(EN_VERB + suffix, "en"), suffix
    assert lookup(EN_VERB + "in'", "en")                   # sung "-in'" (apostrophe is punctuation)
    assert lookup(EN_PLAIN + "s", "en")
    assert lookup(EN_PLAIN + "es", "en")
    assert lookup(EN_EXACT, "en") and EN_EXACT + "s" not in load_wordlist("en").forms


def test_english_verbs_double_the_final_consonant():
    stem = next(t for t in _terms("en", has={"verb"}) if t[-1] not in "ek" and t[-2] not in "cstph")
    assert lookup(stem + stem[-1] + "ing", "en")


def test_stretched_letters_in_singing_still_match():
    stretched = EN_PLAIN[0] + EN_PLAIN[1] * 4 + EN_PLAIN[2:]
    assert lookup(stretched, "en")
    assert not lookup("heeello", "en") and not lookup("loooove", "en")


def test_slurs_are_matched_and_carry_their_severity():
    hit = _find(["hey", EN_SLUR])[0]
    assert hit["severity"] == "slur"


def test_fuzzy_only_for_entries_flagged_fuzzy_and_long_terms():
    fuzzy = _terms("en", has={"fuzzy"})
    assert fuzzy and all(len(t) >= explicit.FUZZY_MIN_LEN for t in fuzzy)
    t = fuzzy[0]
    assert lookup(t[:4] + t[5:], "en")                     # one letter missing
    assert lookup(t[:3] + "x" + t[4:], "en")               # one letter changed
    assert not lookup(t[:4] + t[6:], "en")                 # two letters missing
    plain_long = next(t for t in _terms("en", lacks={"fuzzy", "verb", "exact"}))
    assert not lookup(plain_long[:-1] + "q", "en"), "no fuzzy matching unless the entry is flagged"


@pytest.mark.parametrize("word", ["Scunthorpe", "assassin", "classic", "passage", "cocktail", "peacock", "Dickens",
                                  "cocker", "shiitake", "analysis", "bassist", "Essex", "glass", "assume",
                                  "hello", "therapist", "pussycat", "Hancock", "title", "grape", "bitcoin"])
def test_innocent_words_that_contain_list_strings_do_not_match(word):
    assert _find(["the", word, "song"]) == []


def test_no_substring_matching_for_any_term():
    for term in (t for t in _terms("en", lacks={"fuzzy"})):
        for variant in ("x" + term, term + "x" + "q", "un" + term + "ly"):
            assert not lookup(variant, "en"), variant


def test_who_re_is_not_the_listed_word_but_possessives_still_match():
    assert _find(["who're", "you", "calling"]) == []
    assert _find([EN_PLAIN + "'s"])
    assert _find(["don't", "stop"]) == []


# ------------------------------------------------------------------ Arabic
def _strip_marks(s):
    return "".join(c for c in s if not ("ً" <= c <= "ٟ"))


def test_arabic_matches_with_and_without_diacritics_and_tatweel():
    term = AR_PLAIN
    with_marks = "".join(c + "َ" for c in term)           # fatha on every letter
    stretched = term[0] + "ــ" + term[1:]
    for variant in (term, with_marks, stretched, with_marks + "ّ"):
        assert _find([variant]), variant
    assert _find([_strip_marks(with_marks)])


def test_arabic_alef_ya_taa_marbuta_and_hamza_variants_are_unified():
    wl_terms = [e.term for e in load_wordlist("ar").entries]
    with_alef = next(t for t in wl_terms if "ا" in t)
    for alt in ("أ", "إ", "آ", "ٱ"):
        assert lookup(with_alef.replace("ا", alt), "ar"), alt
    with_haa = next(t for t in wl_terms if t.endswith("ه"))          # ends in haa after normalisation
    assert lookup(with_haa[:-1] + "ة", "ar")                        # taa marbuta
    with_ya = next(t for t in wl_terms if t.endswith("ي"))
    assert lookup(with_ya[:-1] + "ى", "ar")                         # alef maqsura
    assert normalize("كيف") == normalize("کیف")      # Persian kaf/ya -> Arabic


def normalize(s):
    return explicit.normalize_ar(s)


def test_arabic_clitics_and_pronoun_suffixes_on_listed_stems():
    stem = AR_PLAIN
    assert len(stem) >= 3
    for form in ("و" + stem, "ال" + stem, "وال" + stem, "ب" + stem,
                 "لل" + stem, stem + "ها", stem + "هم", stem + "ك"):
        assert lookup(form, "ar"), form


def test_arabic_exact_entries_take_no_clitics_and_short_stems_never_strip():
    assert lookup(AR_EXACT, "ar")
    assert not lookup("و" + AR_EXACT, "ar") and not lookup("ال" + AR_EXACT, "ar")
    two_letter = next(e.term for e in load_wordlist("ar").entries if len(e.term) <= 2)
    assert lookup(two_letter, "ar")
    assert not lookup(two_letter + "ون", "ar")         # "-uun" would turn it into an ordinary word


@pytest.mark.parametrize("word", ["كسر", "كسل", "زبدة",
                                  "زبون", "خولة", "عرصة",
                                  "نيكول", "كساء",
                                  "كسلان", "مكسرة"])
def test_innocent_arabic_words_with_a_listed_string_inside_do_not_match(word):
    # break, lazy, butter, customer, the name Khawla, courtyard, Nicole, clothing, lazy (adj.), a broken one
    assert _find([word]) == []


def test_arabic_elongation_in_singing_matches():
    stem = AR_PLAIN
    assert lookup(stem[0] * 4 + stem[1:], "ar")


# ------------------------------------------------------------------ code-switching, splits, spans
def test_code_switched_line_uses_the_list_of_each_words_script():
    words = _w(["يا", AR_EXACT, "baby", EN_PLAIN, "حبيبي"])
    hits = explicit.find(words)
    assert [(h["lang"], h["word_ids"]) for h in hits] == [("ar", [1]), ("en", [3])]
    assert hits[0]["list"] == "ar-v1" and hits[1]["list"] == "en-v1"


def test_explicit_lang_tag_on_a_word_wins_over_script_detection():
    assert _find([EN_PLAIN], lang="ar") == []              # tagged Arabic: the Arabic list has no such token
    assert _find([EN_PLAIN], lang="fr") == []


def test_unlisted_words_in_each_language_are_not_flagged():
    assert _find(["love", "me", "tonight", "حبيبي", "قلبي"]) == []


def test_asr_split_word_is_joined_and_reported_as_one_span():
    term = next(t for t in _terms("en", lacks={"exact", "fuzzy"}) if len(t) >= 8)
    a, b = term[:len(term) // 2], term[len(term) // 2:]
    words = _w(["no", a, b, "more"], start=5.0, step=0.31)           # gap of 0.01 s between the halves
    hits = explicit.find(words)
    assert len(hits) == 1 and hits[0]["word_ids"] == [1, 2] and hits[0]["term_id"] == f"en:{term}"
    assert hits[0]["start_s"] == words[1]["start_s"] and hits[0]["end_s"] == words[2]["end_s"]


def test_a_gap_between_two_tokens_prevents_a_join():
    term = next(t for t in _terms("en", lacks={"exact", "fuzzy"}) if len(t) >= 8)
    words = _w([term[:len(term) // 2], term[len(term) // 2:]], step=1.0)
    assert explicit.find(words) == []


def test_join_is_refused_when_both_parts_are_ordinary_short_words():
    assert not explicit._joinable("pen", "is", "en")
    assert not explicit._joinable("is", "it", "en")
    assert explicit._joinable("sh", "it", "en")
    assert explicit._joinable("bit", "ch", "en")


def test_a_word_already_matched_alone_is_not_consumed_by_a_join():
    words = _w([EN_PLAIN, EN_PLAIN], step=0.31)
    assert [h["word_ids"] for h in explicit.find(words)] == [[0], [1]]


# ------------------------------------------------------------------ apply() and lyrics_record.build
ASR = {"model": "faster-whisper-large-v3-turbo", "language": "ar", "language_probability": 0.97,
       "words": [{"word": "يا", "start": 1.0, "end": 1.2, "p": 0.9},
                 {"word": "baby", "start": 1.3, "end": 1.6, "p": 0.8},
                 {"word": AR_EXACT, "start": 2.0, "end": 2.4, "p": 0.7},
                 {"word": EN_PLAIN, "start": 3.0, "end": 3.3, "p": 0.6}]}


class Ctx:
    def __init__(self, asr):
        self.asr = asr


def test_build_makes_ids_times_and_languages_from_the_asr_words():
    block = lyrics_record.build(Ctx(ASR))
    assert block["language"] == "ar" and block["model"] == "faster-whisper-large-v3-turbo"
    assert [w["id"] for w in block["words"]] == [0, 1, 2, 3]
    assert [w["lang"] for w in block["words"]] == ["ar", "en", "ar", "en"]
    assert block["words"][2] == {"id": 2, "text": AR_EXACT, "start_s": 2.0, "end_s": 2.4, "p": 0.7,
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
    assert block["words"][1]["end_s"] >= block["words"][1]["start_s"]
    assert block["words"][0]["p"] is None


def test_build_without_asr_is_not_run_and_with_no_words_says_so():
    assert lyrics_record.build(None)["status"] == "not_run"
    assert lyrics_record.build(Ctx(None))["status"] == "not_run"
    assert lyrics_record.build(Ctx({"words": "oops"}))["status"] == "not_run"
    empty = lyrics_record.build(Ctx({"model": "m", "language": "en", "words": []}))
    assert empty["words"] == [] and any("no words" in x for x in empty["limits"])


def test_build_notes_a_song_language_the_lists_do_not_cover():
    block = lyrics_record.build(Ctx({"model": "m", "language": "fr", "words": []}))
    assert any("English and Arabic only" in x for x in block["limits"])


def test_apply_flags_words_spans_and_wordlist_hashes_without_mutating_the_input():
    block = lyrics_record.build(Ctx(ASR))
    before = json.dumps(block, sort_keys=True)
    out = explicit.apply(None, block)
    assert json.dumps(block, sort_keys=True) == before
    assert out["explicit"] is True
    assert [w["explicit"] for w in out["words"]] == [False, False, True, True]
    assert [s["word_ids"] for s in out["explicit_spans"]] == [[2], [3]]
    assert out["explicit_spans"][0]["start_s"] == 2.0 and out["explicit_spans"][0]["end_s"] == 2.4
    assert set(out["wordlists"]) == {"en", "ar"} and out["wordlists"]["ar"].startswith("ar-v1 sha256:")
    assert any("pending native-speaker review" in x for x in out["limits"])
    assert explicit.apply(None, out)["limits"] == out["limits"], "limits are not duplicated on a second run"


def test_apply_on_clean_lyrics_says_false_not_clean_and_on_nothing_says_false():
    clean = lyrics_record.build(Ctx({"model": "m", "language": "en", "words": [
        {"word": "love", "start": 1.0, "end": 1.4, "p": 0.9}]}))
    out = explicit.apply(None, clean)
    assert out["explicit"] is False and out["explicit_spans"] == []
    assert explicit.apply(None, {"words": []})["explicit"] is False


def test_apply_reports_a_failed_marker_when_the_lists_cannot_be_read(monkeypatch):
    explicit.load_wordlist.cache_clear()
    monkeypatch.setattr(explicit, "WORDLIST_DIR", LISTS / "missing")
    try:
        out = explicit.apply(None, {"words": []})
    finally:
        explicit.load_wordlist.cache_clear()
    assert out["explicit"] == {"status": "failed", "reason": "word lists unavailable"}
    assert str(LISTS) not in json.dumps(out)


def test_spans_never_include_the_words_text_or_a_path():
    out = explicit.apply(None, lyrics_record.build(Ctx(ASR)))
    for span in out["explicit_spans"]:
        assert set(span) == {"word_ids", "start_s", "end_s", "term_id", "lang", "list", "severity"}


# ------------------------------------------------------------------ the assembled record
def test_assembled_record_with_asr_is_valid_and_carries_the_lyrics_block(tmp_path):
    d = tmp_path / "01"
    d.mkdir()
    (d / "analysis.json").write_text(json.dumps({"source": {"sha256": "ab" * 32, "duration_s": 120.0,
                                                            "sample_rate": 44100},
                                                 "lyrics": {"model": "faster-whisper-large-v3-turbo",
                                                            "language": "ar"}}), encoding="utf-8")
    (d / "asr.json").write_text(json.dumps(ASR, ensure_ascii=False), encoding="utf-8")
    rec = record.assemble(d)
    assert schema.validate(rec) == [] and schema.leaks(rec) == []
    lyr = rec["lyrics"]
    assert lyr["explicit"] is True and len(lyr["explicit_spans"]) == 2
    assert lyr["clean"]["available"] is False
    assert "lyrics_not_run" not in rec["qa"]["flags"]


def test_assembled_record_without_asr_degrades_to_not_run(tmp_path):
    d = tmp_path / "02"
    d.mkdir()
    rec = record.assemble(d)
    assert rec["lyrics"]["status"] == "not_run" and "asr_cache_missing" in rec["qa"]["flags"]
