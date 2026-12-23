"""tools/analysis/prepare_data.py: parsing, verified extraction, splits (no network: tiny fake zips and a fake server)."""
import io
import json
import wave
import zipfile

import pytest

from tools.analysis import prepare_data as pd
from tools.analysis.cases import load_cases, validate


def _zip(members: dict, compression=zipfile.ZIP_STORED) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression) as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _wav(seconds: float, rate: int = 8000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\0\0" * int(seconds * rate))
    return buf.getvalue()


class _Response(io.BytesIO):
    def __init__(self, data, status, headers):
        super().__init__(data)
        self.status, self.headers = status, headers


@pytest.fixture
def server(monkeypatch):
    """A fake Range server: put {url: bytes} in it; `calls` records the ranges asked for."""
    files, calls = {}, []

    def urlopen(req, timeout=None):
        data = files[req.full_url]
        start, end = map(int, req.headers["Range"].split("=")[1].split("-"))
        calls.append((start, end))
        return _Response(data[start:end + 1], 206, {"Content-Range": f"bytes {start}-{end}/{len(data)}"})

    monkeypatch.setattr(pd.urllib.request, "urlopen", urlopen)
    files_and_calls = type("Server", (), {"files": files, "calls": calls})
    return files_and_calls


def test_member_over_range_is_verified_and_resumed(server, tmp_path):
    payload = bytes(range(256)) * 4000
    data = _zip({"big.bin": b"x" * 700_000, "a/song.bin": payload}, zipfile.ZIP_DEFLATED)
    server.files["https://z"] = data
    raw = pd.HttpRangeFile("https://z", len(data))
    entry = pd.extract_member(zipfile.ZipFile(raw), "a/song.bin", tmp_path / "song.bin", raw)
    assert (tmp_path / "song.bin").read_bytes() == payload and entry["size"] == len(payload)
    asked = len(server.calls)
    assert pd.extract_member(zipfile.ZipFile(raw), "a/song.bin", tmp_path / "song.bin", raw) == entry
    assert len(server.calls) == asked                       # already there and verified: no new download


def test_remote_of_another_size_is_refused(server):
    server.files["https://z"] = _zip({"a": b"1"})
    with pytest.raises(pd.PrepareError, match="size"):
        zipfile.ZipFile(pd.HttpRangeFile("https://z", len(server.files["https://z"]) + 5))


def test_corrupt_member_is_rejected_and_leaves_nothing(tmp_path):
    data = bytearray(_zip({"song": b"A" * 100}))
    data[data.index(b"AAAA")] = ord("B")
    with pytest.raises(pd.PrepareError, match="CRC"):
        pd.extract_member(zipfile.ZipFile(io.BytesIO(bytes(data))), "song", tmp_path / "song")
    assert list(tmp_path.iterdir()) == []


def test_aam_beats_drop_the_phantom_bar_at_a_segment_change():
    rows = [(0.0, 1, 1), (0.5, 1, 2), (1.0, 1, 3), (1.5, 1, 4),
            (2.0, 2, 1), (2.5, 2, 2),                       # listed for the old segment ...
            (2.000002, 1, 1), (2.4, 1, 2), (2.8, 1, 3)]     # ... which in fact ends at 2.0
    text = "@RELATION x\n\n" + "".join(f"{t},{bar},{q},'Cmaj'\n" for t, bar, q in rows)
    beats, downs = pd.parse_aam_beats(text, end_s=2.8)
    assert beats == [0.0, 0.5, 1.0, 1.5, 2.000002, 2.4]
    assert downs == [0.0, 2.000002]


def _segments(*rows):
    return "@DATA\n" + "".join(f"{t},'{m}',{bpm},'{key}','[Drums]','[BassLine]'\n" for t, m, bpm, key in rows) \
        + "9.0,'end',0,'','[]','[]'\n"


def test_aam_bpm_and_key_only_when_constant():
    same = pd.parse_aam_segments(_segments((0.0, "A", 120, "A#min"), (4.0, "B", 120, "A#min")))
    assert (same["bpm"], same["key"], same["end_s"]) == (120.0, "A# minor", 9.0)
    assert same["sections"] == [[0.0, "A"], [4.0, "B"]] and same["tags"] == ["synthetic"]
    moving = pd.parse_aam_segments(_segments((0.0, "A", 120, "Cmaj"), (4.0, "B", 90, "Dmin")))
    assert moving["bpm"] is None and moving["key"] is None
    assert moving["tags"] == ["synthetic", "dynamic_tempo", "key_change"]


def test_guitarset_and_candombe_beats():
    obs = [{"time": t, "value": {"position": p}} for t, p in ((0.0, 1), (0.6, 2), (1.2, 1))]
    text = json.dumps({"annotations": [{"namespace": "beat_position", "data": obs}]})
    assert pd.parse_beat_positions(text) == ([0.0, 0.6, 1.2], [0.0, 1.2])
    assert pd.parse_candombe_beats("0.5,1.1\n1.0,1.2\n2.5,2.1\n") == ([0.5, 1.0, 2.5], [0.5, 2.5])
    assert pd.guitarset_id("00_Rock1-90-C#_comp") == "00_Rock1-90-Cs_comp"


def _drums(shift=0.0, snare=(1, 3)):
    """Eight bars at 120 bpm: kick on beat 1, snare on the given beats."""
    notes = []
    for bar in range(8):
        notes.append(((bar * 4 + shift) * 0.5, 36, 100))
        notes += [((bar * 4 + b + shift) * 0.5, 38, 100) for b in snare]
    return notes


def test_groove_grid_is_claimed_only_when_the_hits_show_it():
    def check(notes, onsets=None):
        return pd.check_groove_grid(notes, onsets or [t for t, _, _ in notes], 120.0)

    assert check(_drums()) == (True, True)
    assert check(_drums(snare=(0, 2))) == (True, False)     # beats yes, but nothing says where the bar starts
    assert check(_drums(shift=0.5)) == (False, False)       # recording does not start on the click
    assert check(_drums(), onsets=[t + 0.2 for t, _, _ in _drums()]) == (False, False)     # audio and MIDI disagree


def test_merge_spans_joins_gaps_below_one_second():
    assert pd.merge_spans([(5.0, 6.0), (1.0, 2.0), (2.9, 4.0)]) == [[1.0, 4.0], [5.0, 6.0]]


def test_jamendo_only_plain_cc_by():
    rows = [{"Filepath": "Le_musée_-_X.mp3", "LicenseType": "CC BY"}, {"Filepath": "a.mp3", "LicenseType": "BY-SA"}]
    assert pd.jamendo_song(rows, "le_musee_x") is rows[0]
    with pytest.raises(pd.PrepareError, match="BY-SA"):
        pd.jamendo_song(rows, "a")


def test_select_alternates_splits():
    lists = {"tune": ["t1", "t2", "t3"], "heldout": ["h1"]}
    assert pd.select(lists) == [("t1", "tune"), ("h1", "heldout"), ("t2", "tune"), ("t3", "tune")]
    assert pd.select(lists, 2) == [("t1", "tune"), ("h1", "heldout")]


@pytest.mark.parametrize("dataset", sorted(pd.BUILDERS))
def test_committed_splits_are_usable(dataset):
    lists = pd.load_split(dataset)
    assert lists["tune"] and lists["heldout"]
    for cid, split in pd.select(lists):
        validate({"id": cid, "dataset": dataset, "split": split, "audio": "x"})


def test_committed_splits_sizes_and_guitarset_players():
    sizes = {d: sum(map(len, pd.load_split(d).values())) for d in pd.BUILDERS}
    assert sizes["aam"] >= 40 and sizes["guitarset"] >= 48 and sizes["candombe"] >= 10 and sizes["groove"] >= 12
    players = {k: {i.split("_")[0] for i in v} for k, v in pd.load_split("guitarset").items()}
    assert not players["tune"] & players["heldout"]


def test_sources_used_pass_the_licence_gate():
    for sid in ("aam_annotations", "aam_mixes_2001_3000", "guitarset", "candombe", "groove_full", "jamendolyrics"):
        assert pd.fod.check_source(sid, include_large=True)


def test_data_folder_inside_git_is_refused(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(pd.fod, "inside_git_worktree", lambda p: True)
    assert pd.main(["aam", "--data", str(tmp_path)]) == 2
    assert "git work tree" in capsys.readouterr().err


def test_aam_end_to_end(server, tmp_path, monkeypatch):
    """Annotations from a whole zip, one mix by Range from the big zip, into a case and the manifest."""
    pytest.importorskip("soundfile")
    ann = _zip({"2001_segments.arff": _segments((0.0, "A", 120, "Cmaj")),
                "2001_beatinfo.arff": "".join(f"{k * 0.5},{k // 4 + 1},{k % 4 + 1},'Cmaj'\n" for k in range(18))})
    mixes = _zip({"2001_mix.flac": _wav(9.0), "2002_mix.flac": _wav(1.0)})    # soundfile reads by content
    server.files.update({"https://mix": mixes})
    for sid, name, url, data in (("aam_annotations", pd.AAM_ANNOTATIONS, "https://ann", ann),
                                 ("aam_mixes_2001_3000", pd.AAM_MIXES, "https://mix", mixes)):
        monkeypatch.setitem(pd.fod.SOURCES, sid, {"audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
                                                  "files": [{"url": url, "name": f"aam/{name}", "size": len(data),
                                                             "md5": pd.hashlib.md5(data).hexdigest()}]})
    (tmp_path / "sources/aam").mkdir(parents=True)
    (tmp_path / "sources/aam" / pd.AAM_ANNOTATIONS).write_bytes(ann)          # "already downloaded", then checksummed
    monkeypatch.setattr(pd, "load_split", lambda name: {"tune": ["2001"], "heldout": []})
    assert pd.main(["aam", "--data", str(tmp_path)]) == 0
    (case,) = load_cases(tmp_path)
    assert (case["bpm"], case["key"], case["split"], case["duration_s"]) == (120.0, "C major", "tune", 9.0)
    assert len(case["beats"]) == 18 and case["downbeats"] == [0.0, 2.0, 4.0, 6.0, 8.0] and case["vocal_spans"] == []
    member = json.loads((tmp_path / "MANIFEST.json").read_text())["aam_mixes_2001_3000"]["members"]
    assert len(member[f"{pd.AAM_MIXES}!2001_mix.flac"]["sha256"]) == 64


def test_cut_off_download_is_retried(monkeypatch):
    monkeypatch.setattr(pd.time, "sleep", lambda s: None)
    answers = [pd.http.client.IncompleteRead(b"ab", 3), "done"]

    def fetch():
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert pd._retry("x", fetch) == "done"


def test_jamendo_refuses_a_file_whose_own_tag_disagrees():
    pd.check_licence_tag("x", "http://creativecommons.org/licenses/by/3.0/")
    for tag in ("http://creativecommons.org/licenses/sampling+/1.0/", ""):
        with pytest.raises(pd.PrepareError):
            pd.check_licence_tag("x", tag)
