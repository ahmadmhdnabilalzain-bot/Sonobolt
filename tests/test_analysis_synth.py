"""tools/analysis/synth_testset.py: the labels of the generated songs match their audio, and generation is deterministic.

Fast tests plan and render one tiny track. The CI-mode tests (6 short tracks, TTS words) render real audio, so they are
marked slow (PR CI runs -m "not slow"; the nightly runs everything). No audio is written outside tmp_path.
"""
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import signal
from scipy.ndimage import uniform_filter1d

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.analysis import synth_testset as S  # noqa: E402

SR = S.SR
HAVE_TTS = shutil.which("espeak-ng") is not None
RULES = S.load_rules()
OPTS = dict(seed=11, ci=True, min_dur=5.0, max_dur=9.0, word_seq=None)


def recipe(group="constant", genre="house", key=0, tempo=None, index=0):
    r = dict(group=group, genre=genre, key_code=key, index=index)
    if tempo:
        r["tempo"] = tempo
    return r


def render(group="constant", genre="house", key=0, tempo=128.0, index=0, stems=True):
    plan = S.plan_track(recipe(group, genre, key, tempo, index), RULES, OPTS)
    audio, truth, st = S.render_track(plan, tts=False, want_stems=stems)
    return plan, audio, truth, st


# ----------------------------------------------------------------------------------------- detectors (independent of the generator)
def kick_onsets(x):
    """Onsets in the kick stem, found from its click: the kick body is below 400 Hz, so the high-passed (1 kHz)
    rectified stem has one peak per kick and nothing from the decaying sine."""
    hp = signal.sosfilt(signal.butter(4, 1000, "hp", fs=SR, output="sos"), x)
    e = uniform_filter1d(np.abs(hp), int(0.001 * SR))
    pk, _ = signal.find_peaks(e, height=0.2 * e.max(), distance=int(0.04 * SR))
    return pk / SR


def low_rise(mix, times, fmax=150.0):
    """In the finished mix: low-band rms in the 40 ms after each time over the 40 ms before it. A kick makes it jump."""
    y = signal.sosfilt(signal.butter(4, fmax, "lp", fs=SR, output="sos"), mix.mean(axis=0))
    w = int(0.04 * SR)
    out = []
    for t in times:
        i = int(t * SR)
        out.append(np.sqrt((y[i: i + w] ** 2).mean()) / (np.sqrt((y[max(0, i - w): i] ** 2).mean()) + 1e-9))
    return np.array(out)


def kick_rise_vs_control(audio, truth):
    beats = np.array([b["time_s"] for b in truth["beats"]])
    kk = np.array([k["time_s"] for k in truth["kicks"] if k["vel"] > 0.9 and 0.5 < k["time_s"] < truth["song_end_s"] - 0.3])
    mid = np.array([(beats[i] + beats[i + 1]) / 2 for i in range(len(beats) - 1)
                    if 0.5 < beats[i] < truth["song_end_s"] - 0.3 and np.abs(kk - (beats[i] + beats[i + 1]) / 2).min() > 0.1])
    return low_rise(audio, kk), low_rise(audio, mid)


def chroma(x, t0, t1):
    seg = x.mean(axis=0)[int(t0 * SR): int(t1 * SR)]
    seg = seg * np.hanning(len(seg))
    spec = np.abs(np.fft.rfft(seg))
    f = np.fft.rfftfreq(len(seg), 1 / SR)
    ok = (f > 40) & (f < 2000)
    pc = np.round(12 * np.log2(f[ok] / 440.0) + 69).astype(int) % 12
    return np.bincount(pc, weights=spec[ok] ** 2, minlength=12)


def match_frac(ref, est, tol):
    est = np.asarray(est)
    if len(ref) == 0:
        return 1.0
    return float(np.mean([np.abs(est - r).min() <= tol if len(est) else False for r in ref]))


# ----------------------------------------------------------------------------------------- plans
def test_plans_are_deterministic_and_json_safe():
    a = S.plan_track(recipe("ramp", "pop", 3, index=2), RULES, OPTS)
    b = S.plan_track(recipe("ramp", "pop", 3, index=2), RULES, OPTS)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    c = S.plan_track(recipe("ramp", "pop", 3, index=3), RULES, OPTS)
    assert json.dumps(a, sort_keys=True) != json.dumps(c, sort_keys=True)


def test_default_set_covers_the_cases():
    rec = S.make_recipes(120, RULES, 20261203, ci=False)
    assert len(rec) == 120
    groups = {g: sum(r["group"] == g for r in rec) for g in {r["group"] for r in rec}}
    assert groups["halftime"] == 12 and groups["ramp"] == 12 and groups["step"] == 8 and groups["rubato"] == 10
    assert groups["swing"] == 10 and groups["modulating"] == 8 and groups["arabic"] == 6 and groups["constant"] == 54
    arabic = [r for r in rec if r["group"] == "arabic"]
    assert {r["rhythm"] for r in arabic} == set(S.ARABIC_RHYTHMS) and len({r["maqam"] for r in arabic}) == 6
    assert {r["key_code"] for r in rec} == set(range(24))                      # all 24 keys
    const = sorted(r["tempo"] for r in rec if r["group"] == "constant")
    assert const[0] < 75 and const[-1] > 175 and all(70 <= t <= 180 for t in const)
    assert {r["genre"] for r in rec} >= set(S.GENRES)                          # every genre family and the three half-time styles
    plans = [S.plan_track(r, RULES, dict(OPTS, ci=False, min_dur=60, max_dur=120, seed=20261203)) for r in rec]
    ht = {p["genre"]: p["tempo"]["bpm"] for p in plans if p["group"] == "halftime"}
    assert ht["dubstep"] == 140.0 and ht["trap"] == 140.0 and 170 <= ht["dnb"] <= 176
    assert all(p["tempo"]["kind"] in ("constant", "ramp", "step", "rubato") for p in plans)
    durs = []
    for p in plans:
        tl = S.Timeline(S.make_bpm_fn(p["tempo"], p["total_bars"] * 4), p["total_bars"] * 4, p["offset_s"])
        durs.append(float(tl.time(p["total_bars"] * 4)) - p["offset_s"])
    assert np.mean([60 <= d <= 125 for d in durs]) > 0.9                      # most tracks last 60-120 s


def test_sections_start_on_bar_lines_and_key_schedule():
    for group in ("constant", "modulating", "step", "ramp"):
        plan = S.plan_track(recipe(group, "pop", 5, 100.0), RULES, dict(OPTS, ci=False, min_dur=60, max_dur=120))
        tl = S.Timeline(S.make_bpm_fn(plan["tempo"], plan["total_bars"] * 4), plan["total_bars"] * 4, plan["offset_s"])
        assert sum(s["bars"] for s in plan["sections"]) == plan["total_bars"]
        assert plan["sections"][0]["label"] == "intro" and plan["sections"][-1]["label"] == "outro"
        if group == "modulating":
            assert len({(s["key_tonic"], s["key_mode"]) for s in plan["sections"]}) == 2
        assert tl.time(0) == pytest.approx(plan["offset_s"])


# ----------------------------------------------------------------------------------------- audio matches labels (one tiny track)
def test_kicks_land_on_labelled_beats_and_render_is_deterministic():
    plan, audio, truth, st = render("constant", "house", key=9, tempo=126.0)
    beats = np.array([b["time_s"] for b in truth["beats"]])
    kicks = np.array([k["time_s"] for k in truth["kicks"]])
    det = kick_onsets(st["kick"].mean(axis=0))
    assert len(kicks) > 10
    assert match_frac(kicks, det, 0.003) == 1.0                                 # every labelled kick is in the audio, within 3 ms
    four = [k for k in kicks if np.abs(beats - k).min() < 1e-4]
    assert len(four) / len(kicks) > 0.8                                         # four-on-floor: the kicks are on the beats
    assert match_frac(beats[8:24], det, 0.003) == 1.0
    assert abs(beats[1] - beats[0] - 60 / 126.0) < 1e-6
    assert truth["bpm"] == pytest.approx(126.0, abs=0.01) and truth["bar1_s"] == pytest.approx(plan["offset_s"], abs=1e-3)
    r, rc = kick_rise_vs_control(audio, truth)                                  # and in the finished mix: the low band jumps there
    assert np.mean(r > 1.3) == 1.0 and np.median(r) > 2 * np.median(rc)
    plan2, audio2, truth2, _ = render("constant", "house", key=9, tempo=126.0, stems=False)
    assert hashlib.sha256(audio.tobytes()).hexdigest() == hashlib.sha256(audio2.tobytes()).hexdigest()
    assert json.dumps(truth, sort_keys=True) == json.dumps(truth2, sort_keys=True)


@pytest.mark.parametrize("group", ["ramp", "step", "rubato", "swing"])
def test_dynamic_and_swung_tracks_keep_kicks_on_their_labels(group):
    plan, audio, truth, st = render(group, "pop" if group != "swing" else "rnb", key=2, tempo=100.0, index=4)
    kicks = np.array([k["time_s"] for k in truth["kicks"]])
    det = kick_onsets(st["kick"].mean(axis=0))
    assert match_frac(kicks, det, 0.003) == 1.0
    ibi = np.diff([b["time_s"] for b in truth["beats"]])
    if group in ("ramp", "rubato", "step"):
        assert ibi.max() / ibi.min() > 1.03                                      # the tempo really moves
        assert truth["bpm_kind"] == group
    assert (truth["bpm"] is None) == (group in ("ramp", "step"))
    if group == "swing":
        # a swung track puts offbeat eighth hits late: some kick or snare labels sit off the beat grid by a fraction of a beat
        beats = np.array([b["time_s"] for b in truth["beats"]])
        off = [np.abs(beats - k).min() for k in kicks]
        assert max(off) > 0.05


@pytest.mark.parametrize("key", [0, 18])
def test_chroma_peaks_on_the_labelled_tonic(key):
    plan, audio, truth, _ = render("constant", "pop", key=key, tempo=110.0, stems=False)
    sec = next(s for s in truth["sections"] if s["label"] in ("verse", "chorus", "drop"))
    c = chroma(audio, sec["start_s"], sec["end_s"])
    assert int(np.argmax(c)) == key % 12, (truth["key"], np.round(c / c.max(), 2))


@pytest.mark.slow
def test_chroma_peaks_on_the_tonic_for_all_24_keys():
    bad = []
    for key in range(24):
        plan, audio, truth, _ = render("constant", "pop", key=key, tempo=100.0, stems=False)
        sec = next(s for s in truth["sections"] if s["label"] in ("verse", "chorus", "drop"))
        if int(np.argmax(chroma(audio, sec["start_s"], sec["end_s"]))) != key % 12:
            bad.append(truth["key"])
    assert not bad, bad


@pytest.mark.parametrize("maqam,rhythm", [("hijaz", "baladi"), ("rast", "saidi"), ("bayati", "malfuf")])
def test_arabic_tracks_use_maqam_scales_and_are_out_of_key_scope(maqam, rhythm):
    r = dict(recipe("arabic", "arabic", key=2, tempo=96.0), rhythm=rhythm, maqam=maqam)
    plan = S.plan_track(r, RULES, OPTS)
    audio, truth, _ = S.render_track(plan, tts=False)
    assert truth["key"] is None and truth["key_out_of_scope"] and truth["maqam"] == maqam
    assert "key_out_of_scope" in truth["notes"] and truth["pattern"]["low"] == S.EXTRA_RHYTHMS[rhythm]["low"]
    sec = next(s for s in truth["sections"] if s["label"] in ("verse", "chorus"))
    assert int(np.argmax(chroma(audio, sec["start_s"], sec["end_s"]))) == truth["tonic_pc"] == 2    # the tonic is still the pitch centre
    if maqam in ("rast", "bayati"):
        assert any(d % 1 for d in S.MAQAMS[maqam])                          # quarter tones are really in the scale


@pytest.mark.slow
def test_ci_arabic_jams_has_no_key_annotation(tmp_path):
    out = tmp_path
    plan = S.plan_track(dict(recipe("arabic", "arabic", key=5, tempo=100.0), rhythm="saidi", maqam="hijaz"), RULES, OPTS)
    _, truth, _ = S.render_track(plan, tts=False)
    S.write_jams(out / "a.jams", truth)
    ns = {a["namespace"] for a in json.loads((out / "a.jams").read_text())["annotations"]}
    assert "key_mode" not in ns and {"beat", "segment_open", "tempo"} <= ns
    S.write_labels(out / "labels", [truth])
    assert list(csv.DictReader((out / "labels" / "tracks.csv").open()))[0]["key"] == ""


def test_half_time_pattern_has_one_snare_per_bar():
    plan, audio, truth, _ = render("halftime", "dnb", key=3, tempo=174.0, stems=False)
    assert truth["half_time_prone"] and truth["bpm_alt"] == pytest.approx(87.0)
    assert truth["pattern"]["mid"].count("x") == 1 and truth["pattern"]["mid"][8] == "x"


# ----------------------------------------------------------------------------------------- CI mode, real audio and TTS words
@pytest.fixture(scope="module")
def ci_set(tmp_path_factory):
    d = tmp_path_factory.mktemp("synth_ci")
    wl = d / "wordlist.txt"
    wl.write_text("# test list, same format as the PR-8 file; placeholder terms, nothing explicit\nzorbl | profanity | verb\n"
                  "quux | slur\nblarg | sexual\nneedsctx | sexual | needs:a/b\n", encoding="utf-8")
    out = d / "out"
    m1 = S.generate(out, ci=True, wordlist=wl, jobs=1, log=lambda *_: None)
    return out, wl, m1


@pytest.mark.slow
def test_ci_mode_files_and_formats(ci_set):
    out, wl, m = ci_set
    assert m["n"] == 6
    for sub in ("audio", "labels", "jams", "truth"):
        assert len(list((out / sub).glob("*"))) >= 4
    ids = [t["id"] for t in m["tracks"]]
    assert len(list((out / "audio").glob("*.wav"))) == 6
    import soundfile as sf
    info = sf.info(str(out / "audio" / "001.wav"))
    assert (info.samplerate, info.channels, info.subtype) == (44100, 2, "PCM_16")
    rows = list(csv.DictReader((out / "labels" / "tracks.csv").open()))
    assert [r["track_id"] for r in rows] == ids
    fams = {r["genre"] for r in rows}
    assert fams <= set(RULES["families"])
    jam = json.loads((out / "jams" / "001.jams").read_text())
    assert {a["namespace"] for a in jam["annotations"]} >= {"key_mode", "beat", "segment_open"}
    # the section labels are in the harness vocabulary
    labels = {r["label"] for r in csv.DictReader((out / "labels" / "sections.csv").open())}
    assert labels <= {"intro", "verse", "pre_chorus", "chorus", "post_chorus", "bridge", "build", "drop", "breakdown", "instrumental", "outro"}
    assert (out / "manifest.json").exists() and "limits" in m


@pytest.mark.slow
def test_ci_mode_labels_load_with_the_pr11_harness(ci_set):
    pytest.importorskip("tools.analysis.labels")                                  # PR-11 is a separate PR; skipped until it is merged
    from tools.analysis.datasets import load_dataset_labels
    from tools.analysis.labels import load_labels, norm_id
    out, _, m = ci_set
    lab = load_labels(out / "labels")
    ds = load_dataset_labels(out / "jams")
    for t in m["tracks"]:
        k = norm_id(t["id"])
        assert k in lab.sections and k in lab.beats and k in lab.tracks
        assert ds.tracks[k]["bpm"] == pytest.approx(t["bpm"], abs=0.01) if t["bpm"] else "bpm" not in ds.tracks.get(k, {}) or ds.tracks[k]["bpm"] is None


@pytest.mark.slow
def test_ci_mode_beats_sections_and_keys_match_the_audio(ci_set):
    out, _, m = ci_set
    import soundfile as sf
    checked = 0
    for t in m["tracks"]:
        truth = json.loads((out / "truth" / f"{t['id']}.json").read_text())
        x, sr = sf.read(str(out / "audio" / f"{t['id']}.wav"), dtype="float32")
        assert sr == SR and abs(len(x) / SR - truth["duration_s"]) < 1e-3
        beats = np.array([b["time_s"] for b in truth["beats"]])
        downs = np.array([b["time_s"] for b in truth["beats"] if b["beat_in_bar"] == 1])
        for s in truth["sections"]:                                              # boundaries are bar lines
            assert np.abs(downs - s["start_s"]).min() < 1e-3
        assert truth["bar1_s"] == pytest.approx(downs[0], abs=1e-3)
        r, rc = kick_rise_vs_control(x.T, truth)
        assert np.mean(r > 1.3) > 0.9 and np.median(r) > 2 * np.median(rc), (t["id"], truth["genre"], np.round(r, 1))
        for sk in truth["section_keys"]:                                         # key sections: chroma peak = tonic (modulating tracks too)
            sec = next((s for s in truth["sections"] if s["label"] in ("verse", "chorus", "drop") and s["start_s"] >= sk["start_s"] - 1e-3 and s["end_s"] <= sk["end_s"] + 1e-3), None)
            if sec is None:
                continue
            tonic = S.NOTE_NAMES.index(sk["key"].split()[0])
            c = chroma(x.T, sec["start_s"], sec["end_s"])
            assert int(np.argmax(c)) == tonic, (t["id"], sk, np.round(c / c.max(), 2))
            checked += 1
    assert checked >= 5


@pytest.mark.skipif(not HAVE_TTS, reason="espeak-ng not installed")
@pytest.mark.slow
def test_ci_mode_words_sit_where_labelled_and_come_from_the_list(ci_set):
    out, wl, m = ci_set
    terms = {e["term"] for e in S.read_wordlist(wl)}
    assert terms == {"zorbl", "quux", "blarg"}                                    # a term with a context flag is not used
    assert m["tts"]["engine"] == "espeak-ng" and "GPL" in m["tts"]["licence"]
    n_ex = 0
    for t in m["tracks"]:
        if not t["words"]:
            continue
        plan_words = json.loads((out / "truth" / f"{t['id']}.json").read_text())["words"]
        explicit = [w for w in plan_words if w["explicit"]]
        assert explicit and all(w["word"] in terms for w in explicit) and all(w["word"] not in S.NEUTRAL_WORDS for w in explicit)
        n_ex += len(explicit)
        assert all(a["end_s"] <= b["start_s"] for a, b in zip(plan_words, plan_words[1:]))
        rows = [r for r in csv.DictReader((out / "labels" / "explicit.csv").open()) if r["track_id"] == t["id"]]
        assert [r["word"] for r in rows] == [w["word"] for w in explicit]
        assert (out / "labels" / "lyrics" / f"{t['id']}.txt").read_text().split() == [w["word"] for w in plan_words]
    assert n_ex >= 2


@pytest.mark.skipif(not HAVE_TTS, reason="espeak-ng not installed")
def test_word_start_and_end_match_the_vocal_stem(tmp_path):
    plan = S.plan_track(dict(recipe("constant", "pop", 7, 100.0, 1), words=True), RULES, dict(OPTS, min_dur=14, max_dur=24, word_seq=lambda rng: [
        dict(word=w, explicit=(i == 2), category="x" if i == 2 else None, speed=140, pitch=45) for i, w in enumerate(["river", "window", "zorbl", "garden", "paper"])]))
    audio, truth, st = S.render_track(plan, tts=True, want_stems=True)
    assert len(truth["words"]) >= 3
    v = np.abs(st["vocal"]).max(axis=0)
    for w in truth["words"]:
        i0, i1 = int(w["start_s"] * SR), int(w["end_s"] * SR)
        assert v[i0: i0 + int(0.01 * SR)].max() > 0                                # sound starts at the label
        assert v[max(0, i0 - int(0.02 * SR)): i0].max() < 1e-6                     # and not before it (nothing else on this bus)
        assert v[i1 + 5: i1 + int(0.05 * SR)].max() < 1e-6                         # and stops at the label


@pytest.mark.slow
def test_ci_mode_is_reproducible(ci_set, tmp_path):
    out1, wl, m1 = ci_set
    m2 = S.generate(tmp_path / "again", ci=True, wordlist=wl, jobs=1, log=lambda *_: None)
    assert [t["audio_sha256"] for t in m1["tracks"]] == [t["audio_sha256"] for t in m2["tracks"]]
    for name in ("tracks.csv", "sections.csv", "beats.csv", "explicit.csv"):
        assert (out1 / "labels" / name).read_bytes() == (tmp_path / "again" / "labels" / name).read_bytes()
    m3 = S.generate(tmp_path / "other", ci=True, seed=5, wordlist=wl, jobs=1, log=lambda *_: None)
    assert [t["audio_sha256"] for t in m1["tracks"]] != [t["audio_sha256"] for t in m3["tracks"]]


def test_refuses_to_write_inside_the_repository():
    with pytest.raises(SystemExit):
        S.generate(ROOT / "synth_out", ci=True)
