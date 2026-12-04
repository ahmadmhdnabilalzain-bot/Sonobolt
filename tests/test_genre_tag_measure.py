"""tools/analysis/genre_tag_measure.py and cnn14_fetch.py on synthetic data: no network, no audio, no weights."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from djai.lean import genre, tagger  # noqa: E402
from djai.lean.genre_fit import measure  # noqa: E402
from tools.analysis import cnn14_fetch as F  # noqa: E402
from tools.analysis import genre_tag_measure as G  # noqa: E402
from tools.analysis.fetch_open_data import Refused  # noqa: E402


@pytest.mark.parametrize("text,ok", [
    ("https://creativecommons.org/licenses/by/4.0/", True), ("http://creativecommons.org/licenses/by/3.0/", True),
    ("https://creativecommons.org/publicdomain/zero/1.0/", True), ("Attribution 4.0 International", True),
    ("CC0 1.0 Universal", True), ("Public Domain Mark 1.0", True),
    ("https://creativecommons.org/licenses/by-nc/4.0/", False), ("http://creativecommons.org/licenses/by-nd/3.0/", False),
    ("http://creativecommons.org/licenses/by-sa/3.0/", False), ("Attribution-NonCommercial-ShareAlike 3.0 International", False),
    ("Attribution-NoDerivatives 4.0 International", False), ("Free Art License", False), ("", False), (None, False),
    ("by", False), ("https://example.com/licenses/by/4.0/", False),
])
def test_only_plain_cc_by_cc0_and_public_domain_pass(text, ok):
    assert G.license_ok(text) is ok


def test_fma_zip_path():
    assert G.fma_path(2) == "fma_small/000/000002.mp3" and G.fma_path(155320) == "fma_small/155/155320.mp3"


def write_tracks(path: Path, rows):
    """A tracks.csv in FMA's three-row header shape, with only the columns read plus a few others."""
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["", "album", "artist", "set", "set", "track", "track"])
        w.writerow(["", "title", "id", "split", "subset", "genre_top", "license"])
        w.writerow(["track_id", "", "", "", "", "", ""])
        for tid, artist, genre_top, lic, subset in rows:
            w.writerow([tid, "x", artist, "training", subset, genre_top, lic])


def synth_tracks(per=40):
    rows, tid = [], 1
    by, nc = "https://creativecommons.org/licenses/by/4.0/", "https://creativecommons.org/licenses/by-nc/4.0/"
    for gi, g in enumerate(G.COARSE):
        for i in range(per):
            rows.append((tid, 100 * gi + i // 4, g, by if i % 5 else nc, "small"))
            tid += 1
        rows.append((tid, 999, "Folk", by, "small"))               # a genre with no family
        rows.append((tid + 1, 998, g, by, "medium"))               # not in fma_small
        tid += 2
    return rows


def test_read_tracks_and_select_subset(tmp_path):
    p = tmp_path / "tracks.csv"
    write_tracks(p, synth_tracks())
    tracks = G.read_tracks(p)
    assert tracks[0].keys() >= {"id", "license", "artist", "genre", "subset"}
    rows, rep = G.select_subset(tracks, per_class=20, seed=1)
    assert all(G.license_ok(r["license"]) for r in rows)
    assert {r["label"] for r in rows} == set(G.COARSE) and rep["selected_by_genre"] == {g: 20 for g in G.COARSE}
    assert rep["small_in_four_genres"] == 160 and rep["licence_clean"] < 160                       # the NC tracks were dropped
    assert max(__import__("collections").Counter((r["label"], r["artist"]) for r in rows).values()) <= G.MAX_PER_ARTIST
    measure.assert_artist_disjoint(rows)                                                            # no artist in two splits
    assert {r["split"] for r in rows} == {"train", "val", "test"}
    assert all(r["path"].startswith("fma_small/") for r in rows)
    assert rows == G.select_subset(tracks, per_class=20, seed=1)[0]                                 # deterministic


def test_cli_select_refuses_when_a_class_has_no_clean_track(tmp_path, capsys):
    rows = [r for r in synth_tracks() if r[2] != "Pop"]
    p = tmp_path / "tracks.csv"
    write_tracks(p, rows)
    assert G.main(["select", str(p), str(tmp_path / "s.csv"), str(tmp_path / "paths.txt")]) == 2
    assert "no licence-clean track" in capsys.readouterr().err and not (tmp_path / "s.csv").exists()
    write_tracks(p, synth_tracks())
    assert G.main(["select", str(p), str(tmp_path / "s.csv"), str(tmp_path / "paths.txt"), "--per-class", "10"]) == 0
    assert len((tmp_path / "paths.txt").read_text().split()) == 40


def test_tag_scores_reduce_to_the_four_classes():
    table = genre.rules()
    fam = G.family_tag_scores({"Techno": 0.5, "Hip hop music": 0.1}, table)
    assert set(fam) == set(table["families"]) and fam["techno"] > fam["hip_hop"] > 0
    c = G.coarse_scores(fam)
    assert set(c) == set(G.COARSE) and max(c, key=c.get) == "Electronic"
    assert G.coarse_scores(G.family_tag_scores({}, table)) == {k: 0.0 for k in G.COARSE}


def test_scores_csv_feeds_the_measurement_harness():
    rng = np.random.default_rng(0)
    rows = []
    for ci, g in enumerate(G.COARSE):
        for i in range(40):
            s = np.eye(4)[ci] + rng.normal(0, 0.5, 4)
            rows.append({"id": f"{g}{i}", "artist": f"{g}-a{i // 3}", "label": g,
                         "scores": {f"{c}": float(v) for c, v in zip(G.COARSE, s)}})
    rep = measure.evaluate(rows, list(G.COARSE), n_boot=50)
    assert rep["top1"]["value"] > 0.6 and rep["per_class"]["Rock"]["reported"]


def test_agreement_is_labelled_not_accuracy_and_counts_only_mapped_tags():
    rows = ([{"tag": "House", "audio_family": "house"}] * 35 + [{"tag": "House", "audio_family": "techno"}] * 5
            + [{"tag": "Techno", "audio_family": "techno"}] * 2 + [{"tag": None, "audio_family": "pop"}] * 3
            + [{"tag": "Podcast", "audio_family": "pop"}] * 2)
    rep = G.agreement_report(rows)
    assert rep["kind"] == "agreement, not accuracy" and rep["files"] == 47 and rep["with_tag"] == 44
    assert rep["tag_mapped_to_a_family"] == 42 and rep["agree"] == 37 and rep["agreement"] == pytest.approx(37 / 42, abs=1e-4)
    lo, hi = measure.wilson(37, 42)
    assert rep["wilson_95"] == [round(lo, 4), round(hi, 4)]
    assert rep["by_tag_family"]["house"]["agreement"] == pytest.approx(35 / 40) and "n too small" in rep["by_tag_family"]["techno"]["note"]
    assert G.agreement_report([])["agreement"] is None
    assert "tag" not in json.dumps(rep["by_tag_family"]).replace("by_tag_family", "")           # no song tags or ids in the report


# ---------------------------------------------------------------- cnn14_fetch

def fake_labels(n=527):
    return ("index,mid,display_name\n" + "\n".join(f"{i},/m/{i},Class {i}" for i in range(n))).encode()


def fake_fetch(dest_bytes: bytes):
    def fetch(f, dest):
        (dest / f["name"]).write_bytes(dest_bytes)
    return fetch


def patch_tagger(monkeypatch, blob: bytes):
    monkeypatch.setattr(tagger, "CHECKPOINT_BYTES", len(blob))


def test_build_model_dir_passes_the_taggers_own_check(tmp_path, monkeypatch):
    blob = b"not a real checkpoint"
    patch_tagger(monkeypatch, blob)
    get = lambda url: fake_labels() if url == F.LABELS_URL else b"[]"
    manifest = F.build_model_dir(tmp_path / "m", get=get, fetch=fake_fetch(blob))
    assert manifest["classes"] == 527 and manifest["assets"]["checkpoint.pth"]["sha256"] == hashlib.sha256(blob).hexdigest()
    assert tagger.installed_manifest(tmp_path / "m")["checkpoint_publisher_md5"] == tagger.CHECKPOINT_MD5
    assert sorted(p.name for p in (tmp_path / "m").iterdir()) == sorted([*tagger.ASSETS, "manifest.json"])


@pytest.mark.parametrize("labels,onto", [(fake_labels(526), b"[]"), (fake_labels().replace(b",Class 5\n", b",\n", 1), b"[]"),
                                         (fake_labels(), b'{"not": "a list"}'), (fake_labels(), b"not json")],
                         ids=["526-rows", "empty-name", "ontology-not-a-list", "ontology-not-json"])
def test_bad_labels_or_ontology_fail_closed(tmp_path, monkeypatch, labels, onto):
    patch_tagger(monkeypatch, b"x")
    get = lambda url: labels if url == F.LABELS_URL else onto
    with pytest.raises((Refused, ValueError)):
        F.build_model_dir(tmp_path / "m", get=get, fetch=fake_fetch(b"x"))
    assert not (tmp_path / "m" / "manifest.json").exists()


def test_a_checkpoint_that_fails_its_md5_is_refused(tmp_path):
    def bad(f, dest):
        raise Refused("checkpoint.pth: checksum or size mismatch")
    with pytest.raises(Refused):
        F.build_model_dir(tmp_path / "m", get=lambda u: b"", fetch=bad)
    assert not (tmp_path / "m" / "manifest.json").exists()


class Cmd:
    def __init__(self, view):
        self.calls, self.view = [], view

    def __call__(self, args, **kw):
        self.calls.append(args)
        rc, out = (self.view if args[1:3] == ["release", "view"] else (0, ""))
        return type("R", (), {"returncode": rc, "stdout": out, "stderr": ""})()


def test_upload_only_to_a_draft_release(tmp_path, monkeypatch):
    patch_tagger(monkeypatch, b"x")
    get = lambda url: fake_labels() if url == F.LABELS_URL else b"[]"
    F.build_model_dir(tmp_path / "m", get=get, fetch=fake_fetch(b"x"))
    published = Cmd((0, "false\n"))
    with pytest.raises(Refused, match="published"):
        F.upload(tmp_path / "m", run=published)
    assert not any(c[1:3] == ["release", "upload"] for c in published.calls)
    draft = Cmd((0, "true\n"))
    assert F.upload(tmp_path / "m", run=draft).endswith(F.ASSET)
    assert any(c[1:3] == ["release", "upload"] for c in draft.calls)
    absent = Cmd((1, ""))
    F.upload(tmp_path / "m", run=absent)
    assert any(c[1:3] == ["release", "create"] and "--draft" in c for c in absent.calls)


def test_destination_inside_the_work_tree_is_refused(capsys):
    assert F.main(["--dest", str(ROOT / "models" / "x")]) == 2
    assert "git work tree" in capsys.readouterr().err
