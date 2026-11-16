"""``hear`` model rules: manifests are enforced, backends are pluggable, and nothing loads when it should not."""
import hashlib
import json

import numpy as np
import pytest

from djai.lean.hear import classes, find, models
from djai.lean.hear.audio import load_clip

SR = 44100


def make_dir(root, licence="Apache-2.0", commercial=True, payload=b"weights"):
    (root / "model.bin").write_bytes(payload)
    manifest = {"id": "demo", "licence": licence, "commercial_use": commercial,
                "assets": {"model.bin": {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}}}
    (root / "manifest.json").write_text(json.dumps(manifest))
    return root


def test_a_matching_directory_with_a_commercial_licence_is_accepted(tmp_path):
    assert models.verify_dir(make_dir(tmp_path), ("model.bin",))["id"] == "demo"


def test_no_manifest_means_not_installed(tmp_path):
    with pytest.raises(models.ModelMissing):
        models.verify_dir(tmp_path, ("model.bin",))


def test_a_changed_file_is_refused(tmp_path):
    make_dir(tmp_path)
    (tmp_path / "model.bin").write_bytes(b"weighTs")          # same size, different bytes
    with pytest.raises(models.ModelRefused, match="does not match"):
        models.verify_dir(tmp_path, ("model.bin",))


def test_a_missing_asset_and_an_unlisted_asset_are_refused(tmp_path):
    make_dir(tmp_path)
    with pytest.raises(models.ModelRefused):
        models.verify_dir(tmp_path, ("model.bin", "config.json"))


@pytest.mark.parametrize("licence,commercial", [("CC-BY-NC-4.0", True), ("Apache-2.0", False), ("", True),
                                                 ("Research only", True)])
def test_non_commercial_or_unclear_licences_are_refused(tmp_path, licence, commercial):
    make_dir(tmp_path, licence=licence, commercial=commercial)
    with pytest.raises(models.ModelRefused, match="Licence"):
        models.verify_dir(tmp_path, ("model.bin",))


def test_a_broken_manifest_is_refused_not_crashed_on(tmp_path):
    (tmp_path / "manifest.json").write_text("{not json")
    with pytest.raises(models.ModelRefused):
        models.verify_dir(tmp_path, ())


class WordEmbed:
    """A toy shared text/audio space: the first dimension is loudness, the second is 'low frequency share'."""

    name, licence = "toy", "MIT"

    def embed_text(self, texts):
        return np.array([[1.0, 0.0] if "loud" in t else [0.0, 1.0] for t in texts])

    def embed_audio(self, clips):
        out = []
        for c in clips:
            rms = float(np.sqrt(np.mean(c.mono ** 2)))
            spec = np.abs(np.fft.rfft(c.mono)) ** 2
            out.append([rms, float(spec[:len(spec) // 50].sum() / spec.sum())])
        return np.array(out)


def test_a_registered_backend_drives_find_and_unregistered_names_fail_plainly():
    models.register_backend("toy", WordEmbed)
    assert "toy" in models.registered()
    loud = (0.5 * np.sin(2 * np.pi * 300 * np.arange(SR) / SR)).astype(np.float32)
    quiet = loud * 0.01
    r = find.find("a loud sound", [(quiet, SR), (loud, SR)], backend="toy")
    assert r["route"] == "embedding:toy" and r["results"][0]["index"] == 1 and r["licence_of_backend"] == "MIT"
    with pytest.raises(models.BackendUnavailable):
        find.find("a loud sound", [(loud, SR)], backend="clap")


def test_a_backend_whose_files_fail_verification_is_unavailable_not_loaded(tmp_path):
    def factory():
        models.verify_dir(tmp_path, ("model.bin",))
        raise AssertionError("must not get here")

    models.register_backend("broken", factory)
    with pytest.raises(models.BackendUnavailable):
        models.backend("broken")


def test_the_tagger_is_reported_unavailable_without_its_checkpoint(tmp_path, monkeypatch):
    monkeypatch.setenv("DJAI_PANNS_DIR", str(tmp_path))
    ok, why = classes.available()
    assert ok is False and why


def test_family_members_ignore_labels_the_tagger_does_not_have():
    members = classes.family_members(["Singing", "Piano", "Rapping"])
    assert members["vocals"] == [0, 2] and members["keys"] == [1] and members["drums"] == []


def test_tag_spans_widen_short_windows_and_summarise_families():
    class Counting:
        labels = [{"display_name": "Singing"}, {"display_name": "Piano"}]

        def __init__(self):
            self.lengths = []

        def __call__(self, w):
            self.lengths.append(len(w))
            return np.array([0.8, 0.1])

    tg = Counting()
    clip = load_clip(np.random.default_rng(0).standard_normal(SR * 4).astype(np.float32) * 0.1, SR)
    sc = classes.tag_spans(clip, [(1.0, 1.2), (0.0, 30.0)], tg)
    assert sc.shape == (2, 2) and min(tg.lengths) >= 32000 and max(tg.lengths) <= 320000
    summ = classes.summarise(sc, ["Singing", "Piano"])
    assert summ["families"]["vocals"]["present"] and not summ["families"]["keys"]["present"]


def test_window_spans_cover_short_and_long_clips():
    assert classes.window_spans(6.0) == [(0.0, 6.0)]
    spans = classes.window_spans(200.0)
    assert len(spans) == 6 and all(b - a == 10.0 for a, b in spans) and spans[-1][1] < 200.0
