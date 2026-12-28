"""Offline: fake archives and a fake Zenodo."""
import hashlib
import io
import json
import shutil
import tarfile
import zipfile

import numpy as np
import pytest
import soundfile as sf

from tools.stemtrain.scratch import fetch as F
from tools.stemtrain.scratch import manifest as M


def wav() -> bytes:
    b = io.BytesIO()
    sf.write(b, np.random.default_rng(0).normal(0, 0.1, 800), 8000, format="WAV")
    return b.getvalue()


def make_zip(path, items):
    with zipfile.ZipFile(path, "w") as z:
        for n, data in items.items():
            z.writestr(n, data)
    return path


def fake(monkeypatch, tmp_path, archive, licence="cc-by-4.0"):
    md5 = hashlib.md5(archive.read_bytes()).hexdigest()
    rec = {"metadata": {"license": {"id": licence}},
           "files": [{"key": archive.name, "links": {"self": "u"}, "checksum": f"md5:{md5}"}]}
    monkeypatch.setattr(F, "get_json", lambda url: rec)

    def dl(url, dest, check=""):
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(archive, dest)
        assert not check or check == f"md5:{md5}"
        return dest
    monkeypatch.setattr(F, "download", dl)


def test_vocadito_to_manifest(monkeypatch, tmp_path):
    items = {f"Audio/vocadito_{i}.wav": wav() for i in (1, 2)}
    items["__MACOSX/Audio/._vocadito_1.wav"] = b"x"
    items["vocadito_metadata.csv"] = "track_id,singer_id\n1,S1\n2,S1\n"
    fake(monkeypatch, tmp_path, make_zip(tmp_path / "vocadito.zip", items))
    out = tmp_path / "out"
    assert F.main(["fetch", str(out), "--only", "vocadito"]) == 0
    assert F.main(["manifest", str(out)]) == 0
    rows = [json.loads(x) for x in (out / "manifest.jsonl").read_text().splitlines()]
    assert len(rows) == 2 and {r["group"] for r in rows} == {"S1"} and rows[0]["licence"] == "CC-BY-4.0"
    assert len(M.load(out / "manifest.jsonl", rows[0]["split"])) == 2


@pytest.mark.parametrize("licence", ["cc-by-nc-4.0", "cc-by-sa-4.0", None])
def test_licence_gate(monkeypatch, tmp_path, licence):
    fake(monkeypatch, tmp_path, make_zip(tmp_path / "vocadito.zip", {"a": "b"}), licence)
    monkeypatch.setattr(F, "download", lambda *a: pytest.fail("downloaded before the licence gate"))
    assert F.main(["fetch", str(tmp_path / "out"), "--only", "vocadito"]) == 1


def test_no_escape(tmp_path):
    z = make_zip(tmp_path / "a.zip", {"../../evil.wav": wav()})
    with pytest.raises(SystemExit):
        F.extract(z, tmp_path / "r", "waivops", [])
    assert not (tmp_path.parent / "evil.wav").exists()


def test_tar_links_skipped(tmp_path):
    with tarfile.open(tmp_path / "a.tar.gz", "w:gz") as t:
        link = tarfile.TarInfo("l.wav")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
        t.addfile(link)
        info = tarfile.TarInfo("d/loop_1.wav")
        info.size = len(wav())
        t.addfile(info, io.BytesIO(wav()))
    clips = []
    F.extract(tmp_path / "a.tar.gz", tmp_path / "r", "waivops", clips)
    assert clips == [["d/loop_1.wav", "drums", "loop_1"]] and not (tmp_path / "r" / "l.wav").exists()


def test_classify():
    c = lambda layout, name: F.classify(layout, name, {})
    assert c("larynx", "LM-SSD/audio/SSD001_DL_CM_C0_1M_T1.wav") == ("vocals", "1M")
    for bad in ("CM_C1", "GL_C0", "GP_C0", "MixA_C0", "LM_C0"):
        assert c("larynx", f"LM-SSD/audio/SSD001_DL_{bad}_1M_T1.wav") is None
    assert c("urmp", "Dataset/01_J_vn_db/AuSep_2_db_01_Jupiter.wav") == ("bass", "01_Jupiter")
    assert c("urmp", "Dataset/01_J_vn_db/AuMix_01_Jupiter_vn_db.wav") is None
    assert c("vocalset", "data_by_vowel/a/x.wav") is None
    assert c("egmd", "e/drummer1/session1/3_soul_86_beat_4-4_18.wav") == c("egmd", "e/drummer1/session1/3_soul_86_beat_4-4_19.wav")


def test_fsl_roles():
    a = lambda *on: {"discard": False, "instrumentation": {k: True for k in on}}
    assert F.fsl_category([a("percussion")]) == "drums" and F.fsl_category([a("chords", "melody")]) == "melody"
    for bad in ([], [a("vocal")], [a("bass", "vocal")], [a("bass", "melody")], [a("fx")], [a("bass"), a("melody")]):
        assert F.fsl_category(bad) is None


def test_lem_keeps_only_real_cc_by_takes(monkeypatch, tmp_path):
    pa = pytest.importorskip("pyarrow")
    import pyarrow.parquet as pq
    rows = [{"audio": {"bytes": wav()}, "synthetic": s, "licence": l}
            for s, l in ((False, "CC-BY-4.0"), (True, "CC-BY-4.0"), (False, "CC-BY-NC-SA-4.0"))]
    pq.write_table(pa.Table.from_pylist(rows), tmp_path / "t.parquet")
    monkeypatch.setattr(F, "get_json", lambda url: [{"path": "utau/t.parquet"}] if "/tree/" in url
                        else {"cardData": {"license": "cc-by-4.0"}})
    monkeypatch.setattr(F, "download", lambda *a: tmp_path / "t.parquet")
    done = F.fetch_lem({"repo": "a/b", "files": ["utau/t.parquet"]}, tmp_path / "lem", tmp_path)
    assert done["clips"] == [["t/00000.wav", "vocals", "lem"]]
