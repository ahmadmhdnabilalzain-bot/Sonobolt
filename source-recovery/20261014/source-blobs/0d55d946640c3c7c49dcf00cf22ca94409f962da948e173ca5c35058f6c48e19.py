"""Real PCM behavior tests for isolated reviewer stimulus preparation."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


def module():
    spec = importlib.util.spec_from_file_location(
        "prepare_pilot", Path(__file__).parents[1] / "prepare_pilot.py"
    )
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def test_gap_inserts_zero_frames_and_delays_suffix_without_mutating_source():
    source = np.array([[.1, -.1], [.2, -.2], [.3, -.3], [.4, -.4], [.5, -.5]])
    before = source.copy()
    actual = module().insert_gap(source, 2, 2)
    np.testing.assert_array_equal(actual, [[.1, -.1], [.2, -.2], [0, 0], [0, 0], [.3, -.3]])
    np.testing.assert_array_equal(source, before)


def test_dip_changes_only_specified_frames_by_twelve_decibels():
    source = np.full((6, 2), .4)
    actual = module().gain_dip(source, 2, 2, -12)
    np.testing.assert_array_equal(actual[[0, 1, 4, 5]], np.full((4, 2), .4))
    np.testing.assert_allclose(actual[2:4], np.full((2, 2), .1004754572603832), rtol=1e-13)
    np.testing.assert_array_equal(source, np.full((6, 2), .4))


def test_duplicate_copies_real_waveform_to_delayed_position_without_inventing_drum():
    source = np.array([[.2, -.1], [.4, -.3], [0, 0], [.1, -.1], [0, 0], [0, 0]])
    actual = module().duplicate_segment(source, 0, 3, 2, .5)
    np.testing.assert_allclose(actual, [[.2, -.1], [.4, -.3], [0, 0], [.2, -.15], [.2, -.15], [0, 0]])
    np.testing.assert_array_equal(source[3:], [[.1, -.1], [0, 0], [0, 0]])


@pytest.mark.parametrize("call", [
    lambda m: m.insert_gap(np.zeros((4, 2)), -1, 1),
    lambda m: m.insert_gap(np.zeros((4, 2)), 3, 2),
    lambda m: m.gain_dip(np.zeros((4, 2)), 2, 3, -12),
    lambda m: m.duplicate_segment(np.zeros((4, 2)), 0, 3, 2, .5),
    lambda m: m.insert_gap(np.full((4, 2), np.nan), 1, 1),
])
def test_invalid_control_boundaries_and_nonfinite_pcm_are_rejected(call):
    with pytest.raises(ValueError):
        call(module())


def fixtures(tmp_path):
    rate = 100
    sources = {}
    for version, amplitude in [("v5", .25), ("v6", .375), ("original", .125)]:
        path = tmp_path / f"{version}.wav"
        samples = np.zeros((2400 if version != "original" else 800, 2), dtype="float32")
        samples[:, 0] = amplitude
        samples[:, 1] = -amplitude
        sf.write(path, samples, rate, subtype="FLOAT")
        sources[version] = {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "receipt_sha256": "a" * 64}
    return sources


def test_prepare_generates_verified_blind_pairs_with_separate_ground_truth(tmp_path):
    sources = fixtures(tmp_path)
    out = tmp_path / "clips"
    result = module().prepare(sources, out, duration_seconds=24, cue_seconds=13.92, seed=7319)
    manifest = json.loads((out / "MANIFEST.json").read_text())
    truth = json.loads((out / "GROUND-TRUTH.json").read_text())
    assert result == manifest
    assert len(manifest["clips"]) == 6
    assert len(manifest["comparisons"]) == 5
    first, reverse = manifest["comparisons"][:2]
    assert (first["a"], first["b"]) == (reverse["b"], reverse["a"])
    assert "controls" not in manifest
    assert {row["issue_type"] for row in truth["controls"]} == {"inserted_silence", "abrupt_level_dip", "delayed_waveform_duplication"}
    assert all(row["no_expert_label"] for row in truth["natural"])
    for row in manifest["clips"]:
        assert len(row["id"]) == 16
        assert row["path"] == row["id"] + ".wav"
        path = out / row["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
        audio, rate = sf.read(path, always_2d=True)
        assert rate == 100
        assert len(audio) == (800 if row["id"] == truth["original_reference_clip_id"] else 2400)
    identities = {row["version"]: row["clip_id"] for row in truth["natural"]}
    audio, _ = sf.read(out / f"{identities['v6']}.wav", always_2d=True)
    np.testing.assert_array_equal(audio, np.tile([.375, -.375], (2400, 1)))
    original_hashes = {key: hashlib.sha256(Path(row["path"]).read_bytes()).hexdigest() for key, row in sources.items()}
    assert original_hashes == {key: row["sha256"] for key, row in sources.items()}


def test_untrusted_source_hash_fails_before_creating_output(tmp_path):
    sources = fixtures(tmp_path)
    sources["v6"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="hash"):
        module().prepare(sources, tmp_path / "clips")
    assert not (tmp_path / "clips").exists()


def test_preparation_cannot_overwrite_existing_outputs(tmp_path):
    sources = fixtures(tmp_path)
    out = tmp_path / "clips"
    out.mkdir()
    sentinel = out / "keep.txt"
    sentinel.write_text("preserved")
    with pytest.raises(FileExistsError):
        module().prepare(sources, out)
    assert sentinel.read_text() == "preserved"
