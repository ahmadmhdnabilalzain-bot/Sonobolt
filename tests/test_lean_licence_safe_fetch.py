"""licence_safe_fetch.py (public hosts -> the index's files, sha256-checked) and the pre-cut windows, on fake hosts."""
from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "qa" / "stembench"))
import licence_safe as LS  # noqa: E402
import licence_safe_fetch as LF  # noqa: E402


class FakeHost:
    """url -> bytes; records every request."""

    def __init__(self, pages: dict[str, bytes]):
        self.pages, self.asked = pages, []

    def __call__(self, url):
        self.asked.append(url)
        if url not in self.pages:
            raise OSError(f"404 {url}")
        return io.BytesIO(self.pages[url])


def _entry(tid, page, files):
    return {"id": tid, "source_page": page, "licence_id": "CC0-1.0", "split": "test",
            "files": [{"path": p, "role": r, "sha256": hashlib.sha256(b).hexdigest()} for p, r, b in files]}


def test_every_index_track_has_a_fetch_rule_and_fdt_y_is_the_archive_item():
    plan = {p["id"]: p for p in LF.plan(LS.load_index())}
    assert len(plan) == 30 and {p["host"] for p in plan.values()} == {"ia", "zenodo", "freesound"}
    assert plan["wainwright-fdt-y"] == {"id": "wainwright-fdt-y", "host": "ia", "key": "andrewrichardwainwright_hotmail_Mix_20170420",
                                       "files": 5, "licence": "CC-BY-3.0",
                                       "page": "https://archive.org/details/andrewrichardwainwright_hotmail_Mix_20170420"}
    assert LF.sound_id("bass_851412_Mirage-bass.mp3") == "851412" and LF.sound_id("stem bass.mp3") is None


def test_archive_item_files_by_base_name_and_a_zip_and_a_wrong_hash_is_dropped(tmp_path):
    good, inzip, bad = b"drums-bytes", b"vocal-bytes", b"bass-bytes"
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("Pack/stems/0 Lead Vocals.wav", inzip)
    meta = {"files": [{"name": "stem drums.mp3"}, {"name": "stem bass.mp3"}, {"name": "pack.zip"}]}
    host = FakeHost({LF.IA_META + "item1": json.dumps(meta).encode(), LF.IA_DL + "item1/stem%20drums.mp3": good,
                     LF.IA_DL + "item1/stem%20bass.mp3": b"something else", LF.IA_DL + "item1/pack.zip": z.getvalue()})
    t = _entry("t1", "https://archive.org/details/item1",
               [("p/stem drums.mp3", "drums", good), ("p/extracted/0 Lead Vocals.wav", "vocals", inzip), ("p/stem bass.mp3", "bass", bad)])
    r = LF.fetch_track(t, tmp_path, LF.Net(host, sleep=lambda s: None))
    assert r == {"id": "t1", "ok": 2, "missing": ["p/stem bass.mp3"]}
    assert (tmp_path / "p/stem drums.mp3").read_bytes() == good and (tmp_path / "p/extracted/0 Lead Vocals.wav").read_bytes() == inzip
    assert not (tmp_path / "p/stem bass.mp3").exists() and not list(tmp_path.glob("tmp*"))
    asked = len(host.asked)
    LF.fetch_track({**t, "files": t["files"][:2]}, tmp_path, LF.Net(host))      # a rerun keeps verified files
    assert len(host.asked) == asked


def test_freesound_preview_is_read_from_the_sound_page(tmp_path):
    audio = b"mp3-preview"
    page = b'<audio src="https://cdn.freesound.org/previews/851/851412_1234567-hq.mp3">'
    host = FakeHost({"https://freesound.org/people/opticalnoisee/sounds/851412/": page,
                     "https://cdn.freesound.org/previews/851/851412_1234567-hq.mp3": audio})
    t = _entry("t2", "https://freesound.org/people/opticalnoisee/sounds/851410/", [("fs/bass_851412_Mirage-bass.mp3", "bass", audio)])
    assert LF.fetch_track(t, tmp_path, LF.Net(host))["missing"] == []


def test_research_only_roots_are_refused(tmp_path):
    with pytest.raises(SystemExit):
        LF.fetch_track(_entry("t", "https://archive.org/details/x", []), tmp_path / "musdb18hq", LF.Net(FakeHost({})))


def test_pre_cut_windows_read_back_as_the_same_clips(tmp_path):
    rng = np.random.default_rng(0)
    sr = LS.RATE
    files = []
    for role, amp in (("drums", 0.5), ("bass", 2.0), ("melody", 0.2)):       # a stem over full scale is kept by its gain
        x = (rng.standard_normal((sr * 40, 2)) * amp * 0.1).astype(np.float32)
        p = tmp_path / "pack" / f"{role}.wav"
        p.parent.mkdir(exist_ok=True)
        sf.write(str(p), x, sr, subtype="FLOAT")
        files.append({"path": f"pack/{role}.wav", "role": role})
    entry = {"id": "tt", "files": files}
    want = LS.clips(entry, tmp_path, count=1, seconds=30)
    LF.export_clips(entry, tmp_path, tmp_path / "_clips", count=1, seconds=30)
    (tmp_path / "pack" / "drums.wav").unlink()                                   # now only the windows can answer
    got = LS.clips(entry, tmp_path, count=1, seconds=30)
    assert len(got) == 1 and set(got[0]) == set(want[0])
    for k in want[0]:
        assert np.max(np.abs(got[0][k] - want[0][k])) <= np.max(np.abs(want[0][k])) * 2 ** -22

