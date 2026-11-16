"""The drums fine-tune's tools (tools/stemtrain): synthetic songs with exact stems, the licence manifest, Groove MIDI
reading, the pre-registered gates and the training loop on a tiny model. Synthetic audio only; no weights, no
network, so this runs in CI. It shows the code does what it says, not that a fine-tune helps (FINETUNE-RUN.md)."""
import json
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "stemtrain"))
import gates  # noqa: E402
import sources  # noqa: E402
import synth  # noqa: E402

torch = pytest.importorskip("torch")
import train  # noqa: E402


@pytest.fixture(scope="module")
def song():
    return synth.render(5, 8.0)


def test_stems_sum_exactly_to_the_mix_and_never_clip(song):
    assert set(synth.STEMS) <= set(song)
    assert synth.STEMS == ("drums", "bass", "melody", "vocals")
    mix = song["drums"] + song["bass"] + song["melody"] + song["vocals"]
    assert np.array_equal(mix, song["mixture"])
    assert max(np.max(np.abs(song[k])) for k in (*synth.STEMS, "mixture")) <= 0.98 + 1e-6
    assert song["drums"].shape == (8 * synth.SR, 2) and song["drums"].dtype == np.float32


def test_render_is_reproducible_by_seed_and_differs_between_seeds():
    a, b, c = synth.render(11, 3.0), synth.render(11, 3.0), synth.render(12, 3.0)
    assert np.array_equal(a["mixture"], b["mixture"])
    assert not np.array_equal(a["mixture"][:1000], c["mixture"][:1000])


def test_master_gain_pulls_loud_passages_down_and_leaves_quiet_ones():
    rng = np.random.default_rng(0)
    mix = (rng.standard_normal((2 * synth.SR, 2)) * 0.01).astype(np.float32)
    mix[synth.SR:] *= 30                                            # a quiet second, then a loud one
    g = synth.master_gain(mix, 9.0)
    assert g.shape == (2 * synth.SR,) and np.all((g > 0) & (g <= 1.0))
    assert np.median(g[: synth.SR - 4410]) == pytest.approx(1.0)     # quiet: untouched
    assert 20 * np.log10(np.median(g[synth.SR + 4410:])) < -5        # loud: several dB of reduction
    out = mix * g[:, None]
    assert np.percentile(np.abs(out[synth.SR:]), 99.9) < np.percentile(np.abs(mix[synth.SR:]), 99.9) / 2


def test_sidechain_ducks_at_each_kick_by_its_depth_and_recovers():
    g = synth.duck(synth.SR, [0.25], depth_db=9.0, release_s=0.1)
    k = int(0.25 * synth.SR)
    assert g[k - 10] == pytest.approx(1.0)
    assert 20 * np.log10(g[k:k + 2000].min()) == pytest.approx(-9.0, abs=0.3)
    assert g[k + int(0.6 * synth.SR)] > 0.99


def test_kick_body_is_short_and_808s_render_into_bass():
    """The target rule: drums hold the kick's attack and body (about 150 ms); 808 notes are made by the bass part."""
    kick = synth.kit(np.random.default_rng(1))["kick"].astype(np.float64)
    assert np.sum(kick[int(0.15 * synth.SR):] ** 2) < 0.05 * np.sum(kick ** 2)
    eight = synth._808s(2 * synth.SR, 2.0, [55.0], [0.0, 1.0], np.random.default_rng(2), None)
    assert eight.shape == (2 * synth.SR, 2) and np.sum(eight[int(0.5 * synth.SR):] ** 2) > 0


def test_groove_midi_is_read_in_beats_and_mapped_to_our_kit():
    def smf(events, division=480):
        body = b"".join(bytes([0, 0x99, note, vel]) if i == 0 else bytes([0x83, 0x60, 0x99, note, vel])
                        for i, (note, vel) in enumerate(events)) + b"\x00\xff\x2f\x00"
        return b"MThd" + struct.pack(">IHHH", 6, 0, 1, division) + b"MTrk" + struct.pack(">I", len(body)) + body
    notes = sources.read_midi(smf([(36, 100), (38, 90), (42, 0), (42, 70)]))
    assert notes == [(0.0, 36, 100), (1.0, 38, 90), (3.0, 42, 70)]   # 480 ticks per beat; velocity 0 is a note-off
    hits = synth.groove_hits(notes, bars=2)
    assert [(b, v) for b, v, _ in hits] == [(0.0, "kick"), (1.0, "snare"), (3.0, "hat_c"),
                                            (4.0, "kick"), (5.0, "snare"), (7.0, "hat_c")]


def test_manifest_holds_only_cc0_and_cc_by_files_with_hashes_and_no_evaluation_track():
    rows = json.loads(sources.MANIFEST.read_text(encoding="utf-8"))
    eval_producers = ("wainwright", "arteshtorm", "pascoe", "deadrobot", "drm-", "opticalnoise", "vasas", "albumdb",
                      "jcmac", "pick-a-side", "ten-letters", "van-klimen")
    text = json.dumps(rows).lower()
    for bad in ("musdb", "moises", "medley", "jamendo", "gilliaan", "by-nc", "by-sa", "by-nd", *eval_producers):
        assert bad not in text, bad
    assert rows and all(r["licence_id"] in ("CC0 1.0", "CC BY 4.0") and len(r["sha256"]) == 64 for r in rows)
    assert {r["role"] for r in rows} <= {"vocals", "eight08", "synth_loops", "grooves"}
    assert all(r["url"].startswith("https://") and r["licence_url"].startswith("https://creativecommons.org/") for r in rows)


@pytest.mark.parametrize("name", ["musdb18hq", "MUSDB18-HQ", "moisesdb", "medleydb"])
def test_training_data_refuses_research_only_sets(tmp_path, name):
    """MUSDB may be used to evaluate on the pod; it must never be training data (owner, 10 Nov 2026)."""
    bad = tmp_path / name
    (bad / "song").mkdir(parents=True)
    with pytest.raises(SystemExit, match="DJAI-212"):
        train.Songs(bad, 1024, 1, seed=0)
    with pytest.raises(SystemExit, match="DJAI-212"):
        train.render_set(tmp_path, bad, 1, 0, "train", 1.0, 1)
    with pytest.raises(SystemExit, match="DJAI-212"):
        sources.check(tmp_path, [{"file": f"{name}/a.wav", "sha256": "0" * 64}])


def test_check_refuses_a_changed_file(tmp_path):
    (tmp_path / "a.wav").write_bytes(b"x")
    with pytest.raises(SystemExit):
        sources.check(tmp_path, [{"file": "a.wav", "sha256": "0" * 64}])


def test_gate0_trains_only_with_a_confirmed_anchor_a_weak_baseline_and_the_target_leak():
    def row(score, leak):
        return {"score_full": score, "leak": {p: {"re_stem_db": leak} for p in gates.TARGET_LEAKS}}
    weak = [row(6.8, -25.0)] * 8
    assert gates.gate0_should_train(weak, {"tonal": 8.0, "loop": 7.0})["train"]
    assert not gates.gate0_should_train(weak, None)["train"]                       # gilliaan unmeasured: void
    assert not gates.gate0_should_train(weak, {"tonal": 8.0, "loop": 3.0})["train"]
    good = [row(8.4, -25.0)] * 7 + [row(7.0, -25.0)]
    assert gates.gate0_should_train(good, {"tonal": 9.0, "loop": 9.0})["already_good"]
    clean = [row(6.8, -35.0)] * 8
    assert not gates.gate0_should_train(clean, {"tonal": 9.0, "loop": 9.0})["target_leak_present"]


def test_gate2_needs_every_check_and_the_sign_test_matches_the_plan():
    assert gates.sign_test_p(7, 8) == pytest.approx(0.035, abs=0.001)
    assert gates.sign_test_p(10, 13) == pytest.approx(0.046, abs=0.001)

    def rows(score, leak, sdr):
        return {f"w{i}": {"score_full": score, "truth_drums_sdr": sdr,
                          "leak": {"melody_in_drums": {"re_stem_db": leak, "loop_safe_db": leak}}} for i in range(13)}
    base, good = rows(7.0, -25.0, 10.0), rows(7.6, -32.0, 10.5)
    ok = gates.gate2_passes(base, good, {"s05": 9.0}, {"s05": 8.9}, (12.0, 12.5), owner_approved=True)
    assert ok["pass"] and ok["better"] == 13
    assert not gates.gate2_passes(base, good, {"s05": 9.0}, {"s05": 8.7}, (12.0, 12.5), True)["checks"]["guardrails"]
    assert not gates.gate2_passes(base, good, {}, {}, (12.0, 12.5), owner_approved=False)["pass"]
    assert not gates.gate2_passes(base, rows(7.6, -28.0, 10.5), {}, {}, (12.0, 12.5), True)["checks"]["leak_gain"]


def test_head_state_keeps_shared_weights_and_renames_only_the_chosen_head():
    state = {"layers.0.w": 1, "mask_estimators.0.a": "drums", "mask_estimators.3.a": "vocals", "mask_estimators.1.a": "bass"}
    assert train.head_state(state, 0) == {"layers.0.w": 1, "mask_estimators.0.a": "drums"}
    assert train.head_state(state, 3) == {"layers.0.w": 1, "mask_estimators.0.a": "vocals"}
    conf = train.one_head_config({"model": {"num_stems": 4}, "training": {"instruments": ["drums", "bass"]}}, "drums")
    assert conf["model"]["num_stems"] == 1 and conf["training"]["target_instrument"] == "drums"


def test_stop_rules_and_budget():
    h = [{"sdr": 10.0, "bleedless": 50.0}, {"sdr": 10.5, "bleedless": 49.0}, {"sdr": 10.4, "bleedless": 49.0}]
    assert train.should_stop(h, 2, 2.0) is None
    assert "no SDR rise" in train.should_stop(h + [{"sdr": 10.3, "bleedless": 49.0}], 2, 2.0)
    assert "bleedless" in train.should_stop(h + [{"sdr": 11.0, "bleedless": 47.5}], 2, 2.0)
    cfg = {"budget": {"ceiling_usd": 6.0, "margin_usd": 0.6, "usd_per_hour": 0.27}}
    assert train.budget_seconds(cfg, 0.4) == pytest.approx((6.0 - 0.6 - 0.4) / 0.27 * 3600)


def test_dataset_chunks_are_aligned_and_the_mix_is_the_sum(tmp_path):
    for seed in (1, 2):
        synth.write(synth.render(seed, 3.0), tmp_path / f"{seed:07d}")
    ds = train.Songs(tmp_path, 22050, 4, seed=0, fixed=True)
    mix, drums = ds[0]
    assert mix.shape == drums.shape == (2, 22050)
    m2, _ = ds[3]
    assert torch.equal(mix, m2)                                     # fixed: every item is the same chunk
    song = train.read_song(tmp_path / "0000001")
    assert np.allclose(song["mixture"], sum(song[k] for k in synth.STEMS))


def test_training_loop_lowers_the_loss_on_a_tiny_model():
    """The real train_step on a 1-layer BS-RoFormer overfitting one synthetic chunk: the loss falls."""
    from djai.lean.bs_roformer.bs_roformer import BSRoformer
    torch.manual_seed(0)
    model = BSRoformer(dim=16, depth=1, stereo=True, num_stems=1, time_transformer_depth=1, freq_transformer_depth=1,
                       freqs_per_bands=(256, 256, 257, 256), dim_head=8, heads=2, flash_attn=False,
                       stft_n_fft=2048, stft_hop_length=441, stft_win_length=2048)
    s = synth.render(3, 1.0)
    mix = torch.from_numpy(s["mixture"].T.copy())[None]
    drums = torch.from_numpy(s["drums"].T.copy())[None]
    opt = torch.optim.Adam(model.parameters(), lr=3e-3)
    scaler = torch.amp.GradScaler("cpu", enabled=False)
    losses = [train.train_step(model, opt, scaler, mix, drums, amp=False, clip=0) for _ in range(25)]
    assert losses[-1] < 0.8 * losses[0]


def test_resume_files_restore_model_optimiser_ema_and_rng_exactly(tmp_path):
    """A dispatch that stops at the pod's deadline writes two files; the next one continues bit for bit."""
    from torch.optim.swa_utils import AveragedModel, get_ema_multi_avg_fn
    from djai.lean.bs_roformer.bs_roformer import BSRoformer

    def tiny():
        torch.manual_seed(0)
        return BSRoformer(dim=16, depth=1, stereo=True, num_stems=1, time_transformer_depth=1, freq_transformer_depth=1,
                          freqs_per_bands=(256, 256, 257, 256), dim_head=8, heads=2, flash_attn=False,
                          stft_n_fft=2048, stft_hop_length=441, stft_win_length=2048, attn_dropout=0.1, ff_dropout=0.1)

    s = synth.render(3, 1.0)
    mix = torch.from_numpy(s["mixture"].T.copy())[None]
    drums = torch.from_numpy(s["drums"].T.copy())[None]

    def setup():
        m = tiny()
        return m, AveragedModel(m, multi_avg_fn=get_ema_multi_avg_fn(0.9)), torch.optim.Adam(m.parameters(), lr=1e-3), \
            torch.amp.GradScaler("cpu", enabled=False)

    m, e, o, sc = setup()
    straight = []
    for _ in range(4):
        straight.append(train.train_step(m, o, sc, mix, drums, amp=False, clip=0))
        e.update_parameters(m)
    m2, e2, o2, sc2 = setup()
    split = []
    for _ in range(2):
        split.append(train.train_step(m2, o2, sc2, mix, drums, amp=False, clip=0))
        e2.update_parameters(m2)
    train.save_resume(tmp_path, m2, e2, o2, sc2, {"epoch": 0, "step": 2})
    assert {f.name for f in tmp_path.iterdir()} == {train.RESUME_STATE, train.RESUME_ADAM}
    m3, e3, o3, sc3 = setup()
    torch.manual_seed(123)                                  # a new process starts with other random state
    assert train.load_resume(tmp_path, m3, e3, o3, sc3) == {"epoch": 0, "step": 2}
    for _ in range(2):
        split.append(train.train_step(m3, o3, sc3, mix, drums, amp=False, clip=0))
        e3.update_parameters(m3)
    assert split == pytest.approx(straight, abs=1e-6)          # dropout included: the RNG state travels too
    for a, b in zip(e.state_dict().values(), e3.state_dict().values()):
        assert torch.allclose(a.float(), b.float(), atol=1e-6)


def test_songs_continue_the_data_order_after_a_resume(tmp_path):
    for seed in (1, 2, 3):
        synth.write(synth.render(seed, 3.0), tmp_path / f"{seed:07d}")
    full = train.Songs(tmp_path, 22050, 6, seed=5, head="bass")
    rest = train.Songs(tmp_path, 22050, 4, seed=5, head="bass", start=2)
    assert torch.equal(full[3][1], rest[1][1]) and torch.equal(full[2][0], rest[0][0])
    mix, bass = full[0]
    assert bass.shape == (2, 22050)


# ------------------------------------------------------------------ a pack that did not arrive (smoke 42894547087)
def _fake_index(monkeypatch, tmp_path):
    """Three licence-safe tracks: one whole and readable, one with a file not on disk, one with a file that is not
    audio (what libsndfile called 'System error' on the pod)."""
    import soundfile as sf
    sys.path.insert(0, str(ROOT / "tools" / "qa" / "stembench"))
    import licence_safe as LS
    rng = np.random.default_rng(1)
    for name in ("ok/drums.wav", "ok/melody.wav", "bad/drums.wav"):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(p), (rng.standard_normal((LS.RATE * 31, 2)) * 0.1).astype(np.float32), LS.RATE)
    (tmp_path / "bad" / "Bass Pizzicato.ogg").write_bytes(b"not an ogg")
    index = [{"id": "t-ok", "genre": "edm", "licence_id": "CC0-1.0", "attribution": "x", "source_page": "https://archive.org/details/ok",
              "files": [{"path": "ok/drums.wav", "role": "drums", "sha256": "0"}, {"path": "ok/melody.wav", "role": "melody", "sha256": "0"}]},
             {"id": "t-missing", "genre": "edm", "licence_id": "CC0-1.0", "attribution": "x", "source_page": "https://archive.org/details/m",
              "files": [{"path": "missing/drums.wav", "role": "drums", "sha256": "0"}]},
             {"id": "t-bad", "genre": "edm", "licence_id": "CC0-1.0", "attribution": "x", "source_page": "https://archive.org/details/bad",
              "files": [{"path": "bad/drums.wav", "role": "drums", "sha256": "0"},
                        {"path": "bad/Bass Pizzicato.ogg", "role": "bass", "sha256": "0"}]}]
    monkeypatch.setattr(LS, "load_index", lambda: index)
    return LS


def test_gate0_skips_missing_and_unreadable_windows_with_a_count_and_fails_when_none_scored(monkeypatch, tmp_path):
    pytest.importorskip("scipy")
    sys.path.insert(0, str(ROOT / "src"))
    _fake_index(monkeypatch, tmp_path / "ls")
    from djai.lean import stems_local as L
    monkeypatch.setattr(L, "MODELS", dict(L.MODELS))         # evaluate registers its reference model at import and
    monkeypatch.setattr(L, "RECIPES", dict(L.RECIPES))       # run(); keep that out of the other tests' stems_local
    import evaluate as E
    monkeypatch.setattr(E.gates, "EDM", ("t-missing", "t-bad"))
    rep = E.run(tmp_path / "eval", ["cascade"], ["edm"], tmp_path / "ls", tmp_path)
    assert rep["windows"] == 2 and rep["scored"] == 0
    assert [s["window"] for s in rep["skipped"]] == ["t-missing", "t-bad"]
    assert "not on disk" in rep["skipped"][0]["reason"] and rep["skipped"][1]["reason"].startswith("unreadable")
    assert json.loads((tmp_path / "eval" / "skipped.json").read_text())["skipped"] == rep["skipped"]
    assert E.main([str(tmp_path / "eval2"), "--sets", "edm", "--root", str(tmp_path / "ls")]) == 1   # nothing scored: exit 1
    summ = E.gate0_summary(tmp_path / "eval")
    assert summ["n"] == 0 and summ["train"] is False and len(summ["skipped"]) == 2


def test_scoreboard_clips_leave_out_a_failed_or_unreadable_track_and_keep_the_ids(monkeypatch, tmp_path):
    LS = _fake_index(monkeypatch, tmp_path / "ls")
    import eval_clips as C

    def fetch(t, root, net, max_mb=4000):
        if t["id"] == "t-missing":
            return {"id": t["id"], "ok": 0, "missing": ["missing/drums.wav"], "errors": ["pack: HTTPError: HTTP Error 500"]}
        return {"id": t["id"], "ok": len(t["files"]), "missing": []}
    monkeypatch.setattr(C.LF, "fetch_track", fetch)
    skipped = []
    rows = C.licence_safe(tmp_path / "clips", tmp_path / "ls", None, skipped)
    assert [r["track"] for r in rows] == ["t-ok"] and rows[0]["id"] == "l02"      # sorted ids: t-bad l00, t-missing l01, t-ok l02
    assert [s["track"] for s in skipped] == ["t-bad", "t-missing"]
    assert skipped[0]["reason"].startswith("unreadable") and "HTTP Error 500" in skipped[1]["reason"]
    assert (tmp_path / "clips" / "l02" / "mixture.flac").exists() and LS.RATE == 44100


def test_drums_pilot_passes_only_with_a_3_db_median_drop_on_both_readings(monkeypatch, tmp_path):
    from djai.lean import stems_local as L
    monkeypatch.setattr(L, "MODELS", dict(L.MODELS))
    monkeypatch.setattr(L, "RECIPES", dict(L.RECIPES))
    import evaluate as E

    def row(w, arm, re_db, loop_db):
        return {"window": w, "group": "edm", "arm": arm, "score_full": 7.0,
                "leak": {"melody_in_drums": {"re_stem_db": re_db, "loop_safe_db": loop_db}}}
    rows = [row(f"w{i}", "cascade", -20.0, -22.0) for i in range(5)]
    rows += [row(f"w{i}", "ft", -24.0, -25.5 + (i == 0) * 5) for i in range(5)]        # tonal-safe -4 dB, loop-safe -3.5 (one worse)
    (tmp_path / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    p = E.pilot_summary(tmp_path)
    assert p["n"] == 5 and p["median_drop_db"] == {"re_stem_db": 4.0, "loop_safe_db": 3.5} and p["pass"]
    rows = [r if r["arm"] == "cascade" else {**r, "leak": {"melody_in_drums": {"re_stem_db": -24.0, "loop_safe_db": -24.0}}} for r in rows]
    (tmp_path / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert not E.pilot_summary(tmp_path)["pass"]                                       # loop-safe drop only 2 dB
    assert E.pilot_summary(tmp_path / "none") == {"n": 0, "pass": False, "why": "no EDM window scored by both arms"}


def test_musdb_download_tries_both_zenodo_urls_in_rounds_then_stops(tmp_path):
    import eval_clips as C
    calls, waits = [], []

    def run(args, **k):
        calls.append(args[-1])
        ok = len(calls) == 5                                    # round 3, first URL
        return type("R", (), {"returncode": 0 if ok else 22, "stderr": "" if ok else "curl: (22) 403"})()
    C.download(tmp_path / "z.zip", run=run, sleep=waits.append)
    assert calls[:2] == list(C.MUSDB_URLS) and len(calls) == 5 and waits == [30, 60]
    calls.clear(), waits.clear()
    with pytest.raises(SystemExit, match="could not be downloaded"):
        C.download(tmp_path / "z.zip", run=lambda a, **k: (calls.append(a), type("R", (), {"returncode": 22, "stderr": "403"})())[1],
                   sleep=waits.append)
    assert len(calls) == 2 * (len(C.WAITS_S) + 1) and waits == list(C.WAITS_S)


def test_musdb_clips_from_a_tar_cut_elsewhere(tmp_path):
    import tarfile
    import eval_clips as C
    src = tmp_path / "src"
    for i in range(20):
        (src / f"m{i:02d}").mkdir(parents=True)
        (src / f"m{i:02d}" / "mixture.flac").write_bytes(b"x")
    (src / "clips.json").write_text(json.dumps([{"id": f"m{i:02d}", "genre": "EDM/electronic", "track": f"t{i}"} for i in range(20)]))
    tar = tmp_path / "musdb-eval-clips.tar"
    with tarfile.open(tar, "w") as t:
        for f in sorted(src.rglob("*")):
            t.add(f, arcname=str(f.relative_to(src)), recursive=False)
    meta = C.musdb_from_tar(tmp_path / "out", tar)
    assert len(meta) == 20 and all(m["kind"] == "musdb" for m in meta) and (tmp_path / "out" / "m19" / "mixture.flac").exists()
