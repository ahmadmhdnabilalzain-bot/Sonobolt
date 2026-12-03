"""Fast lock of the structure logic (DJAI-122, 127) on synthetic songs, plus the manifest tool.

The corpus check is ``tools/qa/structure_lock.py``, which needs the 40 songs. These fixtures run in CI: each
goes through ``build_structure`` and its JSON (floats rounded, so a last-digit difference between platforms does
not count) must hash to the locked value. They establish that the code did not change results on these inputs,
nothing about musical quality. After a deliberate rule change, print the new hashes with ``_digest``.

The reference-path hashes changed once for the added ``evidence`` key (hashes and times of the reference lines); with
that key removed every one of them reproduced its earlier value, and the ASR-only and no-lyrics fixtures are unchanged."""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import djai
from djai.lean import structure as S
from test_lean_structure import _record as _rec_a, _ref, _song, _words
from test_lean_structure_asr import CHORUS as ASR_CHORUS, VERSE1 as ASR_V1, VERSE2 as ASR_V2, VERSE3 as ASR_V3
from test_lean_structure_asr import _record as _rec_asr, _words_for
from test_lean_structure_phrase import _feat
from test_lean_structure_reference import CHORUS, PRE, VERSE1, VERSE2, _lines, _record as _rec_ref
from test_lean_structure_reference import _ref as _ref_id, _words as _words_ref

SONG_FEATURES = [(0, "i"), (4, "v"), (12, "p"), (16, "c"), (24, "v2"), (32, "p"), (36, "c"), (44, "o")]
PLAN = [(4, VERSE1), (12, PRE), (16, CHORUS), (24, VERSE2), (32, PRE), (36, CHORUS)]
HOOK = CHORUS[:1]
TITLE = "and the river runs home"
STANZA_A = ["slow clouds over the old stone mill", "quiet barges drift along the canal", "candle smoke above the window sill"]
STANZA_B = ["morning frost along the garden wall", "lanterns swinging on the harbour rail", "every sparrow answers to the call"]
BLOCK_N = ["never asked for what they owe", "never asked for what they know", "but i know"]
ONE_BAR = 2.0
ASR_PLAN = [(4, ASR_V1), (12, ASR_CHORUS), (20, ASR_V2), (28, ASR_CHORUS), (36, ASR_V3), (44, ASR_CHORUS)]
ASR_FEATURES = [(0, "i"), (4, "v"), (12, "c"), (20, "v2"), (28, "c"), (36, "v3"), (44, "c"), (52, "o")]


def _vocal_env(lines, seconds=130.0, hop=0.01):
    """Stem envelope (dB): quiet, with a clear rise 0.1 s after each line's reference time."""
    env = np.full(int(seconds / hop), -60.0)
    for ln in lines:
        a = int((ln["t"] + 0.1) / hop)
        env[a:a + 90] = -12.0
    return env, hop


def _plain(plan, **kw):
    lines = _lines(plan)
    return {"record": _rec_ref(**kw), "words": _words_ref(lines), "ref": _ref_id(lines)}


def _refrain():
    """Stanzas ending on the title line, then the title-free block; no features."""
    text = STANZA_A + [TITLE] + STANZA_B + [TITLE] + BLOCK_N + STANZA_A + [TITLE] + BLOCK_N + STANZA_B + [TITLE] \
        + BLOCK_N + STANZA_A + [TITLE]
    lines = [{"t": (4 + 2 * k) * ONE_BAR, "text": t} for k, t in enumerate(text)]
    ref = {**_ref_id(lines), "trackName": "The River Runs Home"}
    return {"record": _rec_ref(nbars=80, loud=()), "words": _words_ref(lines), "ref": ref}


def _title_block():
    """A title line in a repeated block other than the most repeated one: the title-block rule."""
    verse = ["golden rain is falling here", "summer sun is shining there"]
    blk = ["take me up to the moon tonight", "only we know how to fly"]
    other = ["hey hey ho we go", "round and round we go"]
    plan = [(4, verse), (8, other), (12, blk), (16, other), (20, ["waves are crashing on the shore", "seagulls fly"]),
            (24, other), (28, blk), (32, other)]
    lines = _lines(plan)
    return {"record": _rec_ref(nbars=60, loud=((12, 16), (28, 32))), "words": _words_ref(lines),
            "ref": {**_ref_id(lines), "trackName": "Up To The Moon"}}


def _labelled():
    lines = _lines(PLAN)
    secs = [{"label": "Verse 1", "kind": "verse", "lines": [0, 3]}, {"label": "Chorus", "kind": "chorus", "lines": [4, 9]},
            {"label": "Verse 2", "kind": "verse", "lines": [10, 13]}, {"label": "Chorus", "kind": "chorus", "lines": [14, 19]}]
    return {"record": _rec_ref(), "words": _words_ref(lines), "ref": _ref_id(lines, rid=7),
            "section_ref": {"version": 1, "lrclib_id": 7, "n_lines": 20, "source": "x", "source_type": "lyrics_site",
                            "sections": secs}}


def _asr(plan, **kw):
    return {"record": _rec_asr(), "words": _words_for(plan), "ref": None, **kw}


def _quiet_opening():
    """Sparse sung opening and a later chorus over stripped drums (level and breakdown rules)."""
    fix = _plain(PLAN, loud=((16, 24), (36, 44)))
    fix["record"]["bars"]["mix_db"][4:12] = [-45.0] * 8
    feat = _feat(64, SONG_FEATURES, drums_from=4)
    feat["db"]["drums"][36:41] = [-90.0] * 5
    return {**fix, "features": feat}


def _fixtures():
    song = _song()
    return {
        "lyrics": {"record": _rec_a(), "words": _words(song), "ref": _ref(song)},
        "lyrics_phrase": {"record": _rec_a(), "words": _words(song), "ref": _ref(song),
                          "features": _feat(60, SONG_FEATURES, drums_from=4)},
        "lyrics_pickup": {"record": _rec_a(), "words": _words(_song(pickup=0.3)), "ref": _ref(_song(pickup=0.3))},
        "lyrics_onsets": {"record": _rec_a(), "words": _words(song), "ref": _ref(song), "vocal_env": _vocal_env(song)},
        "hook_mentions": _plain([(0, HOOK), *PLAN, (48, HOOK), (50, HOOK)]),
        "long_chorus": _plain([(4, VERSE1), (12, PRE), (16, CHORUS * 2 + CHORUS[:2]), (36, VERSE2)], loud=((16, 36),)),
        "double_chorus": _plain([(4, VERSE1), (12, PRE), (16, CHORUS), (24, VERSE2), (32, PRE), (36, CHORUS), (44, CHORUS)],
                                loud=((12, 52),)),
        "unreferenced": {**_plain(PLAN), "words": _words_ref(_lines(PLAN) + _lines([(50, ASR_V1)]))},
        "refrain": _refrain(),
        "title_block": _title_block(),
        "published_labels": _labelled(),
        "quiet_opening": _quiet_opening(),
        "asr": _asr(ASR_PLAN),
        "asr_phrase": _asr(ASR_PLAN, features=_feat(72, ASR_FEATURES, drums_from=4)),
        "asr_misheard": _asr([(4, ASR_V1), (12, ASR_CHORUS), (20, ASR_V2),
                              (28, ["we are higher in the main"] + ASR_CHORUS[1:]), (36, ASR_V3), (44, ASR_CHORUS)]),
        "no_lyrics": {"record": _rec_a(), "words": [], "ref": None},
        "low_coverage": {"record": _rec_a(), "words": _words_for(ASR_PLAN), "ref": _ref(song)},
    }


def _rounded(x):
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, dict):
        return {k: _rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_rounded(v) for v in x]
    return x


def _digest(fixture: dict) -> str:
    fixture = dict(fixture)
    st = S.build_structure(fixture.pop("record"), fixture.pop("words"), fixture.pop("ref"), **fixture)
    plain = json.loads(json.dumps(st, default=S._json_default))
    return hashlib.sha256(json.dumps(_rounded(plain), ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


LOCKED = {
    "asr": "e5d4be22c115d6e9",
    "asr_misheard": "920112e9ce255875",
    "asr_phrase": "6a7e290a86734819",
    "double_chorus": "37aa8912685038fa",
    "hook_mentions": "992495f5123ed986",
    "long_chorus": "1f5600d6a3ebb33a",
    "low_coverage": "6bb5167b2fb102c3",
    "lyrics": "f548fc2b55310df4",
    "lyrics_onsets": "964edd3d8b39dc16",
    "lyrics_phrase": "f4191b9cac16da8e",
    "lyrics_pickup": "0b4c49894845185d",
    "no_lyrics": "fe82371f29c1a9a1",
    "published_labels": "03d06e1ee780278f",
    "quiet_opening": "1b7f3184b471cfe0",
    "refrain": "dbd22707404f2a1a",
    "title_block": "5fe5837f6b124e36",
    "unreferenced": "4068314189c5e72d",
}


@pytest.mark.parametrize("name", sorted(LOCKED))
def test_fixture_result_is_unchanged(name):
    assert _digest(_fixtures()[name]) == LOCKED[name]


def test_every_fixture_is_locked():
    assert sorted(_fixtures()) == sorted(LOCKED)


# ------------------------------------------------------------------ the package keeps the module's interface
NAMES = """
VERSION METHOD MATCH_SIM PICKUP_BEATS INST_GAP_BARS LEAD_RULE LEAD_MAX_TOKENS LEAD_MAX_LINES
SUFFIX_MIN_CLASSES HOOK_PART FRAGMENT_GAP_BARS FRAGMENT_MIN_BARS VERSE_REPEAT_PART VERSE_REPEAT_POST
VERSE_RULE_POST_LINES TAIL_MAX_LINES TAIL_VOCAB REF_KIND_LABEL fold _SPLIT tokenize TokenSim clean_words
_align _line_results _local_offset _time_only_offset _monotonic _fill_unmatched align_lines line_classes
_occurrences _spread best_pattern chorus_lines _beat bar_position snap_start _bar_of_end _phrase_end
vocal_envelope onset_refiner _blocks TITLE_STOP title_tokens _has_title title_hook _chorus_tails _repeat_label
_sung_again _full_chorus _join_chorus_fragments _label_blocks sections_from_lines LEADIN_MAX_BARS
LEADIN_MAX_TOKENS LATTICE_WEIGHT STRENGTH_WEIGHT LEADIN_COST REPEAT_WEIGHT CHORUS_LEN_COST PHASE_WINDOW
CLARITY_FULL EARLY_COSTS EARLY_MIN_PEAK MAX_PICKUP_BEATS MAX_PICKUP_STRONG STRONG_PEAK CHORUS_TAIL_PICKUP
MAX_LATE_BEATS phase_clarity peak_strength lattice_clarity _late_cost _pickup_cost _word_relation
start_candidates _diag_sim _choose_joint repeat_consistency _chorus_end CHORUS_SPILL_BEATS SPLIT_REST_BARS
chorus_end phrase_snap pseudo_lines_pause VOCABLES VOCABLE_RUN_MIN VOCABLE_GAP_S LINE_PAUSE_S
LINE_STRONG_PAUSE_S LINE_MAX_TOKENS REPEAT_MIN_SCORE REPEAT_MIN_LAG_S REPEAT_MAX_ALIGN SPREAD_ASR
FAMILY_CHORUS REPEAT_VOTE REPEAT_LINK SEG_PAUSE_W SEG_CAP_W SEG_STOP_W SEG_COMMA_W SEG_LINE_COST SEG_SHORT_W
SEG_MIN_TOKENS SEG_LONG_W SEG_OPT_TOKENS asr_tokens line_starts_dp _sw_best repeat_alignments REPEAT_BREAK
_piece_score _extend _trim_ends _split_alignment ONSET_LEAD_S ONSET_LONG_S ONSET_SHORT_ADD_S ONSET_WINDOW_S
calibrated_onset pseudo_lines _trim_prechorus _extend_chorus_heads HEAD_LINE_SIM FAMILY_MIN_TOKENS
FAMILY_ADJ_S repeat_family SPLICE_MIN_WORDS SPLICE_WEAK_MATCH splice_unreferenced _merge_timed
sections_from_analysis pick_cues check_cues _load_words build_structure VOCAL_VERSE_MIN_BARS QUIET_DB
SILENT_DB LYRIC_LABELS level_check_sections BREAKDOWN_DRUMS_DB BREAKDOWN_MIN_BARS split_breakdowns
vocal_gap_verses structure_qa _public run_track _json_default FEATURES_FILE load_or_compute_features _summary
main
"""


def test_every_name_of_the_former_module_is_still_importable():
    assert [n for n in NAMES.split() if not hasattr(S, n)] == []


def test_module_command_still_runs():
    src = Path(djai.__file__).resolve().parents[1]
    out = subprocess.run([sys.executable, "-m", "djai.lean.structure", "--help"], capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(src)})
    assert out.returncode == 0 and "--import-sections" in out.stdout


# ------------------------------------------------------------------ the corpus manifest tool
def _tool():
    path = Path(__file__).resolve().parents[1] / "tools" / "qa" / "structure_lock.py"
    spec = importlib.util.spec_from_file_location("structure_lock", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _row(tool, value="a", inputs="i"):
    return {"inputs": inputs, **{m: value for m in tool.MODES}}


def test_compare_names_each_kind_of_difference():
    tool = _tool()
    locked = {"01": _row(tool), "02": _row(tool), "03": _row(tool)}
    assert tool.compare(locked, {k: dict(v) for k, v in locked.items()}) == []
    current = {"01": {**_row(tool), "asr_only": "b"}, "02": _row(tool, inputs="j"), "04": _row(tool)}
    assert tool.compare(locked, current) == [
        "01 asr_only: result changed",
        "02: inputs changed since the lock (results cannot be compared)",
        "03: only in the manifest",
        "04: only in the rebuild",
    ]


def test_input_hash_follows_the_cached_files(tmp_path):
    tool = _tool()
    (tmp_path / "analysis.json").write_text("{}")
    first = tool.input_hash(tmp_path)
    assert tool.input_hash(tmp_path) == first
    (tmp_path / "asr.json").write_text("{}")
    assert tool.input_hash(tmp_path) != first


def test_manifest_holds_hashes_for_all_songs_and_nothing_else():
    tool = _tool()
    songs = json.loads(tool.MANIFEST.read_text(encoding="utf-8"))["songs"]
    assert sorted(songs) == [f"{k:02d}" for k in range(1, 41)]
    for row in songs.values():
        assert set(row) == {"inputs", *tool.MODES}
        assert all(len(v) == 64 and set(v) <= set("0123456789abcdef") for v in row.values())
