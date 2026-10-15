"""Prospective controls; execute only in the published Ubicloud source job."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import stat
import zipfile

import numpy as np
import pytest
import soundfile as sf

spec = importlib.util.spec_from_file_location("recorded_variety_fixture", Path(__file__).with_name("fixture.py"))
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)


def test_exact_recorded_source_identity_refuses_changed_bytes():
    data = b"recorded-source-bytes"
    expected = {"bytes": len(data), "git_blob_sha1": F.git_blob(data), "md5": hashlib.md5(data).hexdigest()}
    F.require_identity(data, expected)
    with pytest.raises(ValueError, match="Git blob"):
        F.require_identity(b"X" + data[1:], expected)
    with pytest.raises(ValueError, match="byte count"):
        F.require_identity(data[:-1], expected)


def test_zip_only_exact_member_and_publisher_hash(tmp_path):
    data = b"native singing waveform fixture"
    path = tmp_path / "source.zip"
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr("Audio/vocadito_1.wav", data)
        bundle.writestr("Annotations/unused.txt", b"not loaded as a model hint")
    row = {"id": "V1", "member": "Audio/vocadito_1.wav", "md5": hashlib.md5(data).hexdigest()}
    limits = {"archive_members": 10, "sample_bytes": 10000, "archive_uncompressed_bytes": 20000, "zip_ratio": 100}
    assert F.zip_members(path, [row], limits) == {"V1": (data, row["member"])}
    with pytest.raises(ValueError, match="identity"):
        F.zip_members(path, [{**row, "md5": "0" * 32}], limits)


@pytest.mark.parametrize("name,symlink", [("../escape.wav", False), ("/absolute.wav", False), ("Audio/link.wav", True)])
def test_zip_rejects_unsafe_headers_before_member_read(tmp_path, name, symlink):
    path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(path, "w") as bundle:
        item = zipfile.ZipInfo(name)
        if symlink:
            item.create_system = 3
            item.external_attr = (stat.S_IFLNK | 0o777) << 16
        bundle.writestr(item, b"payload")
    with pytest.raises(ValueError, match="unsafe"):
        F.zip_members(path, [], {"archive_members": 10, "sample_bytes": 1000, "archive_uncompressed_bytes": 2000, "zip_ratio": 100})


def test_full_recorded_tail_and_overlap_preserved_without_gain_fit():
    sample = np.array([[0., 0.], [.75, -.25], [.5, .125]], dtype="float64")
    lane, support = F.place(sample, [0, 2], frames=5, gain=.125)
    expected = np.zeros((5, 2), dtype="float64")
    expected[:3] += sample * .125
    expected[2:] += sample * .125
    assert support == [[0, 3], [2, 5]]
    assert np.array_equal(lane, expected.astype("float32"))
    assert lane[-1, 0] == .0625
    with pytest.raises(ValueError, match="tail"):
        F.place(sample, [3], frames=5, gain=.125)


def test_native_stereo_not_downmixed_and_mono_resample_explicit(tmp_path):
    stereo = np.array([[.2, -.3], [.1, .4]], dtype="float32")
    p = tmp_path / "stereo.wav"
    sf.write(p, stereo, 44100, subtype="FLOAT")
    actual, mapping = F.sample_at_target(p, F.native_header(p), 44100)
    assert np.array_equal(actual, stereo.astype("float64"))
    assert not mapping["mono_duplicated"]
    mono = np.array([.1, 0., -.2, 0., .3], dtype="float32")
    p = tmp_path / "mono.wav"
    sf.write(p, mono, 22050, subtype="FLOAT")
    actual, mapping = F.sample_at_target(p, F.native_header(p), 44100)
    assert actual.shape == (10, 2)
    assert np.array_equal(actual[:, 0], actual[:, 1])
    assert mapping["resample_up"] == 2 and mapping["resample_down"] == 1


def test_saved_reference_zero_energy_is_explicit_and_pcm_roundtrips(tmp_path):
    zero = np.zeros((8, 2), dtype="float32")
    receipt = F.save_wave(tmp_path / "empty.wav", zero, 44100)
    assert receipt["energy"] == 0
    assert receipt["reference_energy_status"] == "EXACT_ZERO_NO_SNR_DENOMINATOR"
    assert receipt["decoded_pcm_sha256"] == F.pcm_hash(zero)


def test_finite_recipe_has_genuine_singing_and_accompaniment_positive_sources(tmp_path):
    catalog = json.loads(F.SOURCE_FILE.read_text(encoding="utf-8"))
    assert [case["id"] for case in catalog["cases"]] == ["V%02d" % n for n in range(9)]
    assert catalog["cases"][0]["status"] == "EXTERNAL_UNCHANGED_BASELINE"
    assert catalog["cases"][7]["events"][0]["source"] == "V1"
    assert catalog["cases"][8]["events"][0]["source"] == "V2"
    assert {row["role"] for row in catalog["assets"] if row["id"] in ("P2", "P4")} == {"other"}
    assert {row["role"] for row in catalog["vocal_archive"]["members"]} == {"vocals"}
    # Real build admission must reject relabeling even before raw decoding.
    # The synthetic acquisition advertises the complete fixed membership; no
    # audio is needed because the first K2 metadata association must refuse.
    acquisition_root = tmp_path / "acquisition"
    acquisition_root.mkdir()
    rows = []
    for expected in catalog["assets"] + catalog["vocal_archive"]["members"]:
        rows.append({**expected, "path": str((acquisition_root / "raw" / (expected["id"] + ".wav")).resolve()),
                     "sha256": "0" * 64, "bytes": expected.get("bytes", 1)})
    assert rows[0]["id"] == "K2" and rows[0]["instrument"] == "kick"
    rows[0]["instrument"] = "snare"
    acquisition = acquisition_root / "ACQUISITION.json"
    acquisition.write_text(json.dumps({"sources_json_sha256": F.digest(F.SOURCE_FILE.read_bytes()), "assets": rows}), encoding="utf-8")
    with pytest.raises(ValueError, match="instrument differs"):
        F.build(acquisition, "V01", tmp_path / "forged-label-case")
    assert not (tmp_path / "forged-label-case").exists()


def test_five_group_gt_keeps_recorded_kick_separate_from_hat_and_clap():
    kick = np.array([[.125, -.25], [0., 0.], [.0625, .125]], dtype="float32")
    hat = np.array([[0., 0.], [.03125, -.03125], [0., 0.]], dtype="float32")
    clap = np.array([[0., 0.], [.0625, .125], [0., 0.]], dtype="float32")
    zero = np.zeros_like(kick)
    assets = {"K": {"role": "drums", "instrument": "kick"},
              "H": {"role": "drums", "instrument": "hh"},
              "C": {"role": "drums", "instrument": "clap"}}
    broad = {"drums": kick + hat + clap, "bass": zero, "other": zero, "vocals": zero}
    groups, members, proof = F.group_partition({"K": kick, "H": hat, "C": clap}, assets, broad)
    assert np.array_equal(groups["kick"], kick)
    assert np.array_equal(groups["nonkick_percussion"], hat + clap)
    assert members["kick"] == ["K"] and members["nonkick_percussion"] == ["H", "C"]
    assert members["vocals"] == [] and not np.any(groups["vocals"])
    assert not proof["group_targets_from_model_outputs_or_residuals"]


def test_single_kick_has_empty_nonkick_gt_and_membership():
    kick = np.array([[.125, -.25], [0., 0.]], dtype="float32")
    zero = np.zeros_like(kick)
    broad = {"drums": kick, "bass": zero, "other": zero, "vocals": zero}
    groups, members, proof = F.group_partition({"K": kick}, {"K": {"role": "drums", "instrument": "kick"}}, broad)
    assert np.array_equal(groups["kick"], kick)
    assert not np.any(groups["nonkick_percussion"])
    assert members["nonkick_percussion"] == []
    assert proof["drums_vs_group_sum_max_abs_delta"] == 0
