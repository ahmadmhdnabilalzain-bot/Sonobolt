"""PR-9 follow-up: the clean-edit checks on the espeak words of the PR #352 synthetic set (tools/analysis/synth_testset.py).

Real synthesised speech at labelled times, on a vocal stem and in the full mix. Skipped when espeak-ng is not installed
(the numpy-only version of the same checks is tests/test_analysis_clean_edit.py). Offensive strings come from the word-list
file by property, none are written here.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

pytestmark = [pytest.mark.slow,
              pytest.mark.skipif(shutil.which("espeak-ng") is None, reason="espeak-ng not installed")]

from djai.lean.analysis import align_audio, clean_edit, explicit  # noqa: E402
from djai.lean.analysis.explicit import load_wordlist  # noqa: E402
from tools.analysis import synth_testset as S  # noqa: E402

SR = S.SR
NEUTRAL = ["river", "window", "garden", "paper", "silver", "morning", "bridge", "island"]


def _terms(k: int) -> list[dict]:
    out, seen = [], set()
    for e in load_wordlist("en").entries:
        if e.phrase or e.needs or e.unless or e.category in seen or e.category == "violence":
            continue
        if explicit.lookup(e.term) is not None:
            seen.add(e.category)
            out.append({"term": e.term, "category": e.category})
        if len(out) == k:
            break
    return out


@pytest.fixture(scope="module")
def track():
    bad = _terms(3)
    order = list(NEUTRAL)
    for k, b in enumerate(bad):
        order.insert(2 + k * 3, b)
    seq = [dict(word=(w["term"] if isinstance(w, dict) else w), explicit=isinstance(w, dict),
                category=w["category"] if isinstance(w, dict) else None, speed=140, pitch=45) for w in order]
    rules = S.load_rules()
    recipe = dict(group="constant", genre="pop", key_code=7, tempo=100.0, index=1, words=True)
    plan = S.plan_track(recipe, rules, dict(seed=11, ci=True, min_dur=24, max_dur=30, word_seq=lambda rng: seq))
    mix, truth, stems = S.render_track(plan, tts=True, want_stems=True)
    words = [{"id": i, "text": w["word"], "start_s": w["start_s"], "end_s": w["end_s"], "lang": "en"}
             for i, w in enumerate(truth["words"])]
    lyr = clean_edit.apply(None, explicit.apply(None, {"words": words, "explicit": False, "limits": []}))
    return mix, stems, truth, words, lyr


def _stereo(a: np.ndarray) -> np.ndarray:
    a = np.asarray(a)
    return a.T if a.ndim == 2 and a.shape[0] <= 2 else a


def test_the_matcher_flags_exactly_the_planted_explicit_words(track):
    _, _, truth, words, lyr = track
    planted = {i for i, w in enumerate(truth["words"]) if w["explicit"]}
    assert len(planted) >= 2
    assert {i for s in lyr["clean"]["spans"] for i in s["word_ids"]} == planted


@pytest.mark.parametrize("where", ["vocal_stem", "full_mix"])
def test_recall_collateral_clicks_and_exactness_on_espeak_words(track, where):
    mix, stems, _, words, lyr = track
    audio = _stereo(stems["vocal"] if where == "vocal_stem" else mix)
    spans = lyr["clean"]["spans"]
    out, rep = clean_edit.clean_track(audio, SR, spans, words)
    assert rep["status"] == "ok" and rep["method"] == "mute", rep["attempts"]
    r = rep["report"]
    assert all(s["removed"] and s["energy_after"] == 0.0 for s in r["spans"]) and len(r["spans"]) == len(spans)
    assert r["active_frames_after"] == 0 and r["samples_changed_outside"] == 0
    assert r["neighbours_checked"] >= len(spans) and r["neighbour_min_energy_ratio"] >= 0.95
    assert r["click_worst_ratio_edited"] <= 1.0 and r["click_worst_ratio_removed"] <= 1.0
    al = align_audio.prove_aligned(audio, out, SR, spans, win_s=2.0)
    assert al["aligned"] and al["offset_samples"] == 0 and al["max_abs_drift_samples"] == 0


def test_the_stem_path_resums_with_the_other_stems(track):
    _, stems, _, words, lyr = track
    vocal = _stereo(stems["vocal"])
    others = [_stereo(v) for k, v in stems.items() if k != "vocal"]
    out, rep = clean_edit.clean_track(vocal, SR, lyr["clean"]["spans"], words)
    mix = clean_edit.clean_mix(others, out)
    assert rep["status"] == "ok" and mix.shape == vocal.shape
