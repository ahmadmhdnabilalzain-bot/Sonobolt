"""lyrics_ref hardening: LRC parser table, title/artist cleaner and query ladder, matcher fixtures (with a "must
reject" half), wrong-song guard, and tools/lyrics/asr_vs_ref. Every lyric string here is invented for the test."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from djai.lean import lyrics_ref as L                      # noqa: E402
from djai.lean.analysis import metadata as M                # noqa: E402
from djai.lean.structure.alignment import align_lines       # noqa: E402
from tools.lyrics import asr_vs_ref as AV                   # noqa: E402


# ------------------------------------------------------------------ parse_lrc edge-case table
def _t(text):
    return [(round(e["t"], 3), e["text"]) for e in L.parse_lrc(text)]


@pytest.mark.parametrize("lrc, expected", [
    ("[00:01.5] one", [(1.5, "one")]),                                   # 1-digit fraction = tenths
    ("[00:01.50] one", [(1.5, "one")]),                                  # 2 digits = hundredths
    ("[00:01.500] one", [(1.5, "one")]),                                 # 3 digits = ms
    ("[00:01.05] one", [(1.05, "one")]),                                 # leading zero is not tenths
    ("[00:01.005] one", [(1.005, "one")]),
    ("[00:01] one", [(1.0, "one")]),                                     # no fraction
    ("[00:01:25] one", [(1.25, "one")]),                                 # mm:ss:xx
    ("[01:02.25]  spaced   out  ", [(62.25, "spaced out")]),
    ("[00:05.00][00:15.00][01:05.00]again", [(5.0, "again"), (15.0, "again"), (65.0, "again")]),
    ("[00:20.00]b\n[00:10.00]a", [(10.0, "a"), (20.0, "b")]),             # sorted
    ("[00:03.00]", [(3.0, "")]),                                         # gap marker kept
    ("[99:00.00] late", [(5940.0, "late")]),
    ("no stamp here\n[00:02.00] kept", [(2.0, "kept")]),
    ("  [00:02.00] leading space", [(2.0, "leading space")]),
    ("[00:02.00] mid [00:09.00] stamp stays text", [(2.0, "mid [00:09.00] stamp stays text")]),
    ("", []),
    (None, []),
])
def test_parse_lrc_table(lrc, expected):
    assert _t(lrc) == expected


@pytest.mark.parametrize("header, expected_t", [
    ("[offset:+500]", 9.5),      # positive = lyrics earlier: 10.0 - 0.5
    ("[offset:-500]", 10.5),
    ("[offset:0]", 10.0),
    ("[offset: 1500 ]", 8.5),
    ("[offset:abc]", 10.0),      # unreadable -> ignored
])
def test_offset_is_milliseconds_and_positive_means_earlier(header, expected_t):
    r = L.parse_lrc_ex(f"{header}\n[00:10.00]line one")
    assert r["lines"][0]["t"] == pytest.approx(expected_t)
    assert r["offset_s"] == pytest.approx(expected_t - 10.0)


def test_offset_clamps_at_zero_and_shifts_every_stamp():
    r = L.parse_lrc("[offset:+2000]\n[00:01.00]a\n[00:05.00][00:09.00]b")
    assert [round(e["t"], 2) for e in r] == [0.0, 3.0, 7.0]


def test_enhanced_word_tags_become_word_times_not_text():
    r = L.parse_lrc_ex("[00:10.00]<00:10.00>neon <00:10.50>rivers <00:11.20>hum <00:11.80>")["lines"][0]
    assert r["text"] == "neon rivers hum" and "<" not in r["text"]
    assert [(w["text"], w["t"]) for w in r["words"]] == [("neon", 10.0), ("rivers", 10.5), ("hum", 11.2)]
    assert "words" not in L.parse_lrc("[00:10.00]plain line")[0]


def test_enhanced_words_follow_offset_and_second_stamp():
    r = L.parse_lrc("[offset:+500]\n[00:10.00][00:30.00]<00:10.00>aa <00:10.40>bb")
    assert [round(w["t"], 2) for w in r[0]["words"]] == [9.5, 9.9]
    assert [round(w["t"], 2) for w in r[1]["words"]] == [29.5, 29.9]
    assert all("<" not in e["text"] for e in r)


def test_header_and_credit_lines_are_dropped_not_lyrics():
    lrc = "\n".join([
        "[ar:Some Artist]", "[ti:Some Title]", "[by:someone]", "[length:03:30]",
        "[00:00.00]Lyrics by: Jane Doe", "[00:00.00]Written by John Roe", "[00:00.50]Produced by Nobody",
        "[00:01.00]作词 : 某人", "[00:01.20]الكلمات: فلان",
        "[00:12.00]the lamps are low tonight", "[00:16.00]Written by the river, sung by the sea"])
    r = L.parse_lrc_ex(lrc)
    assert [e["text"] for e in r["lines"]] == ["the lamps are low tonight", "Written by the river, sung by the sea"]
    assert r["dropped"] == 4 + 5


def test_credit_pattern_is_not_applied_after_the_first_sung_line():
    lrc = "[00:05.00]sung first\n[00:09.00]Written by: someone inside the song"
    assert len(L.parse_lrc(lrc)) == 2


def test_credit_lines_do_not_move_the_alignment():
    words = _words("neon rivers hum above the harbour tonight and we sing again")
    base = [{"t": 1.0, "text": "neon rivers hum above"}, {"t": 4.0, "text": "the harbour tonight and we sing again"}]
    with_credit = L.parse_lrc("[00:00.00]Lyrics by: Jane Doe\n[00:01.00]neon rivers hum above\n"
                              "[00:04.00]the harbour tonight and we sing again")
    a, ia = align_lines(base, words, 10.0, gate=None)
    b, ib = align_lines(with_credit, words, 10.0, gate=None)
    assert len(a) == len(b) == 2 and ia["coverage"] == ib["coverage"] and ia["offset_s"] == ib["offset_s"]


# ------------------------------------------------------------------ one cleaner, artists, ladder
@pytest.mark.parametrize("raw, query", [
    ("Song (Remix)", "Song"), ("Song (Club Remix)", "Song"), ("Song - Radio Edit", "Song"),
    ("Song (Radio Edit)", "Song"), ("Song (Official Video)", "Song"), ("Song (Lyrics)", "Song"),
    ("Song [Explicit]", "Song"), ("Song (Official Music Video) [HD]", "Song"), ("Song (feat. X)", "Song"),
    ("Song (Live at Wembley)", "Song"), ("Song - Remastered 2011", "Song"), ("Song | Official Audio", "Song"),
    ("Song (feat. X) [Remix]", "Song"), ("Plain Title", "Plain Title"), ("تملي معاك (Official Video)", "تملي معاك"),
])
def test_query_title_strips_noise(raw, query):
    assert L.clean_title(raw) == query


def test_remix_name_stays_in_the_metadata_record():
    m = M.build(tags={"title": "Song (Club Remix)", "artist": "A"})
    assert m["title"] == "Song (Club Remix)"
    assert M.variant_of("Song (Club Remix)") == "Club Remix"
    assert M.clean_title("Song [Explicit]") == "Song"      # the record drops plain noise
    assert M.build(tags={"title": "Song (Official Video)"})["title"] == "Song"


@pytest.mark.parametrize("artist, expected", [
    ("A feat. B", ["A", "B"]), ("A ft. B", ["A", "B"]), ("A ft B", ["A", "B"]), ("A featuring B", ["A", "B"]),
    ("A with B", ["A", "B"]), ("A & B", ["A", "B"]), ("A × B", ["A", "B"]), ("A vs. B", ["A", "B"]),
    ("A x B", ["A", "B"]), ("A, B; C", ["A", "B", "C"]), ("HUGEL/Topic/Arash", ["HUGEL", "Topic", "Arash"]),
    ("AC/DC", ["AC/DC"]), ("Without Me", ["Without Me"]), ("Maxx", ["Maxx"]), ("", []),
])
def test_split_artists(artist, expected):
    assert M.split_artists(artist) == expected
    assert L.primary_artist(artist) == (expected[0] if expected else "")


@pytest.mark.parametrize("text, placeholder", [
    ("Unknown", True), ("unknown artist", True), ("Track 01", True), ("Track 1", True), ("Audio Track 02", True),
    ("Untitled", True), ("", True), (None, True), ("غير معروف", True), ("  ", True),
    ("Unknown Pleasures", False), ("Track Star", False), ("99 Luftballons", False), ("1999", False),
])
def test_is_placeholder(text, placeholder):
    assert M.is_placeholder(text) is placeholder


def test_placeholder_tags_fall_through_to_the_file_name():
    m = M.build(tags={"title": "Track 01", "artist": "Unknown"}, filename="Real Artist - Real Title.mp3")
    assert (m["title"], m["artist"], m["source"]) == ("Real Title", "Real Artist", "filename")
    assert M.build(tags={"title": "Unknown Pleasures", "artist": "X"})["title"] == "Unknown Pleasures"


def test_query_ladder_orders_exact_then_brackets_then_track_number():
    assert M.query_ladder("01 - Song (Remix)", "A feat. B") == [
        ("01 - Song (Remix)", "A feat. B"), ("01 - Song", "A"), ("Song", "A")]
    assert M.query_ladder("Song", "A") == [("Song", "A")]
    assert M.query_ladder("Track 01", "A") == [] and M.query_ladder("", "A") == []
    assert M.query_ladder("Song", "Unknown") == [("Song", "")]


@pytest.mark.parametrize("title", ["99 Luftballons", "21 Guns", "1999", "2 Become 1"])
def test_real_numbers_in_titles_survive_every_rung(title):
    assert all(t == title for t, _ in M.query_ladder(title, "A"))


class _Resp:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class _Rec:
    def __init__(self, data=()):
        self.data, self.params = list(data), []

    def get(self, url, params=None, timeout=None, headers=None):
        self.params.append((url.rsplit("/", 1)[1], dict(params)))
        return _Resp(None, 404) if url.endswith("/get") else _Resp(self.data)


def test_search_uses_the_ladder_and_skips_placeholders():
    s = _Rec()
    assert L.search_lrclib("Track 01", "x", 200.0, session=s) == [] and s.params == []
    L.search_lrclib("01 - Song (Remix)", "A feat. B", 200.0, session=s)
    sent = [p for _, p in s.params]
    assert sent[0] == {"track_name": "01 - Song", "artist_name": "A", "duration": 200}
    assert {"track_name": "Song", "artist_name": "A"} in sent                       # number-stripped rung
    assert {"track_name": "01 - Song (Remix)", "artist_name": "A feat. B"} in sent  # exact rung


# ------------------------------------------------------------------ matcher fixtures
def _c(i, name, artist="A", dur=200, synced=True, **kw):
    return {"id": i, "trackName": name, "artistName": artist, "duration": dur,
            "syncedLyrics": "[00:01.00] x y z" if synced else None, "plainLyrics": "x y z", **kw}


@pytest.mark.parametrize("a, b, lo, hi", [
    ("Love", "Lovely Day", 0.0, 0.6),
    ("Yellow", "Yellow Submarine", 0.0, 0.69),
    ("Hello", "Hello Goodbye", 0.0, 0.69),
    ("Hotel California", "Hotel California", 1.0, 1.0),
    ("hotel   california!", "Hotel California", 1.0, 1.0),
    ("Hotel California", "Hotel Californa", 0.9, 1.0),
    ("تملي معاك", "تملي معاك", 1.0, 1.0),
    ("Alpha", "Zebra", 0.0, 0.3),
    ("", "x", 0.0, 0.0),
])
def test_sim(a, b, lo, hi):
    assert lo <= L._sim(a, b) <= hi


ACCEPT = [   # (candidates, duration, title, artist, expected id)
    ([_c(1, "Song", dur=200)], 201.0, "Song", "A", 1),
    ([_c(1, "Song", dur=200)], None, "Song", "A", 1),                                          # no duration known
    ([_c(1, "Song (Live)", dur=200)], 200.0, "Song", "A", 1),                                  # cleaned candidate title
    ([_c(1, "Song", "B"), _c(2, "Song", "A feat. B")], 200.0, "Song", "B", 1),                 # each credited artist
    ([_c(1, "Song", "A feat. B")], 200.0, "Song", "B", 1),
    ([_c(1, "Song - Remastered 2011", dur=200)], 200.0, "Song", "A", 1),
    ([_c(1, "Songg", dur=200), _c(2, "Song", dur=200)], 200.0, "Song", "A", 2),                # exact beats fuzzy
    ([_c(1, "Song", dur=215), _c(2, "Song", dur=201)], 200.0, "Song", "A", 2),                 # closer duration
    ([_c(1, "Song", synced=False, dur=200), _c(2, "Song", dur=204)], 200.0, "Song", "A", 2),   # synced preferred
]
REJECT = [   # (candidates, duration, title, artist): best_candidate must be None
    ([_c(1, "Lovely Day")], 200.0, "Love", "A"),                      # containment is not a match
    ([_c(1, "Love")], 200.0, "Lovely Day", "A"),
    ([_c(1, "Yellow Submarine")], 200.0, "Yellow", "A"),
    ([_c(1, "Song", "Totally Else")], 200.0, "Song", "A"),            # same title, other artist
    ([_c(1, "Song", dur=260)], 200.0, "Song", "A"),                   # another edit, outside tolerance
    ([_c(1, "Song", dur=140)], 200.0, "Song", "A"),
    ([_c(1, "Song", instrumental=True)], 200.0, "Song", "A"),
    ([_c(1, "Song", synced=False, plainLyrics=None)], 200.0, "Song", "A"),
    ([_c(1, "Different Name")], 200.0, "Song", "A"),
    ([], 200.0, "Song", "A"),
]


@pytest.mark.parametrize("cands, dur, title, artist, want", ACCEPT)
def test_matcher_accepts(cands, dur, title, artist, want):
    best = L.best_candidate(cands, dur, title, artist)
    assert best is not None and best["id"] == want


@pytest.mark.parametrize("cands, dur, title, artist", REJECT)
def test_matcher_rejects(cands, dur, title, artist):
    assert L.best_candidate(cands, dur, title, artist) is None


def test_duration_tolerance_boundary():
    assert L.best_candidate([_c(1, "Song", dur=220)], 200.0, "Song", "A") is not None
    assert L.best_candidate([_c(1, "Song", dur=221)], 200.0, "Song", "A") is None


# ------------------------------------------------------------------ wrong-song guard
def _words(text, t0=1.0, step=0.4):
    return [{"word": w, "start": t0 + i * step, "end": t0 + i * step + 0.3, "p": 0.9}
            for i, w in enumerate(text.split())]


SONG_A = ("neon rivers hum above the sleeping harbour tonight while paper lanterns drift toward the open water "
          "and we sing again beneath the copper moon until the morning light arrives")
SONG_B = ("quiet engines turn inside the winter factory where iron wheels remember every promise made "
          "by workers walking home across the frozen yard before the evening bell")


def _ref_lines(text, per=6):
    toks = text.split()
    return [{"t": float(i), "text": " ".join(toks[i:i + per])} for i in range(0, len(toks), per)]


def test_text_gate_accepts_a_match_and_rejects_another_song():
    ok = L.text_gate(_ref_lines(SONG_A), _words(SONG_A))
    bad = L.text_gate(_ref_lines(SONG_A), _words(SONG_B))
    assert ok["ok"] and ok["dice"] > 0.95
    assert not bad["ok"] and bad["dice"] < 0.5


def test_text_gate_tolerates_truncated_reference_and_garbled_asr():
    half = SONG_A.split()
    assert L.text_gate(_ref_lines(" ".join(half[:int(len(half) * 0.6)])), _words(SONG_A))["ok"]
    garbled = [w if i % 4 else w[::-1] for i, w in enumerate(SONG_A.split())]       # ~25% words wrong
    assert L.text_gate(_ref_lines(SONG_A), _words(" ".join(garbled)))["ok"]


def test_text_gate_edge_cases_do_not_raise():
    assert L.text_dice("", "abc") == 0.0 and L.text_dice("a", "a") == 0.0
    assert L.text_gate([], [])["ok"] and not L.text_gate([], [])["checked"]           # no evidence: not a rejection
    arabic = "تملي معاك دايما في قلبي وانا بحبك اكتر من الدنيا كلها يا حبيبي"
    assert L.text_gate([{"t": 0, "text": arabic}], _words(arabic))["ok"]


def test_align_lines_rejects_a_wrong_song_before_aligning():
    lines, info = align_lines(_ref_lines(SONG_A), _words(SONG_B), 30.0)
    assert lines == [] and info["rejected"] == "text_gate" and info["coverage"] == 0.0 and info["dice"] < 0.5
    lines, info = align_lines(_ref_lines(SONG_A), _words(SONG_A), 30.0)
    assert lines and "rejected" not in info and info["coverage"] > 0.5
    lines, info = align_lines(_ref_lines(SONG_A), _words(SONG_B), 30.0, gate=None)    # gate off: old behaviour
    assert lines and "rejected" not in info


# ------------------------------------------------------------------ tools/lyrics/asr_vs_ref
def _heard(text, drop=(), swap=None):
    out = []
    for i, w in enumerate(text.split()):
        if i in drop:
            continue
        out.append((swap or {}).get(i, w))
    return " ".join(out)


def test_wer_and_explicit_recall_are_computed_from_aligned_lines():
    ref_text = "neon rivers hum above the sleeping harbour tonight and we sing again beneath the copper moon"
    heard = _heard(ref_text, drop={6}, swap={3: "abode", 15: "moan"})          # 1 deletion + 2 substitutions
    words = _words(heard)
    lines, info = align_lines([{"t": 1.0, "text": ref_text}], words, 20.0)
    assert info["coverage"] == 1.0
    rep = AV.compare(lines, words, ["sleeping", "harbour", "moon"])
    assert rep["n_ref_tokens"] == 16 and rep["n_errors"] == 3 and rep["wer"] == pytest.approx(3 / 16, abs=1e-4)
    assert rep["n_ref_occurrences"] == 3 and rep["n_recalled"] == 1      # harbour dropped, moon misheard
    assert rep["explicit_listed"] == 3 and rep["coverage"] == 1.0


def test_perfect_asr_and_unmatched_lines():
    words = _words(SONG_A)
    ref = _ref_lines(SONG_A) + [{"t": 40.0, "text": "completely absent words appear nowhere inside this song"}]
    lines, _ = align_lines(ref, words, 30.0)
    rep = AV.compare(lines, words, [])
    assert rep["wer"] == 0.0 and rep["lines_scored"] < rep["lines"] and "recall" not in rep
    assert AV.compare([], [], ["x"])["wer"] is None


def test_report_is_numbers_only_and_leaks_no_lyric_text(tmp_path):
    d = tmp_path / "tr"
    d.mkdir()
    (d / "lyrics_ref.json").write_text(json.dumps({"found": True, "syncedLyrics": "\n".join(
        f"[00:{int(e['t']) + 1:02d}.00]{e['text']}" for e in _ref_lines(SONG_A))}))
    (d / "asr.json").write_text(json.dumps({"words": _words(SONG_A)}))
    (tmp_path / "explicit.txt").write_text("harbour\nlanterns\n")
    out = tmp_path / "report.json"
    assert AV.main(["--track-dir", str(d), "--explicit-list", str(tmp_path / "explicit.txt"), "--out", str(out)]) == 0
    text = out.read_text()
    rep = json.loads(text)
    assert rep["wer"] == 0.0 and rep["recall"] == 1.0
    assert all(isinstance(v, (int, float)) for v in rep.values())
    for w in SONG_A.split() + ["harbour", "lanterns"]:
        assert f'"{w}"' not in text and f" {w} " not in text
    with pytest.raises(ValueError):
        AV.numbers_only({"line": "some words"})


# ------------------------------------------------------------------ section evidence from the reference lines
from djai.lean.structure.refevidence import section_evidence      # noqa: E402

V1 = ["amber windows watch the sleepy town", "paper boats go drifting past the mill",
      "somebody left a candle on the stair", "morning finds the river running still"]
CH = ["hold the lantern high tonight", "we are brighter than the sky", "carry every little light", "never let the colours die"]
V2 = ["copper wires hum across the field", "children chase the shadows down the lane",
      "winter keeps a secret in the barn", "nobody remembers who left the rain"]
BR = ["slow the engines down", "listen to the tide"]


def _song(structure):
    """ref lines and Whisper words laid out one line per 3 s, in the given order of line lists."""
    ref, words, t = [], [], 2.0
    for block in structure:
        for text in block:
            ref.append({"t": t, "text": text})
            for k, w in enumerate(text.split()):
                words.append({"word": w, "start": t + 0.1 + k * 0.3, "end": t + 0.35 + k * 0.3, "p": 0.9})
            t += 3.0
    return ref, words, t


def test_chorus_lines_are_found_and_repeat_ids_are_stable():
    ref, words, end = _song([V1, CH, V2, CH, BR, CH])
    lines, info = align_lines(ref, words, end)
    assert info["coverage"] == 1.0
    ev = section_evidence(lines)
    kinds = [e["kind"] for e in ev["lines"]]
    assert ev["chorus_found"]
    assert kinds[:4] == ["verse_candidate"] * 4 and kinds[4:8] == ["chorus_candidate"] * 4
    assert kinds[8:12] == ["verse_candidate"] * 4 and kinds[12:16] == ["chorus_candidate"] * 4
    assert kinds[16:18] == ["verse_candidate"] * 2 and kinds[18:22] == ["chorus_candidate"] * 4
    ids = [e["repeat_id"] for e in ev["lines"]]
    assert ids[4:8] == ids[12:16] == ids[18:22]                              # same line sung again, same id
    assert len(set(ids[:4] + ids[8:12] + ids[16:18])) == 10                    # verse lines are all different
    assert [e["repeats"] for e in ev["lines"][4:8]] == [3] * 4
    blocks = [(b["kind"], b["n_lines"]) for b in ev["blocks"]]
    assert blocks == [("verse_candidate", 4), ("chorus_candidate", 4), ("verse_candidate", 4),
                      ("chorus_candidate", 4), ("verse_candidate", 2), ("chorus_candidate", 4)]
    ch_blocks = [b["block_id"] for b in ev["blocks"] if b["kind"] == "chorus_candidate"]
    assert len(set(ch_blocks)) == 1                                           # one chorus, three occurrences
    assert ev["lines"][4]["start_s"] == pytest.approx(lines[4]["onset"], abs=1e-3)
    # stable: same input -> same evidence; different timing (words shifted) -> same ids
    again = section_evidence(align_lines(ref, words, end)[0])
    assert again == ev
    shifted = [{**w, "start": w["start"] + 7.0, "end": w["end"] + 7.0} for w in words]
    ev2 = section_evidence(align_lines([{**r, "t": r["t"] + 7.0} for r in ref], shifted, end + 7.0)[0])
    assert [e["repeat_id"] for e in ev2["lines"]] == ids


def test_evidence_per_bar_and_no_evidence_cases():
    ref, words, end = _song([V1, CH, V2, CH])
    lines, _ = align_lines(ref, words, end)
    bars = [2.0 + 6.0 * i for i in range(int((end - 2.0) / 6.0) + 1)]          # a bar every 2 lines
    ev = section_evidence(lines, bars)
    assert ev["bars"][:2] == ["verse_candidate"] * 2 and ev["bars"][2:4] == ["chorus_candidate"] * 2
    assert len(ev["bars"]) == len(bars) - 1
    assert section_evidence([])["chorus_found"] is False and section_evidence(lines[:2])["lines"] == []
    no_repeat, w2, e2 = _song([V1, V2])
    assert not section_evidence(align_lines(no_repeat, w2, e2)[0])["chorus_found"]


# ------------------------------------------------------------------ the reference text never leaves the work dir
MARKER = "zxqmarkerphrase"


def test_reference_text_is_in_the_work_dir_only(tmp_path, monkeypatch, caplog, capsys):
    """Plant a marker in the reference text; it may be in <track>/lyrics_ref.json and nowhere else we write."""
    import logging
    caplog.set_level(logging.DEBUG)
    monkeypatch.delenv("DJAI_LYRICS_REF", raising=False)
    monkeypatch.setenv("DJAI_PRODUCTION", "1")
    d = tmp_path / "tracks" / "01"
    d.mkdir(parents=True)
    monkeypatch.setattr(L, "track_meta", lambda _d: {"title": "Song", "artist": "A", "duration": 200.0})
    lines_text = [f"{MARKER} {t}" if i == 4 else t for i, t in enumerate(V1 + CH + V2 + CH)]
    lrc = "\n".join(f"[{int(2 + 3 * i) // 60:02d}:{(2 + 3 * i) % 60:02d}.00]{t}" for i, t in enumerate(lines_text))
    sent = []

    class S:
        def get(self, url, params=None, timeout=None, headers=None):
            sent.append(dict(params))
            return _Resp(None, 404) if url.endswith("/get") else _Resp(
                [{"id": 1, "trackName": "Song", "artistName": "A", "duration": 200.0, "syncedLyrics": lrc}])

    ref = L.fetch_reference(d, session=S())
    assert ref and MARKER in (d / "lyrics_ref.json").read_text()                # the work dir holds it
    assert all(set(p) <= {"track_name", "artist_name", "duration", "q"} for p in sent)   # no audio, no text sent
    assert all(MARKER not in json.dumps(p) for p in sent)
    ref_lines = L.reference_lines(ref)
    words = _words(" ".join(lines_text))
    aligned, info = align_lines(ref_lines, words, 80.0)
    outputs = [json.dumps(section_evidence(aligned, [2.0 + 6 * i for i in range(12)])), json.dumps(info),
               json.dumps(AV.compare(aligned, words, ["night"]))]
    out = tmp_path / "report.json"
    out.write_text(outputs[2])
    outputs.append(out.read_text())
    outputs += [caplog.text, capsys.readouterr().out, capsys.readouterr().err]
    for o in outputs:
        assert MARKER not in o.lower() and "amber windows" not in o.lower()
    for f in tmp_path.rglob("*"):                                               # every file written, under tracks/ or not
        if f.is_file() and f != d / "lyrics_ref.json":
            assert MARKER not in f.read_text(errors="ignore")


def test_lookup_switch_timeout_and_failure_fallback(tmp_path, monkeypatch):
    d = tmp_path / "tracks" / "01"
    d.mkdir(parents=True)
    monkeypatch.setattr(L, "track_meta", lambda _d: {"title": "Song", "artist": "A", "duration": 200.0})
    for v in ("off", "OFF", "0", "false"):
        monkeypatch.setenv("DJAI_LYRICS_REF", v)
        assert not L.lookup_allowed()
    monkeypatch.delenv("DJAI_LYRICS_REF")
    assert L.lookup_allowed()
    assert L.fetch_reference(d, session=_Rec()) is None                          # nothing found: no reference
    monkeypatch.setenv("DJAI_LYRICS_REF", "off")
    s = _Rec()
    assert L.fetch_reference(d, refresh=True, session=s) is None and s.params == []   # off: nothing sent
    monkeypatch.setenv("DJAI_LYRICS_REF", "on")
    monkeypatch.setenv("DJAI_LYRICS_REF_TIMEOUT_S", "3")
    assert L.request_timeout() == 3.0
    seen = {}

    class Boom:
        def get(self, url, params=None, timeout=None, headers=None):
            seen["timeout"] = timeout
            raise TimeoutError("slow")

    monkeypatch.setattr(L.time, "sleep", lambda s: None)
    assert L.fetch_reference(d, refresh=True, session=Boom()) is None            # failure -> ASR-only
    assert seen["timeout"] == 3.0
    n = len(list(d.glob("lyrics_ref.json")))
    assert n == 1                                                                # only the earlier not-found cache
