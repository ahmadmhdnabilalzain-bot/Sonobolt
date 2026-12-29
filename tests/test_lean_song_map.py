"""``djai.lean.song_map`` on constructed songs: invented lyrics, synthetic bar grids and words, no network.

They pin the rules (what is named, what is refused, what is said to be uncertain), not accuracy on real recordings.
"""
import json

import numpy as np
import pytest

from djai.lean import lyrics_ref
from djai.lean import song_map as SM

BAR = 2.0          # 120 BPM, 4/4
NBARS = 60
STARTS = [k * BAR for k in range(NBARS)]
DURATION = NBARS * BAR

VERSE1 = ["walking down the empty road tonight", "counting every light along the way",
          "nobody knows the place i came from", "nobody sees the colour of my day"]
VERSE2 = ["morning breaks across the silver river", "paper boats are sailing out to sea",
          "every stone remembers what we told it", "every wave is bringing you to me"]
CHORUS = ["we are fire in the rain", "dancing through the hurricane",
          "never gonna fade away", "we are fire in the rain again"]

ARABIC_VERSE1 = ["امشي على الطريق وحدي الليله", "واعد كل ضوء امامي", "لا احد يعرف من اين جئت",
                 "لا احد يرى لون ايامي"]
ARABIC_VERSE2 = ["يطل الصباح فوق النهر البعيد", "قوارب الورق تبحر نحو الشرق", "كل حجر يذكر ما قلناه",
                 "كل موجه تعيدك الي"]
ARABIC_CHORUS = ["نحن النار تحت المطر", "نرقص وسط العاصفه", "لن نختفي ابدا", "نحن النار تحت المطر ثانيه"]

OTHER_SONG = ["she paints the kitchen yellow in april", "my father keeps a ladder beside the door",
              "bring me back a jar of summer honey", "little brown sparrows quarrel on the fence",
              "the baker hums before the village wakes", "somebody folded maps inside the drawer",
              "our neighbour waters tulips after supper", "the kettle whistles louder than the radio"]

OPENING = [(4, VERSE1), (12, CHORUS), (20, VERSE2), (28, CHORUS)]


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("a test reached the network")
    monkeypatch.setattr(lyrics_ref, "search_lrclib", refuse)


def _lines(plan=OPENING):
    """One line per 2 bars: ``(first bar, block)``."""
    return [((bar0 + 2 * k) * BAR, text) for bar0, block in plan for k, text in enumerate(block)]


def _words(lines, offset=0.0):
    return [{"start": t + offset + 0.25 * k, "end": t + offset + 0.25 * k + 0.2, "word": w, "p": 0.9}
            for t, text in lines for k, w in enumerate(text.split())]


def _ref(lines, drift=lambda i: 0.0, duration=DURATION):
    lrc = "\n".join(f"[{int((t + drift(i)) // 60):02d}:{(t + drift(i)) % 60:05.2f}] {text}"
                    for i, (t, text) in enumerate(lines))
    return {"found": True, "provider": "lrclib", "id": 1, "duration": duration, "syncedLyrics": lrc}


def _map(words, lyrics=None, **kw):
    kw.setdefault("duration_s", DURATION)
    kw.setdefault("title", "Invented")
    return SM.song_map("no-mix.wav", "no-vocals.wav", kw.pop("bars", STARTS), words=words, lyrics=lyrics, **kw)


def _assert_no_lyric_text(result, lines):
    dumped = json.dumps(result, ensure_ascii=False)
    for _, text in lines:
        assert text not in dumped
    for word in ("hurricane", "sailing", "sparrows", "العاصفه", "قوارب"):
        assert word not in dumped


@pytest.mark.parametrize("verse1, chorus, verse2", [(VERSE1, CHORUS, VERSE2),
                                                    (ARABIC_VERSE1, ARABIC_CHORUS, ARABIC_VERSE2)],
                         ids=["english", "arabic"])
def test_verse_and_chorus_bars(verse1, chorus, verse2):
    lines = _lines([(4, verse1), (12, chorus), (20, verse2), (28, chorus)])
    m = _map(_words(lines), _ref(lines))
    assert m["source"] == "lyrics+words" and m["lyrics"] == {"status": "matched", "matched_share": 1.0}
    assert [m[k] for k in ("verse1_bar", "chorus1_bar", "verse2_bar", "chorus2_bar")] == [4, 12, 20, 28]
    assert m["chorus_bars"] == [12, 28] and m["first_word_bar"] == 4
    assert [s["label"] for s in m["sections"]][:5] == ["intro", "verse", "chorus", "verse", "chorus"]
    v1 = m["sections"][1]
    assert v1["level"] == "high" and v1["first_word_s"] == 8.0 and v1["end_bar"] == 12 and v1["index"] == 0
    assert json.loads(json.dumps(m)) == m
    _assert_no_lyric_text(m, lines)


def test_song_that_opens_with_the_chorus_keeps_its_order():
    lines = _lines([(4, CHORUS), (12, VERSE1), (20, CHORUS), (28, VERSE2), (36, CHORUS)])
    m = _map(_words(lines), _ref(lines))
    assert m["chorus_bars"] == [4, 20, 36]
    assert m["verse1_bar"] == 12 and m["verse2_bar"] == 28


def test_drifting_line_times_are_retimed_on_the_words():
    lines = _lines()
    m = _map(_words(lines), _ref(lines, drift=lambda i: 1.5 + 0.12 * i))
    assert [m["verse1_bar"], m["chorus1_bar"], m["chorus2_bar"]] == [4, 12, 28]


@pytest.mark.parametrize("record, reason", [
    (lambda lines: _ref([(t, OTHER_SONG[i % len(OTHER_SONG)]) for i, (t, _) in enumerate(lines)]), "refused"),
    (lambda lines: _ref(lines, duration=DURATION + 75), "edition"),
], ids=["other words", "other length"])
def test_wrong_edition_lyrics_are_refused(record, reason):
    lines = _lines()
    ref = record(lines)
    m = _map(_words(lines), ref)
    assert m["source"] == "words only" and reason in m["lyrics"]["status"]
    assert f"lyrics: {m['lyrics']['status']}" in m["warnings"]
    assert m["chorus_bars"] == [12, 28]                       # from the words alone
    assert all(s["level"] != "high" for s in m["sections"] if s["first_word_s"] is not None)
    _assert_no_lyric_text(m, lines)


def test_quiet_drumless_verse_one_is_not_relabelled(monkeypatch):
    """DJAI-481: ``level_check_sections`` would call a quiet opening verse "intro"; the map must not."""
    levels = [-30.0 if 4 <= k < 12 else -12.0 for k in range(NBARS)]
    monkeypatch.setattr(SM, "_mix_levels", lambda *a: levels)
    lines = _lines()
    record = {"grid": {"bars": [k * BAR for k in range(NBARS + 1)], "beats_per_bar": 4},
              "source": {"duration_s": DURATION}, "bars": {"mix_db": levels}}
    mix_path = SM.build_structure(record, _words(lines), _ref(lines))
    assert mix_path["verse1"] is None or mix_path["verse1"]["start_bar"] != 4     # the default is unchanged
    assert _map(_words(lines), _ref(lines))["verse1_bar"] == 4


def test_instrumental_and_no_words():
    m = _map([])
    assert m["source"] == "none" and m["sections"] == [] and m["verse1_bar"] is None
    assert any("instrumental" in w for w in m["warnings"])


def test_silent_vocal_stem_needs_no_transcription(monkeypatch):
    monkeypatch.setattr(SM, "vocal_envelope", lambda p: (np.full(12000, -90.0), 0.01))
    monkeypatch.setattr(SM, "_transcribe", lambda *a: pytest.fail("transcribed a silent stem"))
    m = _map(None)
    assert m["source"] == "none" and m["warnings"] == ["instrumental: the vocal stem is silent"]


def test_missing_vocal_stem():
    m = _map(None)
    assert m["source"] == "none" and "no words: the vocal stem file is missing" in m["warnings"]


@pytest.mark.parametrize("bars", [None, [], [1.0], [0.0, 2.0, 2.0], "nonsense"])
def test_bad_grid_never_raises(bars):
    m = _map(_words(_lines()), bars=bars)
    assert m["source"] == "none" and m["sections"] == [] and m["warnings"]


def test_broken_words_never_raise_or_quote():
    m = _map([{"word": "hurricane"}])
    assert m["source"] == "none" and m["warnings"][-1] == "section map failed: KeyError"


def test_lookup_off_no_title_no_match_and_timeout(monkeypatch):
    words = _words(_lines())
    monkeypatch.setenv("DJAI_LYRICS_REF", "off")
    m = _map(words)
    assert m["source"] == "words only" and m["lyrics"]["status"] == "lookup off (DJAI_LYRICS_REF)"
    monkeypatch.setenv("DJAI_LYRICS_REF", "on")
    assert _map(words, title="")["lyrics"]["status"] == "no title to look up"
    monkeypatch.setattr(lyrics_ref, "search_lrclib", lambda *a, **k: [])
    assert _map(words)["lyrics"]["status"].startswith("no match")

    def timeout(*a, **k):
        raise TimeoutError
    monkeypatch.setattr(lyrics_ref, "search_lrclib", timeout)
    m = _map(words)
    assert m["lyrics"]["status"] == "lookup failed (TimeoutError)" and m["source"] == "words only"


def test_lookup_sends_title_artist_duration_only(monkeypatch):
    lines = _lines()
    seen = {}

    def fake(title, artist, duration, **kw):
        seen.update(args=(title, artist, duration), kw=set(kw))
        return [{**_ref(lines), "trackName": "Invented", "artistName": "Nobody"}]
    monkeypatch.setattr(lyrics_ref, "search_lrclib", fake)
    m = _map(_words(lines), artist="Nobody")
    assert m["source"] == "lyrics+words" and m["verse1_bar"] == 4
    assert seen == {"args": ("Invented", "Nobody", DURATION), "kw": {"timeout"}}


def test_words_without_repeated_lines_name_nothing():
    lines = _lines([(4, VERSE1), (12, VERSE2)])
    m = _map(_words(lines), {"found": False})
    assert m["source"] == "words only" and m["sections"] == [] and m["verse1_bar"] is None
    assert m["first_word_bar"] == 4
    assert any("sections not named" in w for w in m["warnings"])


def test_chorus_sung_once_is_said_to_be_uncertain():
    lines = _lines([(4, VERSE1), (12, VERSE2)])
    m = _map(_words(lines), _ref(lines))
    assert m["verse1_bar"] == 4 and m["chorus_bars"] == []
    assert m["sections"][1]["level"] != "high"
    assert "no repeated chorus" in m["sections"][1]["evidence"]["doubts"]


def test_reads_audio_levels_and_vocal_stem(tmp_path):
    sf = pytest.importorskip("soundfile")
    rate = 8000
    lines = _lines()
    audio = np.zeros(int(DURATION * rate), np.float32)
    for w in _words(lines):
        audio[int(w["start"] * rate):int(w["end"] * rate)] = 0.3
    sf.write(tmp_path / "vocals.wav", audio, rate)
    sf.write(tmp_path / "mix.wav", audio + 0.05, rate)
    m = SM.song_map(tmp_path / "mix.wav", tmp_path / "vocals.wav", STARTS, words=_words(lines), lyrics=_ref(lines),
                    duration_s=DURATION)
    assert m["verse1_bar"] == 4 and m["chorus_bars"] == [12, 28]
    assert not any("not read" in w for w in m["warnings"])


def test_command_line_prints_a_table_without_lyrics(tmp_path, monkeypatch, capsys):
    from djai.lean import grid
    lines = _lines()
    (tmp_path / "songs").mkdir()
    (tmp_path / "songs" / "01 - Nobody - Invented.mp3").write_bytes(b"")
    stems = tmp_path / "stems" / "01 - Nobody - Invented"
    stems.mkdir(parents=True)
    (stems / "words.json").write_text(json.dumps({"words": _words(lines)}))
    monkeypatch.setattr(grid, "estimate_beats", lambda p: (np.zeros(0), np.asarray(STARTS)))
    seen = {}

    def fake(title, artist, duration, **kw):
        seen.update(title=title, artist=artist)
        return [{**_ref(lines), "trackName": "Invented", "artistName": "Nobody"}]
    monkeypatch.setattr(lyrics_ref, "search_lrclib", fake)
    assert SM.main([str(tmp_path / "songs"), "--stems", str(tmp_path / "stems"), "--json", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert seen == {"title": "Invented", "artist": "Nobody"}
    assert "lyrics+words" in out and "verse 4-12" in out and "chorus 12-20" in out
    _assert_no_lyric_text(out, lines)
    assert json.loads((tmp_path / "out" / "01 - Nobody - Invented_map.json").read_text())["verse1_bar"] == 4


def test_opening_prechorus_is_verse_one_without_loudness():
    from djai.lean.structure.checks import opening_prechorus_is_verse

    sections = [{"label": label, "index": 0, "start_bar": 8 * i}
                for i, label in enumerate(["prechorus", "chorus", "verse"])]
    out, warnings = opening_prechorus_is_verse(sections)
    assert [(s["label"], s["index"]) for s in out] == [("verse", 0), ("chorus", 0), ("verse", 1)]
    assert len(warnings) == 1 and sections[0]["label"] == "prechorus"     # the input is left as it was


@pytest.mark.parametrize("record", [_ref, lambda lines: {"found": False}], ids=["lyrics", "words only"])
def test_short_first_verse_is_not_passed_over_silently(record):
    lines = _lines([(4, VERSE1[:2]), (8, CHORUS), (16, VERSE2), (24, CHORUS)])
    m = _map(_words(lines), record(lines))
    assert m["verse1_bar"] == 4 or m["verse1_confidence"] <= SM.DOUBTED
    if m["verse1_bar"] != 4:
        assert any("verse 1 may be earlier" in w for w in m["warnings"])


def test_verse_two_follows_the_chorus_after_verse_one():
    sections = [{"label": label, "start_bar": start, "end_bar": start + 8, "confidence": 1.0, "level": "high",
                 "first_word_s": None, "evidence": {"doubts": []}}
                for label, start in [("chorus", 0), ("verse", 8), ("verse", 16), ("chorus", 24), ("verse", 32)]]
    result = {**SM._empty(), "sections": sections}
    SM._cues(result, np.zeros(0), np.arange(NBARS + 1) * BAR, 0.5, 0)
    assert result["verse1_bar"] == 8 and result["verse2_bar"] == 32


def test_two_heard_words_cannot_accept_lyrics():
    lines = _lines()
    m = _map(_words(lines)[:2], _ref(lines))
    assert m["source"] != "lyrics+words" and "too few words" in m["lyrics"]["status"]


def test_grid_that_misses_the_singing_is_said():
    lines = _lines()
    m = _map(_words(lines), _ref(lines), bars=[30.0 + k * BAR for k in range(40)])
    assert any("does not cover the singing" in w for w in m["warnings"])
    assert m["verse1_confidence"] is None or m["verse1_confidence"] < SM.MEDIUM


SCENE = ["you never told me about the letter", "sit down we have to talk", "not here they will listen"]


def test_talk_that_is_in_no_lyric_line_is_reported_by_its_times_only():
    lines = _lines()
    m = _map(_words([(k * 2.0, t) for k, t in enumerate(SCENE)]) + _words(lines), _ref(lines))
    assert len(m["unmatched_words"]) >= 15 and all(b <= 8.0 for _, b in m["unmatched_words"])
    assert _map(_words(lines), _ref(lines))["unmatched_words"] == []
    assert _map(_words(lines))["unmatched_words"] is None
    _assert_no_lyric_text(m, lines)


def test_the_lyric_times_are_fitted_to_a_file_with_something_in_front():
    lines = _lines()
    heard = _words(lines[2:])                                      # the first two lines are not transcribed
    m = _map(heard, _ref([(t - 8.0, text) for t, text in lines]))
    assert m["fit"]["offset_s"] == pytest.approx(8.0, abs=0.3) and m["fit"]["agreeing"] >= 3
    first = m["timed_lines"][0]
    assert first["at"] == pytest.approx(4.0, abs=0.2) and not first["heard"] and first["words"] >= 2
    assert m["timed_lines"][2]["heard"]
    _assert_no_lyric_text(m, lines)


def test_without_agreeing_lines_there_are_no_fitted_times():
    lines = _lines()
    m = _map(_words(lines), _ref([(float(i * i * 3), text) for i, (_, text) in enumerate(lines)]))
    assert m["fit"] is None and m["timed_lines"] == []


def test_called_names_and_the_title_are_not_real_lines():
    lines = _lines()
    calls = [(0.0, "The Invented Ones"), (2.0, "go go go go"), (4.0, "invented")]
    m = _map(_words(calls) + _words(lines), _ref([*calls, *lines]))
    assert [x["words"] for x in m["timed_lines"][:3]] == [0, 0, 0]


def test_the_first_lyric_line_heard_is_reported_wherever_verse_1_is():
    lines = _lines()
    m = _map(_words(lines), _ref([(t + 30.0, text) for t, text in lines]))      # the file's own times are wrong
    assert m["first_line"] == {"at": 4.0, "s": 8.0}
    assert _map(_words(lines))["first_line"] is None


def test_called_out_words_written_as_lyric_lines_are_not_the_first_line():
    lines = _lines()
    calls = [(0.0, "yeah oh woo uh"), (2.0, "oh yeah woo")]
    m = _map(_words(calls) + _words(lines), _ref([*calls, *lines]))
    assert m["first_line"]["at"] == 4.0 and m["unmatched_words"] == []


def test_one_single_line_followed_by_calls_is_not_where_the_lyrics_begin():
    lines = _lines()
    early = [(0.0, "somebody left the window open"), (2.0, "oh yeah woo")]
    m = _map(_words(early) + _words(lines), _ref([*early, *lines]))
    assert m["first_line"]["at"] == 4.0


def test_verse_1_is_never_null_when_the_first_lines_match():
    lines = _lines([(4, CHORUS), (12, CHORUS)])
    m = _map(_words(lines), _ref(lines))
    assert m["verse1_bar"] == 4


# ---------------------------------------------------------------- the first time a line is sung
def _missed_opening(heard_share=0.6):
    """Verse 1 from bar 4, badly heard, and again from bar 36, heard in full; the published text has it once and no times."""
    sung = [*_lines(OPENING), *_lines([(36, VERSE1)])]
    words = []
    for t, text in sung:
        said = text.split()
        keep = said if t >= 12 * BAR else said[:max(3, int(np.ceil(heard_share * len(said))))]
        words += [{"start": t + 0.25 * k, "end": t + 0.25 * k + 0.2, "word": w, "p": 0.9} for k, w in enumerate(keep)]
    published = "\n".join(text for _, text in _lines(OPENING))
    return words, {"found": True, "provider": "lrclib", "id": 1, "duration": DURATION, "plainLyrics": published}


def test_a_clearer_repeat_does_not_move_the_first_line():
    words, lyrics = _missed_opening()
    got = _map(words, lyrics)
    assert got["first_line"]["at"] == pytest.approx(4.0, abs=0.1)


def test_the_opening_is_looked_for_again_before_the_place_found():
    words, lyrics = _missed_opening()
    lines = SM._placed_by_text(lyrics, words, DURATION, "Invented")
    late = [{**line, "onset": line["onset"] + 32 * BAR, "end": line["end"] + 32 * BAR} if line["onset"] < 12 * BAR else line for line in lines]      # as if only the repeat had matched
    late = [*late[:4], *[{**x, "onset": x["onset"] + 80 * BAR, "end": x["end"] + 80 * BAR} for x in late[4:]]]
    assert late[SM._first_of_two(late)]["onset"] == pytest.approx(36 * BAR, abs=0.3)
    found, at = SM._opening(lyrics, words, late, DURATION, "Invented")
    assert found[at]["onset"] == pytest.approx(4 * BAR, abs=0.3)


def test_a_sung_part_called_intro_becomes_the_first_verse():
    def part(label, index, a, b):
        return {"label": label, "index": index, "start_bar": a, "end_bar": b, "first_word_s": None, "confidence": 0.8, "level": "high", "evidence": {"doubts": []}}
    result = {"sections": [part("intro", 0, 0, 16), part("chorus", 0, 16, 24), part("verse", 0, 24, 32)], "warnings": []}
    SM._sung_opening(result, 8, 16.2)
    assert [(s["label"], s["index"], s["start_bar"], s["end_bar"]) for s in result["sections"]] == [
        ("intro", 0, 0, 8), ("verse", 0, 8, 16), ("chorus", 0, 16, 24), ("verse", 1, 24, 32)]
    assert result["verse1_bar"] == 8 and result["sections"][1]["level"] != "high"
    before = json.dumps(result)
    SM._sung_opening(result, 9, 18.0)                                   # already a verse
    assert json.dumps(result) == before
