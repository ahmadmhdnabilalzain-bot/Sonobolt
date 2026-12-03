"""PR-9: censor spans, clean render, reverse retry, offset finder, leakage checks. Synthetic signals only.

The "words" are numpy harmonic bursts (pitch glide, attack/decay, moving formant) at known times, mixed with a
noise-and-bass backing, so the truth is exact. Offensive strings are not written here: they are taken from the
word-list file by property. The espeak words of the PR #352 generator are not used (no TTS in CI); the same
checks run on them in the measurement run.
"""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.analysis import align_audio, clean_edit, explicit, lyrics_record, record, schema
from djai.lean.analysis.explicit import load_wordlist

SR = 22050
RNG_SEED = 20261203


def _flagged_terms(k: int) -> list[str]:
    """k single-word list terms from different categories, no context rules, so a lone token is flagged."""
    seen, out = set(), []
    for e in load_wordlist("en").entries:
        if e.phrase or e.needs or e.unless or e.category in seen or e.category == "violence":
            continue
        tok = e.term
        hit = explicit.lookup(tok)
        if hit is not None and hit.category == e.category:
            seen.add(e.category)
            out.append(tok)
        if len(out) == k:
            break
    assert len(out) == k
    return out


NEUTRAL = ["river", "mountain", "window", "silver", "morning", "garden", "engine", "paper", "orange", "bridge",
           "summer", "candle", "ocean", "violin", "market", "island"]


def _word_signal(dur: float, f0: float, glide: float, seed: int) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * (1.0 + glide * t / dur)
    phase = 2 * np.pi * np.cumsum(f) / SR
    formant = 900 + 700 * t / dur
    sig = np.zeros(n)
    for h in range(1, 12):
        sig += np.sin(h * phase + 0.3 * h) * np.exp(-0.5 * ((h * f0 - formant) / 600.0) ** 2) / h
    env = np.minimum(1.0, t / 0.02) * np.exp(-2.2 * t / dur) * np.minimum(1.0, (dur - t) / 0.02)
    rng = np.random.default_rng(seed)
    return 0.5 * sig * env + 0.01 * rng.standard_normal(n) * env


def _song(flag_every: int = 4, nwords: int = 16, gap: float = 0.12, seed: int = RNG_SEED):
    """(vocal stem, others stem, words with ids/times, flagged ids). Word i = flagged when i % flag_every == 2."""
    rng = np.random.default_rng(seed)
    bad = _flagged_terms(3)
    t, words, flagged = 0.8, [], []
    total = int((0.8 + nwords * (0.45 + gap) + 1.0) * SR)
    vocal = np.zeros((total, 2))
    for i in range(nwords):
        dur = 0.22 + 0.04 * (i % 4)
        text = bad[(i // flag_every) % len(bad)] if i % flag_every == 2 else NEUTRAL[i % len(NEUTRAL)]
        sig = _word_signal(dur, 130 + 11 * (i % 7), 0.35 if i % 2 else -0.3, seed + i)
        a = int(round(t * SR))
        vocal[a:a + len(sig), 0] += sig
        vocal[a:a + len(sig), 1] += 0.9 * sig
        words.append({"id": i, "text": text, "start_s": a / SR, "end_s": (a + len(sig)) / SR, "lang": "en"})
        if i % flag_every == 2:
            flagged.append(i)
        t += dur + gap
    n = len(vocal)
    tt = np.arange(n) / SR
    bass = 0.2 * np.sin(2 * np.pi * 55 * tt) * (0.6 + 0.4 * np.sin(2 * np.pi * 2 * tt))
    noise = 0.03 * rng.standard_normal((n, 2))
    others = np.stack([bass, bass], axis=1) + noise
    return vocal, others, words, flagged


def _lyrics(words) -> dict:
    block = lyrics_record.build(type("C", (), {"asr": {"model": "m", "language": "en", "words": [
        {"word": w["text"], "start": w["start_s"], "end": w["end_s"], "p": 0.9} for w in words]}})())
    return explicit.apply(None, block)


def _plan(words):
    lyr = clean_edit.apply(None, _lyrics(words))
    return lyr, lyr["clean"]["spans"]


# ------------------------------------------------------------------ the censor-span list
def test_apply_lists_the_words_with_start_end_category_and_action_and_reads_no_audio():
    vocal, _, words, flagged = _song()
    lyr, spans = _plan(words)
    assert lyr["clean"]["available"] is True and lyr["clean"]["basis"] == "censor_spans_planned"
    assert lyr["clean"]["edited_spans"] == len(flagged) == len(spans)
    assert [s["word_ids"] for s in spans] == [[i] for i in flagged]
    for s, i in zip(spans, flagged):
        assert set(s) >= {"word", "start_s", "end_s", "category", "action"}
        assert s["word"] == words[i]["text"] and s["action"] == "mute" and s["category"]
        assert s["start_s"] == pytest.approx(words[i]["start_s"], abs=1e-3)
        assert s["end_s"] == pytest.approx(words[i]["end_s"], abs=1e-3)
    assert lyr["clean"]["retry"] == "reverse_once" and lyr["clean"]["verified"] is False


def test_apply_with_no_hits_and_for_an_arabic_song_and_when_explicit_failed():
    vocal, _, words, _ = _song()
    clean = [dict(w, text=NEUTRAL[w["id"] % 16]) for w in words]
    lyr = clean_edit.apply(None, _lyrics(clean))
    assert lyr["clean"]["available"] is True and lyr["clean"]["spans"] == []
    assert lyr["clean"]["basis"] == "no_listed_words_found"
    ar = [{"id": i, "text": "كلمة", "start_s": i * 0.5, "end_s": i * 0.5 + 0.3, "lang": "ar"} for i in range(5)]
    arabic = clean_edit.apply(None, explicit.apply(None, {**_lyrics(clean), "words": ar}))
    assert arabic["clean"]["basis"] == "language_assumed_clean" and arabic["clean"]["spans"] == []
    broken = clean_edit.apply(None, {"words": [], "explicit": schema.status_block("failed", "x")})
    assert broken["clean"]["available"] is False


def test_the_assembled_record_stays_valid_with_a_plan(tmp_path):
    import json
    d = tmp_path / "t"
    d.mkdir()
    _, _, words, _ = _song()
    (d / "analysis.json").write_text(json.dumps({"source": {"sha256": "ab" * 32, "duration_s": 30.0,
                                                            "sample_rate": 44100}}), encoding="utf-8")
    (d / "asr.json").write_text(json.dumps({"model": "m", "language": "en", "words": [
        {"word": w["text"], "start": w["start_s"], "end": w["end_s"], "p": 0.9} for w in words]}), encoding="utf-8")
    rec = record.assemble(d)
    assert schema.validate(rec) == [] and schema.leaks(rec) == []
    assert rec["lyrics"]["clean"]["edited_spans"] == len(rec["lyrics"]["explicit_spans"]) > 0


# ------------------------------------------------------------------ renderer and the five acceptance checks
def _run(method="mute", fade_ms=5.0, with_stems=True):
    vocal, others, words, flagged = _song()
    _, spans = _plan(words)
    target = vocal if with_stems else vocal + others
    edited = clean_edit.render(target, SR, spans, method=method, fade_ms=fade_ms)
    rep = clean_edit.check_edit(target, edited, SR, spans, words, method=method, fade_ms=fade_ms)
    return target, edited, spans, words, flagged, rep


@pytest.mark.parametrize("with_stems", [True, False])
def test_recall_collateral_exactness_and_no_clicks_on_the_synthetic_set(with_stems):
    target, edited, spans, words, flagged, rep = _run(with_stems=with_stems)
    assert rep["ok"], rep["checks"]
    assert all(s["removed"] and s["energy_after"] == 0.0 for s in rep["spans"]) and len(rep["spans"]) == len(flagged)
    assert rep["active_frames_before"] > 0 and rep["active_frames_after"] == 0           # recall 100 %
    assert rep["neighbours_checked"] >= 2 * len(flagged) and rep["neighbour_min_energy_ratio"] >= 0.95
    assert rep["samples_changed_outside"] == 0 and rep["span_tolerance_ms"] <= 5.1
    assert rep["click_worst_ratio_edited"] <= 1.0 and rep["click_worst_ratio_removed"] <= 1.0


def test_input_is_not_modified_and_only_the_spans_and_fades_change():
    vocal, _, words, _ = _song()
    _, spans = _plan(words)
    before = vocal.copy()
    edited = clean_edit.render(vocal, SR, spans)
    assert np.array_equal(vocal, before) and edited.shape == vocal.shape and edited is not vocal
    f = int(round(0.005 * SR))
    allowed = np.zeros(len(vocal), bool)
    for a, b in clean_edit.sample_spans(spans, SR, len(vocal)):
        allowed[a - f:b + f] = True
        assert not edited[a:b].any()
    assert np.array_equal(edited[~allowed], vocal[~allowed])


def test_span_ends_within_one_sample_of_the_word_times():
    vocal, _, words, flagged = _song()
    _, spans = _plan(words)
    edited = clean_edit.render(vocal, SR, spans)
    for s in spans:
        a, b = round(s["start_s"] * SR), round(s["end_s"] * SR)
        zero = ~edited[:, 0].astype(bool)
        run = np.flatnonzero(~zero[a - 40:a + 1])           # last nonzero sample at or before the span start
        assert zero[a] and zero[b - 1]
        assert edited[b, 0] != 0 or vocal[b, 0] == 0      # the sample after the span is the first fade sample
        assert abs((a - 40 + (run.max() if run.size else 0)) - a) <= int(round(0.005 * SR)) + 1


def test_a_hard_cut_without_fades_is_caught_as_a_click():
    """Cuts placed inside the loud part of each word (an ASR time error), with and without the 5 ms fades."""
    vocal, _, words, _ = _song()
    _, spans = _plan(words)
    inside = [{**s, "start_s": s["start_s"] + 0.05, "end_s": s["end_s"] - 0.05} for s in spans]
    hard = clean_edit.render(vocal, SR, inside, fade_ms=0.0)
    soft = clean_edit.render(vocal, SR, inside, fade_ms=5.0)
    rep_hard = clean_edit.check_edit(vocal, hard, SR, inside, words, fade_ms=0.0)
    rep_soft = clean_edit.check_edit(vocal, soft, SR, inside, words, fade_ms=5.0)
    assert rep_hard["checks"]["no_clicks"] is False
    assert max(rep_hard["click_worst_ratio_edited"], rep_hard["click_worst_ratio_removed"]) > 1.0
    assert rep_soft["checks"]["no_clicks"] is True


def test_fades_over_five_ms_are_refused():
    vocal, _, words, _ = _song()
    _, spans = _plan(words)
    with pytest.raises(ValueError):
        clean_edit.render(vocal, SR, spans, fade_ms=5.5)


def test_collateral_check_fails_when_a_neighbour_is_clipped():
    vocal, _, words, flagged = _song()
    _, spans = _plan(words)
    edited = clean_edit.render(vocal, SR, spans)
    nb = words[flagged[0] + 1]                      # also cut half of the next word
    a = int(nb["start_s"] * SR)
    edited[a:a + int(0.12 * SR)] = 0
    rep = clean_edit.check_edit(vocal, edited, SR, spans, words)
    assert rep["checks"]["collateral_ok"] is False and rep["checks"]["outside_untouched"] is False


def test_leak_check_fails_when_the_word_is_still_there():
    vocal, _, words, flagged = _song()
    _, spans = _plan(words)
    edited = clean_edit.render(vocal, SR, spans)
    a, b = clean_edit.sample_spans(spans, SR, len(vocal))[0]
    edited[a + 50:b - 50] = vocal[a + 50:b - 50] * 0.03          # -30 dB: a quiet leak
    rep = clean_edit.check_edit(vocal, edited, SR, spans, words)
    assert rep["checks"]["energy_dropped"] is False and rep["checks"]["vocal_activity_gone"] is not None
    assert rep["ok"] is False


def test_mimicked_word_offset_leaks_into_the_checks_not_silently():
    """ASR times 60 ms late: the cut misses the start of the word, so the energy drop check must fail."""
    vocal, _, words, _ = _song()
    _, spans = _plan(words)
    late = [{**s, "start_s": s["start_s"] + 0.06, "end_s": s["end_s"] + 0.06} for s in spans]
    edited = clean_edit.render(vocal, SR, spans)                  # the true cut
    wrong = clean_edit.render(vocal, SR, late)
    assert clean_edit.check_edit(vocal, edited, SR, spans, words)["ok"]
    assert clean_edit.check_edit(vocal, wrong, SR, spans, words)["ok"] is False


# ------------------------------------------------------------------ reverse and the retry
def test_reverse_plays_the_same_exact_span_backwards_and_passes_its_checks():
    target, edited, spans, words, flagged, rep = _run(method="reverse")
    assert rep["ok"], rep["checks"]
    for a, b in clean_edit.sample_spans(spans, SR, len(target)):
        mid = slice(a + 120, b - 120)
        assert np.allclose(edited[mid], target[a:b][::-1][120:-120])
    assert rep["samples_changed_outside"] == 0


def test_clean_track_mutes_first_and_retries_with_reverse_once():
    vocal, _, words, _ = _song()
    _, spans = _plan(words)
    out, rep = clean_edit.clean_track(vocal, SR, spans, words)
    assert rep["status"] == "ok" and rep["method"] == "mute" and rep["retried"] is False and out is not None
    calls = []

    def residual(edited, sp):                      # the first attempt "still hears" a word, the retry hears none
        calls.append(1)
        return sp[:1] if len(calls) == 1 else []
    out, rep = clean_edit.clean_track(vocal, SR, spans, words, residual=residual)
    assert rep["status"] == "ok" and rep["method"] == "reverse" and rep["retried"] is True and len(calls) == 2
    assert [a["method"] for a in rep["attempts"]] == ["mute", "reverse"]


def test_clean_track_that_fails_both_attempts_returns_no_audio_never_the_explicit_one():
    vocal, _, words, _ = _song()
    _, spans = _plan(words)
    out, rep = clean_edit.clean_track(vocal, SR, spans, words, residual=lambda e, sp: sp)
    assert out is None and rep["status"] == "failed" and len(rep["attempts"]) == 2
    assert "failed-track" in rep["reason"]


def test_clean_track_without_spans_returns_the_audio_unchanged():
    vocal, _, _, _ = _song()
    out, rep = clean_edit.clean_track(vocal, SR, [])
    assert rep["status"] == "ok" and np.array_equal(out, vocal)


def test_clean_mix_resums_our_stems_with_the_same_length():
    vocal, others, words, _ = _song()
    _, spans = _plan(words)
    edited = clean_edit.render(vocal, SR, spans)
    mix = clean_edit.clean_mix({"bass": others[:-7]}, edited)
    assert mix.shape == (len(others) - 7, 2)
    a, b = clean_edit.sample_spans(spans, SR, len(vocal))[0]
    assert np.allclose(mix[a:b], others[a:b])                    # only the backing is left inside the cut


# ------------------------------------------------------------------ offset finder
def _mix():
    vocal, others, words, flagged = _song()
    return vocal + others, words


@pytest.mark.parametrize("lag", [0, 1, 37, -113, 1105])
def test_find_offset_recovers_a_known_shift_in_samples(lag):
    mix, _ = _mix()
    test = np.roll(mix, lag, axis=0)
    got = align_audio.find_offset(mix, test, SR)
    assert got["offset_samples"] == lag and got["agree"] == got["tried"] >= 1


def test_clean_render_is_sample_aligned_outside_the_spans_and_a_shifted_copy_is_not():
    vocal, others, words, _ = _song()
    _, spans = _plan(words)
    full = vocal + others
    edited = clean_edit.render(full, SR, spans)
    rep = align_audio.prove_aligned(full, edited, SR, spans, win_s=1.0)
    assert rep["aligned"] and rep["offset_samples"] == 0 and rep["max_abs_drift_samples"] == 0
    assert rep["windows_usable"] >= 3
    late = np.roll(edited, 3, axis=0)
    bad = align_audio.prove_aligned(full, late, SR, spans, win_s=1.0)
    assert bad["aligned"] is False and bad["offset_samples"] == 3


def test_drift_windows_show_a_slow_clock_error():
    mix, _ = _mix()
    mono = mix.mean(axis=1)
    n = len(mono)
    x = np.arange(n)
    drifting = np.interp(x * (1 + 1e-4), x, mono)               # 100 ppm: 0.1 samples per ms
    rep = align_audio.prove_aligned(mono, drifting, SR, win_s=1.0)
    assert rep["max_abs_drift_samples"] >= 1 and rep["aligned"] is False
    assert abs(rep["drift_samples_per_s"]) == pytest.approx(1e-4 * SR, rel=0.5)


def test_find_offset_on_silence_or_too_short_audio_says_so():
    z = np.zeros((SR * 2, 2))
    assert align_audio.find_offset(z, z, SR)["offset_samples"] is None
    assert align_audio.find_offset(z[:100], z[:100], SR)["offset_samples"] is None
