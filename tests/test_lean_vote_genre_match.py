"""Window voting, exact genre matching and Unicode-safe title keys. Synthetic inputs only.

These establish the logic (agreement share, abstention, exact vs substring, scripts kept). They say nothing about
accuracy on real songs: not measured.
"""
import numpy as np
import pytest

from djai.lean import energy, genre, genre_match, textkey, vote


def w(**kw):
    return kw


def test_vote_clear_when_most_windows_agree():
    r = vote.vote([w(house=0.6, pop=0.2)] * 5 + [w(house=0.2, pop=0.5)])
    assert r["label"] == "house" and r["certainty"] == "clear"
    assert r["agreement"] == pytest.approx(5 / 6, abs=1e-3) and r["windows"] == 6


def test_vote_likely_in_the_middle_band():
    r = vote.vote([w(a=0.6, b=0.3)] * 3 + [w(a=0.3, b=0.55)] * 2)       # 3 of 5 windows = 0.6
    assert r["label"] == "a" and r["certainty"] == "likely" and r["agreement"] == pytest.approx(0.6)


def test_vote_abstains_when_windows_split():
    r = vote.vote([w(a=0.5, b=0.1), w(a=0.1, b=0.5), w(a=0.1, b=0.5), w(a=0.5, b=0.1)])
    assert r["certainty"] == "unclear" and r["label"] is None and r["top"] in ("a", "b")


def test_vote_abstains_on_a_thin_margin_even_if_windows_agree():
    r = vote.vote([w(a=0.501, b=0.500)] * 6)
    assert r["agreement"] == 1.0 and r["certainty"] == "unclear" and r["label"] is None


def test_vote_one_window_or_none_abstains():
    assert vote.vote([w(a=0.9, b=0.1)])["certainty"] == "unclear"
    assert vote.vote([])["label"] is None and vote.vote([])["windows"] == 0
    assert vote.vote([{}, {}])["windows"] == 0


def test_vote_label_filter_and_nonfinite_scores():
    r = vote.vote([w(a=0.9, b=0.5, noise=5.0)] * 4, labels=["a", "b"])
    assert r["label"] == "a" and "noise" not in r["mean"]
    assert vote.vote([w(a=float("nan"), b=0.4)] * 3)["label"] == "b"


def test_vote_says_it_is_not_a_probability():
    r = vote.vote([w(a=0.6, b=0.1)] * 3)
    assert "not a probability" in r["limits"]


def test_classify_windows_votes_families_and_keeps_mean_classification():
    table = genre.rules()
    four = {"bars": 16, "presence": 1.0, "bpm": 124.0, "hat_per_beat_p90": 2.0,
            "steps": {b: [0.0] * 16 for b in genre.BANDS_HZ}}
    out = genre.classify_windows(four, [{"House music": 0.5}] * 5 + [{"Techno": 0.5}], table)
    assert out["family"] == genre.classify(four, {"House music": 5 / 6 * 0.5}, table)["family"]
    assert out["vote"]["windows"] == 6 and 0.0 <= out["vote"]["agreement"] <= 1.0
    assert out["vote"]["certainty"] in ("clear", "likely", "unclear")


# ---------------------------------------------------------------- genre strings

@pytest.mark.parametrize("tag,wanted,expected", [
    ("Rock", "rock", True), ("Punk Rock", "rock", False), ("Rock en Espanol", "rock", False),
    ("Warehouse", "house", False), ("Deep House", "house", False), ("House", "house", True),
    ("K-Pop", "pop", False), ("Synthpop", "pop", False), ("Pop", "Pop", True),
    ("Hip-Hop", "hip hop", True), ("HipHop", "Hip Hop", True), ("R&B/Soul", "r&b", True),
    ("Rock; Pop", "pop", True), (["Rock", "Jazz"], "jazz", True), (["Rock"], "ro", False),
    ("Drum n Bass", "dnb", True), ("drum and bass", "D&B", True), (None, "rock", False), ("Rock", "", False),
])
def test_exact_membership_not_substring(tag, wanted, expected):
    assert genre_match.genre_matches(tag, wanted) is expected


def test_families_and_unknown_genres():
    assert genre_match.family_of("Deep House") == "house" and genre_match.family_of("Punk Rock") == "rock"
    assert genre_match.family_of("Drum & Bass") == "edm"
    assert genre_match.family_of("Zydeco") is None
    assert genre_match.tag_families("Rock; Zydeco; Hard Rock; Pop") == ["rock", "pop"]


def test_arabic_and_cyrillic_genre_tags_keep_their_letters():
    assert genre_match.family_of("عربي") == "arabic"
    assert genre_match.genre_matches("РОК", "рок")
    assert genre_match.genre_key("إيقاع") != ""


def test_families_are_names_the_genre_rules_know():
    known = set(genre.rules()["families"])
    assert set(genre_match.FAMILIES.values()) <= known


# ---------------------------------------------------------------- Unicode title keys

TITLES = {"arabic": "حبيبي يا نور العين",
          "cyrillic": "Привет, Мир!",
          "cjk": "夜に駆ける",
          "korean": "날 봐 다른 방법"}


@pytest.mark.parametrize("name", list(TITLES))
def test_non_latin_titles_are_not_erased(name):
    assert energy._words(TITLES[name]) != [] and textkey.text_key(TITLES[name]) != ""


def test_titles_of_different_scripts_do_not_collide():
    keys = {textkey.text_key(t) for t in TITLES.values()}
    assert len(keys) == len(TITLES)


def test_casefold_and_compatibility_forms_match():
    assert textkey.text_key("ПРИВЕТ мир") == "привет мир"
    assert textkey.text_key("ＡＢＣ １２３") == "abc 123"          # full-width forms
    assert textkey.text_key("Straße") == "strasse"


def test_latin_accents_fold_but_other_marks_stay():
    assert textkey.text_key("Beyoncé") == textkey.text_key("Beyonce")
    hindi = "हिन्दी"          # carries vowel signs, which are marks
    assert textkey.text_key(hindi) == hindi


def test_words_still_split_punctuation_and_handle_none():
    assert energy._words("Don't Stop (feat. X) - Mix!") == ["don", "t", "stop", "feat", "x", "mix"]
    assert energy._words(None) == [] and energy._words("") == []


def test_provider_style_match_works_for_a_non_latin_title():
    want, got = energy._words("الحب"), energy._words("الحب (Live)")
    assert not (set(want) - set(got)) and set(got) - set(want) == {"live"}
