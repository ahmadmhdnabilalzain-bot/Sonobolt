"""Scenarios for word links, both ways. All words are invented: no lyric text in the repository.

Tracks are written to disk as the pipeline saves them, so the Whisper and lyrics_ref paths are the real ones. This shows
the rules read what they say. It says nothing about how a link sounds.
"""
from __future__ import annotations

import json
from dataclasses import asdict

import numpy as np
import pytest

from djai.lean.reason import words as w

BPM = 120.0
BEAT = 0.5
GAP = 0.4           # one sung word every 0.4 s, each 0.3 s long
LEAD = 0.1          # Whisper's start this far ahead of the calibrated first-word onset (structure.onsets)


def sing(text: str, ends_at: float | None = None, starts_on: float | None = None) -> list[dict]:
    """Words of one line, timed by its last word's end, or by its first word's calibrated onset."""
    toks = text.split()
    begin = ends_at - GAP * (len(toks) - 1) - 0.3 if ends_at is not None else starts_on - LEAD
    return [{"start": begin + GAP * i, "end": begin + GAP * i + 0.3, "word": t, "p": 0.9} for i, t in enumerate(toks)]


def make(tmp_path, name: str, *lines: list[dict], bpm: float = BPM, language: str = "en", bpb: int = 4, ref: dict | None = None):
    d = tmp_path / name
    d.mkdir()
    beat = 60.0 / bpm
    beats = np.arange(0.0, 300.0, beat)
    (d / "analysis.json").write_text(json.dumps({"source": {"duration_s": 300.0}, "grid": {
        "beats": beats.tolist(), "bars": beats[::bpb].tolist(), "beats_per_bar": bpb}}), encoding="utf-8")
    (d / "asr.json").write_text(json.dumps({"language": language, "words": sum(lines, [])}), encoding="utf-8")
    if ref is not None:
        (d / "lyrics_ref.json").write_text(json.dumps(ref), encoding="utf-8")
    return d


def synced(*rows: tuple[float, str]) -> dict:
    return {"found": True, "synced": True, "id": 1,
            "syncedLyrics": "\n".join(f"[{int(t // 60):02d}:{t % 60:05.2f}] {s}" for t, s in rows)}


def kinds(links) -> list[str]:
    return sorted(k.kind for k in links)


@pytest.fixture
def pair(tmp_path):
    """A's line ends on ``a_text``'s last word at 20.0 s (a downbeat); B's starts on the downbeat at 10.0 s."""
    n = [0]

    def build(a_text: str, b_text: str, ends_at: float = 20.0, starts_on: float = 10.0, **b_kwargs):
        n[0] += 1
        a_kw = {k: b_kwargs[k] for k in ("language",) if k in b_kwargs}
        a = make(tmp_path, f"a{n[0]}", sing(a_text, ends_at=ends_at), **a_kw)
        b = make(tmp_path, f"b{n[0]}", sing(b_text, starts_on=starts_on), **b_kwargs)
        return a, b
    return build


class TestLineIndex:
    def test_first_and_last_content_word_with_time_and_bar(self, tmp_path):
        song = make(tmp_path, "s", sing("zorbit glimp the vantle", ends_at=20.0))
        (line,) = w.line_index(song)
        assert (line.first.text, line.last.text) == ("zorbit", "vantle")
        assert line.last.end_s == 20.0
        assert line.last.bar == 9                   # 2 s bars: 19.7 s is in bar 9
        assert line.first.bar == 9
        assert (line.lead_s, line.tail_s) == (0.0, 0.0)

    def test_stopwords_and_vocables_are_not_content(self, tmp_path):
        (line,) = w.line_index(make(tmp_path, "s", sing("the oh zorbit for me yeah", ends_at=20.0)))
        assert line.first.text == line.last.text == "zorbit"
        assert line.lead_s == pytest.approx(2 * GAP) and line.tail_s > 0.25

    def test_a_line_with_no_content_word_has_none(self, tmp_path):
        (line,) = w.line_index(make(tmp_path, "s", sing("the and of for", ends_at=20.0)))
        assert line.first is None and line.last is None

    def test_repeats_are_counted_at_each_end(self, tmp_path):
        (line,) = w.line_index(make(tmp_path, "s", sing("vunt vunt glimp zorbit zorbit zorbit", ends_at=20.0)))
        assert (line.first.repeats, line.last.repeats) == (2, 3)

    def test_two_lines_a_pause_apart(self, tmp_path):
        lines = w.line_index(make(tmp_path, "s", sing("zorbit glimp vantle", ends_at=20.0), sing("krell morpin dask", ends_at=40.0)))
        assert [ln.index for ln in lines] == [0, 1]
        assert lines[1].last.text == "dask"


class TestSameWord:
    def test_found_with_handover_and_reason(self, pair):
        (link,) = w.word_links(*pair("glimp vantle zorbit", "zorbit krell dask"))
        assert link.kind == "same_word"
        assert link.handover_s == 0.0 and (link.a_end_s, link.b_start_s) == (20.0, 10.0)
        assert link.b_bar == 5
        assert "handover" in link.why and "on beat 1" in link.why

    def test_case_and_punctuation_do_not_matter(self, pair):
        assert kinds(w.word_links(*pair("glimp vantle Zorbit,", "zorbit! krell dask"))) == ["same_word"]

    @pytest.mark.parametrize("ends_at", [19.76, 20.24])
    def test_inside_the_quarter_second_either_way(self, pair, ends_at):
        assert kinds(w.word_links(*pair("glimp vantle zorbit", "zorbit krell dask", ends_at=ends_at))) == ["same_word"]

    def test_signed_handover(self, pair):
        (link,) = w.word_links(*pair("glimp vantle zorbit", "zorbit krell dask", ends_at=20.2))
        assert link.handover_s == pytest.approx(-0.2)   # A's word is still sounding when B's starts


class TestFalseLinksRefused:
    def test_stopword_does_not_count(self, pair):
        assert w.word_links(*pair("glimp vantle the", "the krell dask")) == []

    def test_different_words(self, pair):
        assert w.word_links(*pair("glimp vantle zorbit", "krell dask morpin")) == []

    def test_a_near_spelling_from_whisper_alone_is_no_match(self, pair):
        assert w.word_links(*pair("glimp vantle zorbit", "zorbid krell dask")) == []

    @pytest.mark.parametrize("ends_at", [19.7, 20.3])
    def test_handover_over_the_limit(self, pair, ends_at):
        assert w.word_links(*pair("glimp vantle zorbit", "zorbit krell dask", ends_at=ends_at)) == []

    def test_off_the_beat(self, pair):
        # 10.25 s is between beats of B; A's word end moved so only the beat test can refuse it
        assert w.word_links(*pair("glimp vantle zorbit", "zorbit krell dask", ends_at=20.25, starts_on=10.25)) == []

    def test_on_a_beat_but_bars_do_not_lock(self, pair):
        # B's word is on beat 2 of its bar and A's ends on a downbeat
        assert w.word_links(*pair("glimp vantle zorbit", "zorbit krell dask", starts_on=10.5)) == []

    def test_same_beat_place_in_the_bar_does_link(self, pair):
        (link,) = w.word_links(*pair("glimp vantle zorbit", "zorbit krell dask", ends_at=20.5, starts_on=10.5))
        assert "on beat 2" in link.why

    def test_a_keeps_singing_past_the_word(self, pair):
        assert w.word_links(*pair("glimp zorbit for me", "zorbit krell dask")) == []

    def test_b_is_already_singing_before_the_word(self, pair):
        assert w.word_links(*pair("glimp vantle zorbit", "for the zorbit krell", starts_on=9.2)) == []

    def test_tempo_gap_over_the_study_limit(self, tmp_path):
        a = make(tmp_path, "a", sing("glimp vantle zorbit", ends_at=20.0))
        b = make(tmp_path, "b", sing("zorbit krell dask", starts_on=60.0 / 132.0 * 24), bpm=132.0)
        assert w.word_links(a, b) == []

    def test_tempo_gap_inside_the_limit_links(self, tmp_path):
        a = make(tmp_path, "a", sing("glimp vantle zorbit", ends_at=20.0))
        b = make(tmp_path, "b", sing("zorbit krell dask", starts_on=60.0 / 125.0 * 24), bpm=125.0)
        assert kinds(w.word_links(a, b)) == ["same_word"]

    def test_three_beats_against_four_cannot_lock(self, tmp_path):
        a = make(tmp_path, "a", sing("glimp vantle zorbit", ends_at=20.0))
        b = make(tmp_path, "b", sing("zorbit krell dask", starts_on=12.0), bpb=3)
        assert w.word_links(a, b) == []

    def test_no_words_at_all(self, tmp_path):
        assert w.word_links(make(tmp_path, "a"), make(tmp_path, "b")) == []


class TestTrust:
    def test_whisper_alone_is_not_trusted(self, pair):
        (link,) = w.word_links(*pair("glimp vantle zorbit", "zorbit krell dask"))
        assert not link.trusted and "Whisper only" in link.why

    def _both(self, tmp_path, a_words, b_words, a_ref, b_ref):
        a = make(tmp_path, "a", sing(a_words, ends_at=20.0), ref=a_ref)
        b = make(tmp_path, "b", sing(b_words, starts_on=10.0), ref=b_ref)
        return w.word_links(a, b)

    def test_reference_on_both_sides_is_trusted(self, tmp_path):
        (link,) = self._both(tmp_path, "glimp vantle zorbit", "zorbit krell dask",
                             synced((19.0, "glimp vantle zorbit")), synced((10.0, "zorbit krell dask")))
        assert link.trusted and "lyrics_ref" in link.why

    def test_reference_on_one_side_only_is_not(self, tmp_path):
        (link,) = self._both(tmp_path, "glimp vantle zorbit", "zorbit krell dask", synced((19.0, "glimp vantle zorbit")), None)
        assert not link.trusted

    def test_reference_corrects_what_whisper_misheard(self, tmp_path):
        (link,) = self._both(tmp_path, "glimp vantle zorbid", "zorbit krell dask",
                             synced((19.0, "glimp vantle zorbit")), synced((10.0, "zorbit krell dask")))
        assert link.kind == "same_word" and link.trusted

    def test_reference_refutes_what_whisper_invented(self, tmp_path):
        # Whisper hears the same word on both sides; the reference says A's line ends differently
        links = self._both(tmp_path, "glimp vantle zorbit", "zorbit krell dask",
                           synced((19.0, "glimp vantle morpin")), synced((10.0, "zorbit krell dask")))
        assert links == []

    def test_a_reference_of_some_other_song_is_ignored(self, tmp_path):
        (link,) = self._both(tmp_path, "glimp vantle zorbit", "zorbit krell dask",
                             {"found": True, "synced": False, "plainLyrics": "tesk lorvo niml\nquask brelt yomp"}, None)
        assert not link.trusted

    def test_a_negative_reference_cache_is_whisper_alone(self, tmp_path):
        (link,) = self._both(tmp_path, "glimp vantle zorbit", "zorbit krell dask", {"found": False}, {"found": False})
        assert not link.trusted


class TestRhyme:
    @pytest.mark.parametrize("a, b", [("vlight", "zight"), ("blaze", "zaze"), ("krunning", "zunning"), ("vights", "zights")])
    def test_rhymes(self, a, b):
        assert w.rhymes(a, b)

    @pytest.mark.parametrize("a, b", [
        ("krunning", "zumping"),        # only the -ing is shared
        ("vough", "zough"),             # cough, though, through: spelling doesn't settle it
        ("vove", "zove"),               # love, move
        ("vear", "zear"),               # bear, fear
        ("zight", "vanzight"),          # one inside the other is a repeat
        ("zight", "zight"),
        ("zo", "vo"),                   # one letter of rime is not enough to claim
        ("zing", "vunning"),            # one syllable against two, only -ing shared
        ("سلام", "كلام"),
    ])
    def test_refused(self, a, b):
        assert not w.rhymes(a, b)

    def test_link_into_first_word_is_never_trusted_even_from_the_reference(self, tmp_path):
        a = make(tmp_path, "a", sing("glimp vantle vlight", ends_at=20.0), ref=synced((19.0, "glimp vantle vlight")))
        b = make(tmp_path, "b", sing("zight krell dask", starts_on=10.0), ref=synced((10.0, "zight krell dask")))
        (link,) = w.word_links(a, b)
        assert link.kind == "rhyme" and not link.trusted and "spelling" in link.why

    def test_link_to_the_end_of_b_line(self, pair):
        assert kinds(w.word_links(*pair("glimp vantle vlight", "krell dask zight"))) == ["rhyme"]

    def test_spanish_makes_no_rhyme_claim(self, pair):
        assert w.word_links(*pair("glimp vantle vlight", "zight krell dask", language="es")) == []


class TestParallel:
    def test_one_repeated_word_answered_by_another(self, pair):
        (link,) = w.word_links(*pair("glimp zorbit zorbit", "vunt vunt krell"))
        assert link.kind == "parallel" and not link.trusted

    def test_repeat_on_one_side_only_is_refused(self, pair):
        assert w.word_links(*pair("glimp zorbit zorbit", "vunt krell dask")) == []

    def test_repeated_stopwords_are_refused(self, pair):
        assert w.word_links(*pair("glimp the the", "for for krell")) == []

    def test_same_repeated_word_is_a_same_word_link_only(self, pair):
        assert kinds(w.word_links(*pair("glimp zorbit zorbit", "zorbit zorbit krell"))) == ["same_word"]


class TestChained:
    def _songs(self, tmp_path, b_exit: str = "krell dask zorbit", b_exit_at: float = 40.0, c_line: str = "zorbit morpin yomp"):
        a = make(tmp_path, "a", sing("glimp vantle zorbit", ends_at=20.0))
        b = make(tmp_path, "b", sing("zorbit quask brelt", starts_on=10.0), sing(b_exit, ends_at=b_exit_at))
        c = make(tmp_path, "c", sing(c_line, starts_on=10.0))
        return a, b, c

    def test_one_word_across_two_seams(self, tmp_path):
        a, b, c = self._songs(tmp_path)
        (link,) = w.word_links(a, b, then=c)
        assert link.kind == "chained" and "two consecutive seams" in link.why

    def test_without_the_next_song_it_is_a_same_word_link(self, tmp_path):
        a, b, _ = self._songs(tmp_path)
        assert kinds(w.word_links(a, b)) == ["same_word"]

    def test_next_song_on_another_word_does_not_chain(self, tmp_path):
        a, b, c = self._songs(tmp_path, c_line="morpin yomp tesk")
        assert kinds(w.word_links(a, b, then=c)) == ["same_word"]

    def test_b_has_to_leave_after_it_arrives(self, tmp_path):
        a = make(tmp_path, "a", sing("glimp vantle zorbit", ends_at=20.0))
        b = make(tmp_path, "b", sing("krell dask zorbit", ends_at=20.0), sing("zorbit quask brelt", starts_on=40.0))
        c = make(tmp_path, "c", sing("zorbit morpin yomp", starts_on=10.0))
        assert kinds(w.word_links(a, b, then=c)) == ["same_word"]

    def test_chain_is_trusted_only_when_every_seam_is(self, tmp_path):
        a, b, c = self._songs(tmp_path)
        assert not w.word_links(a, b, then=c)[0].trusted


class TestArabic:
    @pytest.mark.parametrize("a, b", [
        ("أمل", "امل"),              # alef forms
        ("سَلام", "سلام"),            # diacritics
        ("حبة", "حبه"),              # ta marbuta
        ("سلـام", "سلام"),           # tatweel
    ])
    def test_same_word_after_normalisation(self, pair, a, b):
        (link,) = w.word_links(*pair(f"غيم نور {a}", f"{b} شمس بحر", language="ar"))
        assert link.kind == "same_word"

    def test_different_words_are_refused(self, pair):
        assert w.word_links(*pair("غيم نور سلام", "شمس بحر قمر", language="ar")) == []

    def test_no_rhyme_claim(self, pair):
        assert w.word_links(*pair("غيم نور سلام", "كلام شمس بحر", language="ar")) == []

    def test_arabic_stopword_does_not_count(self, pair):
        assert w.word_links(*pair("غيم نور من", "من شمس بحر", language="ar")) == []

    def test_no_match_across_scripts(self, pair):
        assert w.word_links(*pair("غيم نور سلام", "salam krell dask", language="ar")) == []


class TestNoLyricsLeave:
    def test_reprs_links_and_reasons_hold_no_words(self, pair):
        a, b = pair("glimp vantle zorbit", "zorbit krell dask")
        (link,) = w.word_links(a, b)
        text = repr(w.line_index(a)) + repr(w.line_index(b)) + repr(link) + json.dumps(asdict(link))
        for word in ("glimp", "vantle", "zorbit", "krell", "dask"):
            assert word not in text

    def test_word_id_compares_without_the_word(self, pair):
        (one,) = w.word_links(*pair("glimp vantle zorbit", "zorbit krell dask"))
        (two,) = w.word_links(*pair("morpin yomp zorbit", "zorbit tesk niml"))
        (other,) = w.word_links(*pair("glimp vantle morpin", "morpin krell dask"))
        assert one.word_id == two.word_id != other.word_id
