""""Full songs" preset rules (``djai.lean.web.fullsongs``, DJAI-064 preset 2): first song
from its own start, last song to its own end, own intros/outros when the vocal stem is
silent (else the generated ones), the ending fader ride, and the revise loop wiring.
Synthetic decks and a stand-in ``cli`` module: no audio analysis, no real render."""
from __future__ import annotations

import json
import types
from pathlib import Path

import numpy as np

from djai.lean.mix import Deck, plan
from djai.lean.web import fullsongs as fs
from djai.lean.web.jobs import LeanEngine

BAR = 400


def fake_cli(n_source_bars=60, *, sung_intro=True, sung_outro=True, ending_db=0.0, with_stems=True,
             outro_db=None):
    """``cli`` stand-in: build_deck returns what cli.build_deck(last=True, outro=False)
    returns with the cue forced to 0 (8 generated intro bars + every song bar + a
    partial last bar). Vocals sing everywhere except where the flags say."""
    calls = {"outro": None, "build_overrides": []}
    n_bars = 8 + n_source_bars

    def analyze(path, work, mvsep_dir=None):
        return {"first_vocal_bar": 12, "chorus": {"occurrences": []}}

    def prepare_track(mix, stems, grid, cue, rate, donor_phase_bar=0, **kw):
        return {"mix": mix}, {"cue_bar_source": cue, "cue_frame_source": 0, "bed": None}

    def build_deck(path, work, *, last, rate=48000, save_prepared=None, outro=True, style="chorus",
                   overrides=None, native_intro=True):
        calls["build"] = {"last": last, "outro": outro}
        calls["native_intro"] = native_intro
        calls["build_overrides"].append(overrides)
        rec = cli.analyze(path, work)
        calls["cue"] = rec["first_vocal_bar"]
        n = n_bars * BAR + BAR // 3
        harm = np.full((n, 2), 0.05, np.float32)
        stems = {"drums": harm, "bass": harm, "other": harm, "piano": harm, "vocals": harm} if with_stems else {}
        cli.prepare_track(None, stems, None, 0, rate)
        rng = np.random.default_rng(len(str(path)))
        mix = (0.3 * rng.standard_normal((n, 2))).astype(np.float32)
        voc = mix.copy() * 0.5
        voc[:8 * BAR] = 0.0                                     # generated intro: no vocal stem
        if not sung_intro:
            voc[8 * BAR:16 * BAR] = 0.0
        if not sung_outro:
            voc[(n_bars - 8) * BAR:] = 0.0
        if ending_db:
            g = np.float32(10 ** (ending_db / 20))
            mix[(n_bars - 12) * BAR:] *= g
            voc[(n_bars - 12) * BAR:] *= g
        bars = [i * BAR for i in range(n_bars + 1)] + [n]
        d = Deck(name=Path(path).stem, mix=mix, vocals=voc, bar_frames=bars, bpm=120.0, beats_per_bar=4,
                 info={"choruses": [], "pickup_frames": 1234, "donor_bar": 3, "donor_metrics": {"vocal_rel_db": -12},
                       "quality": {"bpm": 120.0, "bed_vocal_bleed_db": -12.0, "intro_join_db": -3.0}},
                 intro_other=np.zeros((8 * BAR, 2), np.float32))
        return d, rec

    def add_outro(deck, tl, end_src, rate):
        cut_bar = 8 + end_src - tl["cue_bar_source"]
        calls["outro"] = (end_src, cut_bar)
        b = deck.bar_frames
        deck.bar_frames = b[:cut_bar + 1] + [b[cut_bar] + BAR * k for k in range(1, 9)]
        deck.exit_bar = cut_bar + 8
        deck.info["outro"] = {"cut_prepared_bar": cut_bar, "cut_frame": b[cut_bar]}
        if outro_db is not None:          # a real-looking outro: 8 bars of a quieter loop
            c = b[cut_bar]
            loop = deck.mix[c - 8 * BAR:c] * np.float32(10 ** (outro_db / 20))
            deck.mix = np.concatenate((deck.mix[:c], loop))
            deck.vocals = np.concatenate((deck.vocals[:c], np.zeros_like(loop)))
    cli = types.SimpleNamespace(analyze=analyze, prepare_track=prepare_track, build_deck=build_deck,
                                SAMPLE_RATE=48000)
    return cli, add_outro, calls


def deck_of(cli, add_outro, name="02.mp3", **kw):
    kw.setdefault("last", False)
    return fs.full_song_deck(Path(name), Path("w"), cli_mod=cli, build_deck=cli.build_deck,
                             add_outro=add_outro, rate=48000, **kw)


# ---------------------------------------------------------------- entry / exit rules

def test_sung_song_gets_generated_intro_and_outro():
    cli, add_outro, calls = fake_cli()
    d, rec = deck_of(cli, add_outro)
    assert calls["build"] == {"last": True, "outro": False} and rec["first_vocal_bar"] == 0
    assert calls["native_intro"] is False         # the preset strips the generated intro itself: never the native one
    assert d.info["full_songs"]["intro"] == "generated" and d.info["full_songs"]["outro"] == "generated"
    assert calls["outro"] == (60, 68)                      # generated outro after the last complete bar
    assert d.exit_bar == 76 and d.info["tempo_hold_bar"] == 68
    assert d.bar_frames[0] == 0 and d.info["pickup_frames"] == 1234     # generated intro kept


def test_clean_own_intro_and_outro_replace_the_generated_ones():
    cli, add_outro, calls = fake_cli(sung_intro=False, sung_outro=False)
    d, _ = deck_of(cli, add_outro)
    info = d.info["full_songs"]
    assert info["intro"] == "own" and info["outro"] == "own" and calls["outro"] is None
    assert len(d.mix) == (8 + 60) * BAR + BAR // 3 - 8 * BAR          # starts on song bar 0
    assert d.bar_frames[0] == 0 and d.bar_frames[8] == 8 * BAR
    assert d.exit_bar == 60 and d.info["tempo_hold_bar"] == 52       # overlap = song's last 8 bars
    assert d.info["exit"]["policy"] == "full_song_own_outro"
    assert d.info["pickup_frames"] == 0 and "donor_metrics" not in d.info and "donor_bar" not in d.info
    assert "bed_vocal_bleed_db" not in d.info["quality"] and d.info["cue_bar"] == 8
    # key rule input: the own intro's harmonic stems (other + piano), not the generated bed
    assert d.intro_other is not None and np.allclose(d.intro_other[:8 * BAR], 0.10)


def test_first_song_plays_from_its_start_and_last_to_its_end():
    cli, add_outro, calls = fake_cli()                   # sung everywhere
    first, _ = deck_of(cli, add_outro, name="01.mp3", first=True)
    assert first.info["full_songs"]["intro"].startswith("none") and first.bar_frames[0] == 0
    assert first.exit_bar == 68 and first.info["outro"]["cut_prepared_bar"] == 60
    assert first.intro_other is None
    cli2, add_outro2, calls2 = fake_cli(sung_intro=False)
    last, _ = deck_of(cli2, add_outro2, name="03.mp3", last=True)
    assert last.exit_bar is None and last.info["exit"]["policy"] == "full_song_to_end"
    assert calls2["outro"] is None and "ride" not in last.info["full_songs"]
    assert last.bar_frames[-1] == len(last.mix)                       # partial last bar kept
    last.bpm = 124.0
    p = plan([first, last], overlap=8)                               # the engine's planner accepts both
    assert p["spans"][0] == (0, 68) and p["spans"][1][0] == 0
    assert p["starts"][1] == 60                                       # own intro under the generated outro
    assert np.all(p["tempo"][:44] == 120.0) and np.all(p["tempo"][60:68] == 122.0)


def test_sung_fade_out_is_cut_before_the_fade_for_the_generated_outro():
    cli, add_outro, calls = fake_cli(ending_db=-9.0)        # sung to the end, last 12 bars 9 dB down
    d, _ = deck_of(cli, add_outro)
    assert d.info["full_songs"]["outro"] == "generated" and calls["outro"] == (48, 56)
    cli2, add2, calls2 = fake_cli(sung_outro=False, ending_db=-9.0)   # clean: the own fade-out is the overlap
    d2, _ = deck_of(cli2, add2)
    assert d2.info["full_songs"]["outro"] == "own" and d2.exit_bar == 68 and calls2["outro"] is None


def test_generated_outro_is_lifted_to_just_under_the_song_ending():
    cli, add_outro, _ = fake_cli(outro_db=-9.0)
    d, _ = deck_of(cli, add_outro)
    lift = d.info["full_songs"]["outro_lift"]
    assert lift["applied"] and lift["lift_db"] == fs.OUTRO_LIFT_MAX_DB
    assert lift["lift_db"] <= fs.OUTRO_LIFT_MAX_DB
    k, b = d.info["outro"]["cut_prepared_bar"], d.bar_frames
    out = fs.bar_levels_db(d.mix, b, k, k + 7).mean()
    end = fs.bar_levels_db(d.mix, b, k - 4, k - 1).mean()
    assert end - out <= 9.0 - fs.OUTRO_LIFT_MAX_DB + 0.2               # 9 dB under -> 3 dB under (capped)
    assert np.abs(d.mix[b[k]:]).max() <= np.abs(d.mix[:b[k]]).max()  # never over the song's peak
    cli2, add2, _ = fake_cli(outro_db=-1.0)                           # already at the target: unchanged
    assert not deck_of(cli2, add2)[0].info["full_songs"]["outro_lift"]["applied"]


def test_last_song_partial_bar_padded_to_whole_beats_reads_its_own_tempo():
    from djai.lean.mix import native_tempo
    rate, bpm = 48000, 120.0
    beat = int(rate * 60 / bpm)
    n = 20 * 4 * beat + int(3.93 * beat)                     # real ending: 3.93 beats into bar 21
    mix = np.full((n, 2), 0.2, np.float32)
    bars = [k * 4 * beat for k in range(21)] + [n]
    d = Deck(name="04", mix=mix, vocals=np.zeros_like(mix), bar_frames=bars, bpm=bpm, beats_per_bar=4)
    assert native_tempo(d, rate)[-1] > 121.0                   # the unpadded ending reads as a jump
    pad = fs.pad_final_bar(d, rate)
    assert 0 < pad <= 60 / bpm and np.all(native_tempo(d, rate) == bpm)
    assert d.bar_frames[-1] == len(d.mix) and np.array_equal(d.mix[:n], mix)   # song audio untouched
    assert not np.any(d.mix[n:])                                              # silence only
    assert fs.pad_final_bar(d, rate) == 0.0                                    # idempotent


def test_own_intro_refused_when_too_short_or_sung():
    cli, add_outro, _ = fake_cli(n_source_bars=20, sung_intro=False)   # 8 clean bars, song too short
    d, _ = deck_of(cli, add_outro, last=True)
    assert d.info["full_songs"]["intro"] == "generated"


# ---------------------------------------------------------------- ending fader ride

def test_ending_ride_lifts_a_quiet_ending_gently():
    lv = np.r_[np.full(8, -10.0), np.full(12, -14.0)]
    g = fs.ending_ride_db(lv, np.full(20, -6.0), ref_db=-10.0, peak_ceiling_db=0.0, lead=4)
    assert g[:3].max() == 0.0 or g[0] <= fs.RIDE_RATE_DB_PER_BAR
    assert np.all(np.diff(g) <= fs.RIDE_RATE_DB_PER_BAR + 1e-9) and np.all(np.diff(g) >= -1e-9)
    assert abs(g[-1] - 3.0) < 1e-6                                   # to 1 dB under the median
    assert g[8] >= 2.0                                               # already up when the dip starts
    # never over RIDE_MAX_DB, never pushing a peak over the song's peak
    g2 = fs.ending_ride_db(np.full(20, -30.0), np.full(20, -6.0), ref_db=-10.0, peak_ceiling_db=-4.0)
    assert g2.max() <= 2.0 + 1e-9
    g3 = fs.ending_ride_db(np.full(20, -30.0), np.full(20, -20.0), ref_db=-10.0, peak_ceiling_db=0.0)
    assert g3.max() <= fs.RIDE_MAX_DB + 1e-9
    g4 = fs.ending_ride_db(np.full(20, -30.0), np.full(20, -20.0), ref_db=-10.0, peak_ceiling_db=0.0,
                           extra_db=5.0)
    assert g4.max() <= fs.RIDE_ABS_MAX_DB + 1e-9 and g4.max() > g3.max()
    assert not np.any(fs.ending_ride_db(np.full(20, -10.0), np.full(20, -6.0), ref_db=-10.0,
                                        peak_ceiling_db=0.0))      # a full-level ending: no ride


def test_deck_ending_ride_removes_the_dip_without_touching_the_body():
    cli, add_outro, _ = fake_cli(sung_intro=False, sung_outro=False, ending_db=-4.0)
    d, _ = deck_of(cli, add_outro)
    ride = d.info["full_songs"]["ride"]
    assert ride["applied"] and 2.5 <= ride["max_db"] <= fs.RIDE_MAX_DB
    bars = d.bar_frames
    lv = fs.bar_levels_db(d.mix, bars, 0, d.exit_bar)
    body = float(np.median(lv[8:40]))
    assert lv[-4:].mean() > body - 1.6                               # the ending is not a dip any more
    # gain only: the ridden ending is the original times a smooth >= 1 curve (no compression),
    # the song before the ride region is untouched
    raw, _ = fake_cli(sung_intro=False, sung_outro=False, ending_db=-4.0)[0].build_deck(
        Path("02.mp3"), Path("w"), last=True)
    off = 8 * BAR
    assert np.array_equal(np.asarray(d.mix[:bars[30]]), np.asarray(raw.mix[off:off + bars[30]]))
    ratio = np.asarray(d.mix[bars[50]:bars[59], 0]) / np.asarray(raw.mix[off + bars[50]:off + bars[59], 0])
    assert np.all(ratio >= 1.0 - 1e-5) and np.all(np.abs(np.diff(ratio)) < 1e-3)


def test_end_ride_override_reaches_the_deck_and_not_build_deck():
    cli, add_outro, calls = fake_cli(sung_intro=False, sung_outro=False, ending_db=-8.0)
    d, _ = deck_of(cli, add_outro, overrides={"end_ride_db": 2.0, "fill_db": 1.0})
    assert calls["build_overrides"][-1] == {"fill_db": 1.0}
    assert d.info["full_songs"]["ride"]["extra_db"] == 2.0
    assert d.info["full_songs"]["ride"]["max_db"] > fs.RIDE_MAX_DB


def test_intro_gain_override_rides_the_own_intro():
    cli, add_outro, _ = fake_cli(sung_intro=False, sung_outro=False)
    base, _ = deck_of(cli, add_outro)
    cli2, add2, _ = fake_cli(sung_intro=False, sung_outro=False)
    up, _ = deck_of(cli2, add2, overrides={"intro_gain_db": 3.0})
    b = base.bar_frames
    r = np.asarray(up.mix[:b[7], 0]) / np.asarray(base.mix[:b[7], 0])
    assert np.allclose(r, 10 ** (3 / 20), atol=1e-4)
    assert np.allclose(np.asarray(up.mix[b[8]:b[20]]), np.asarray(base.mix[b[8]:b[20]]))


# ---------------------------------------------------------------- revise loop wiring

def test_seam_step_raises_outgoing_ending_ride_instead_of_trimming_incoming():
    seen = {}

    def orig(ov, actions, crit, report):
        seen["actions"] = [a["code"] for a in actions]
        return ov, [{"code": a["code"], "change": "x"} for a in actions], []
    crit = {"findings": [
        {"code": "seam_level_step", "time_s": 585.6, "where": {"seam": 1, "out": "19", "in": "04"},
         "fix": {"action": "adjust_trim", "deck": "04", "delta_db": -2.7}},
        {"code": "fx_tail_spill", "time_s": 260.4, "where": {"deck": "16"},
         "fix": {"action": "fade_fx_tail", "deck": "16"}}]}
    acts = [{"code": f["code"], "severity": 0.5, "time_s": f["time_s"], "action": f["fix"]["action"],
             "fix": f["fix"], "target": "x"} for f in crit["findings"]]
    apply = fs.make_apply_actions(orig)
    ov, applied, skipped = apply({}, acts, crit, {})
    assert ov == {"19": {"end_ride_db": 2.0}}                         # room above RIDE_MAX_DB
    assert "04" not in ov and seen["actions"] == ["fx_tail_spill"]
    assert applied[0]["deck"] == "19" and applied[0]["key"] == ["adjust_trim", "04"]
    ov2, applied2, skipped2 = apply(ov, acts[:1], crit, {})
    assert ov2 == ov and not applied2 and skipped2[0]["deck"] == "19"   # at its maximum: skipped
    # an incoming song that comes in quieter keeps the engine's own action (trim up)
    crit["findings"][0]["fix"]["delta_db"] = 2.0
    _, _, _ = apply({}, acts[:1], crit, {})
    assert seen["actions"] == ["seam_level_step"]


def test_render_full_songs_runs_the_revise_loop_with_the_full_song_decks(tmp_path):
    seen = {}

    def build_deck(path, work, *, last, rate=None, save_prepared=None, outro=True, style="chorus",
                   overrides=None):
        raise AssertionError("not called in this test")
    cli = types.SimpleNamespace(build_deck=build_deck, BUILD_KEYS=("fill_db",), SAMPLE_RATE=48000,
                                MVSEP_ROOT="x")
    orig_apply = lambda *a: a                                          # noqa: E731

    def revise_render(args):
        seen["keys"] = cli.BUILD_KEYS
        seen["style"], seen["revise"] = args.style, args.revise
        seen["patched_apply"] = rev.apply_actions is not orig_apply
        seen["builder"] = cli.build_deck is not build_deck
        (args.out / "mix_report.json").write_text(json.dumps({"duration_s": 99.0}))
        return {"rounds": [{"score": 3.9}, {"score": 6.1}], "best_round": 1, "best_score": 6.1,
                "first_score": 3.9, "best_overrides": {"19": {"end_ride_db": 2.0}}}
    rev = types.SimpleNamespace(apply_actions=orig_apply, revise_render=revise_render)
    out = tmp_path / "out"
    out.mkdir()
    rep = fs.render_full_songs([tmp_path / "16.mp3", tmp_path / "19.mp3"], tmp_path, out, revise=2,
                               cli_mod=cli, revise_mod=rev)
    assert seen == {"keys": ("fill_db", "end_ride_db"), "style": "outro", "revise": 2,
                    "patched_apply": True, "builder": True}
    assert cli.build_deck is build_deck and cli.BUILD_KEYS == ("fill_db",) and rev.apply_actions is orig_apply
    assert rep["duration_s"] == 99.0 and rep["revise"]["scores"] == [3.9, 6.1]
    assert cli.MVSEP_ROOT is None


def test_full_songs_deck_wrapper_marks_only_the_first_song(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(fs, "full_song_deck", lambda path, work, **kw: calls.append((Path(path).stem, kw["first"],
                                                                                    kw["last"])))

    def render_songs(args):
        for i, s in enumerate(args.songs):
            cli.build_deck(s, args.work / s.stem, last=i == len(args.songs) - 1, style=args.style)
        return {"ok": True}
    cli = types.SimpleNamespace(build_deck=None, BUILD_KEYS=(), SAMPLE_RATE=48000, MVSEP_ROOT=None,
                                render_songs=render_songs)
    songs = [tmp_path / f"{s}.mp3" for s in ("16", "19", "04")]
    assert fs.render_full_songs(songs, tmp_path, tmp_path / "o", revise=0, cli_mod=cli) == {"ok": True}
    assert calls == [("16", True, False), ("19", False, False), ("04", False, True)]


def test_lean_engine_full_songs_default_revise_and_critique_reuse(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(fs, "render_full_songs", lambda songs, work, out, revise: seen.update(r=revise) or {})
    LeanEngine(3).render_full_songs([], tmp_path, tmp_path)
    assert seen["r"] == 3
    LeanEngine().render_full_songs([], tmp_path, tmp_path, revise=0)
    assert seen["r"] == 0
    # the revise loop's critique of the delivered round is reused, not recomputed
    (tmp_path / "mix.mp3").write_bytes(b"x")
    (tmp_path / "revise_log.json").write_text("{}")
    (tmp_path / "critique.json").write_text(json.dumps({"score": 8.4, "verdict": "pass"}))
    import djai.lean.ears as ears
    monkeypatch.setattr(ears, "critique", lambda *a, **k: (_ for _ in ()).throw(AssertionError("recomputed")))
    assert LeanEngine().critique(tmp_path, [tmp_path])["score"] == 8.4
