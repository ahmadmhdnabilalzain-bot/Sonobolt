"""analysis_record/1: schema, assembler with stubs, metadata. Audio is synthetic and made here, never committed."""
from __future__ import annotations

import copy
import json
import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import pytest

from djai.lean.analysis import metadata, record, schema
from djai.lean.analysis import (beat_grid, bpm_window, clean_edit, key, lyrics_record,
                                sections, waveform_record)

ROOT = Path(__file__).resolve().parents[1]


def _track(tmp_path: Path, **caches) -> Path:
    d = tmp_path / "01"
    d.mkdir()
    for name, data in caches.items():
        (d / name).write_text(json.dumps(data), encoding="utf-8")
    return d


ANALYSIS = {"source": {"path": "/private/in/song.mp3", "sha256": "ab" * 32, "sample_rate": 44100,
                       "duration_s": 118.4, "frames": 5221440},
            "stems": {"paths": {"vocals": "/private/stems/vocals.wav"}},
            "lyrics": {"model": "faster-whisper large-v3-turbo", "language": "ar", "words": 12}}


# ------------------------------------------------------------------ schema
def test_the_docs_schema_file_is_the_schema():
    on_disk = json.loads((ROOT / "docs/analysis/analysis-record.schema.json").read_text(encoding="utf-8"))
    assert on_disk == json.loads(schema.schema_json())


def test_the_schema_is_valid_json_schema_and_agrees_with_the_validator(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator.check_schema(schema.SCHEMA)
    rec = record.assemble(_track(tmp_path, **{"analysis.json": ANALYSIS}))
    assert not list(jsonschema.Draft202012Validator(schema.SCHEMA).iter_errors(rec))
    bad = {**rec, "key": {"status": "maybe"}}
    assert list(jsonschema.Draft202012Validator(schema.SCHEMA).iter_errors(bad))
    assert schema.validate(bad)


def _full_record(tmp_path) -> dict:
    rec = record.assemble(_track(tmp_path, **{"analysis.json": ANALYSIS}))
    rec["bpm"] = {"value": 128.0, "alternate": {"value": 64.0, "relation": "half"},
                  "window": {"min": 98, "max": 195, "chosen_by": "default", "folded": False},
                  "octave_reason": "fits window"}
    rec["key"] = {"camelot": "8A", "traditional": "A minor", "tonic": "A", "mode": "minor", "margin": 0.07,
                  "ambiguous": True, "method": "chroma"}
    rec["sections"] = [{"label": "intro", "start_s": 0.0, "end_s": 15.2, "start_bar": 0, "end_bar": 8, "bars": 8,
                        "label_source": "energy", "score": 0.6, "score_kind": "heuristic", "reason": "quiet start"}]
    rec["sections_status"] = {"status": "low_confidence", "flags": ["single_chorus_in_view"]}
    return rec


def test_a_full_record_validates(tmp_path):
    assert schema.validate(_full_record(tmp_path)) == []


@pytest.mark.parametrize("edit, fragment", [
    (lambda r: r.pop("key"), "missing 'key'"),
    (lambda r: r.update(schema="analysis_record/2"), "must be 'analysis_record/1'"),
    (lambda r: r["key"].update(camelot="13A"), "does not match"),
    (lambda r: r["sections"][0].update(score_kind="probability"), "must be 'heuristic'"),
    (lambda r: r["sections"][0].update(label="chorus2"), "not one of"),
    (lambda r: r["bpm"].pop("value"), "alternatives"),
    (lambda r: r.update(key={"status": "not_run"}), "alternatives"),            # marker without a reason
    (lambda r: r["metadata"].update(source="fingerprint"), "not one of"),
    (lambda r: r["source"].update(duration_s="long"), "expected number"),
])
def test_bad_records_are_refused(tmp_path, edit, fragment):
    rec = _full_record(tmp_path)
    edit(rec)
    errors = schema.validate(rec)
    assert errors and any(fragment in e for e in errors), errors


def test_additive_fields_are_allowed(tmp_path):
    rec = _full_record(tmp_path)
    rec["key"]["future_field"] = 1
    rec["something_new"] = {"a": 1}
    assert schema.validate(rec) == []


# ------------------------------------------------------------------ assembler with stubs
def test_assemble_with_every_feature_stubbed(tmp_path):
    rec = record.assemble(_track(tmp_path, **{"analysis.json": ANALYSIS}), filename="Amr Diab - Tamally Maak.mp3")
    assert schema.validate(rec) == []
    assert rec["schema"] == "analysis_record/1" and rec["track_id"] == "01"
    assert rec["source"] == {"sha256": "ab" * 32, "duration_s": 118.4, "sample_rate": 44100, "channels": None}
    for block in ("bpm", "beat_grid", "waveform"):
        assert rec[block]["status"] == "not_run" and "PR-" in rec[block]["reason"]
    assert rec["key"]["status"] == "not_run" and "profile.json" in rec["key"]["reason"]   # PR-4 is real now
    assert rec["lyrics"]["status"] == "not_run"              # PR-8: no ASR cache in this track
    assert rec["genre"]["status"] == "not_run" and "PR-" not in rec["genre"]["reason"]      # PR-7 is built
    assert rec["sections"] == [] and rec["sections_status"]["status"] == "not_run"
    assert rec["metadata"]["title"] == "Tamally Maak" and rec["metadata"]["artist"] == "Amr Diab"
    assert rec["metadata"]["source"] == "filename" and rec["metadata"]["language"] == "ar"
    assert rec["engine"]["models"] == {"asr": "faster-whisper large-v3-turbo"}
    assert rec["processing"] == {"runs_on": "own-machine", "outside_calls": [], "elapsed_s": {}}
    assert "key_not_run" in rec["qa"]["flags"] and "lyrics_not_run" in rec["qa"]["flags"]


def test_no_paths_in_the_record(tmp_path):
    rec = record.assemble(_track(tmp_path, **{"analysis.json": ANALYSIS}), audio_path=tmp_path / "x.mp3")
    text = json.dumps(rec)
    assert "/private" not in text and "stems" not in text and ".mp3" not in text and str(tmp_path) not in text
    assert schema.leaks(rec) == []
    assert schema.leaks({"a": ["/home/u/x"], "b": {"c": "stems/vocals.wav"}, "d": "C:\\songs\\a"})


def test_missing_and_broken_caches_degrade_instead_of_crashing(tmp_path):
    d = _track(tmp_path)
    (d / "structure.json").write_text("{not json", encoding="utf-8")
    (d / "profile.json").write_text("[1, 2]", encoding="utf-8")
    rec = record.assemble(d)
    assert schema.validate(rec) == []
    assert rec["source"] == {"sha256": None, "duration_s": None, "sample_rate": None, "channels": None}
    assert rec["metadata"]["source"] == "unknown" and rec["metadata"]["title"] is None
    assert rec["qa"]["status"] == "degraded"
    for flag in ("analysis_cache_missing", "structure_cache_unreadable", "profile_cache_unreadable",
                 "waveform_cache_missing", "asr_cache_missing"):
        assert flag in rec["qa"]["flags"]


def test_a_missing_work_folder_still_gives_a_valid_record(tmp_path):
    assert schema.validate(record.assemble(tmp_path / "nowhere", track_id="07")) == []


def test_a_feature_that_raises_is_marked_failed_without_its_message(tmp_path, monkeypatch):
    def boom(ctx):
        raise RuntimeError("could not open /secret/path/vocals.wav")
    monkeypatch.setattr(key, "build", boom)
    rec = record.assemble(_track(tmp_path, **{"analysis.json": ANALYSIS}))
    assert rec["key"] == {"status": "failed", "reason": "RuntimeError in feature module"}
    assert "key_failed" in rec["qa"]["flags"] and rec["qa"]["status"] == "degraded"
    assert "/secret" not in json.dumps(rec)


def test_a_real_block_from_a_module_is_kept_and_lyrics_hooks_run(tmp_path, monkeypatch):
    monkeypatch.setattr(key, "build", lambda ctx: {"camelot": "8A", "traditional": "A minor", "margin": 0.1,
                                                   "ambiguous": False, "method": "test"})
    lyr = {"language": "en", "model": "m", "words": [{"id": 0, "text": "hi", "start_s": 1.0, "end_s": 1.2}],
           "limits": []}
    monkeypatch.setattr(lyrics_record, "build", lambda ctx: dict(lyr))
    rec = record.assemble(_track(tmp_path, **{"analysis.json": ANALYSIS}))
    assert rec["key"]["camelot"] == "8A" and "key_not_run" not in rec["qa"]["flags"]
    assert rec["lyrics"]["explicit"] is False                       # explicit.apply (PR-8): no listed word
    assert rec["lyrics"]["clean"]["available"] is True and rec["lyrics"]["clean"]["spans"] == []   # clean_edit.apply (PR-9): nothing to cut
    assert schema.validate(rec) == []


def test_a_module_that_breaks_the_schema_is_caught(tmp_path, monkeypatch):
    monkeypatch.setattr(key, "build", lambda ctx: {"camelot": "99Z"})
    d = _track(tmp_path)
    with pytest.raises(ValueError, match="invalid"):
        record.assemble(d)
    assert schema.validate(record.assemble(d, check=False)) != []


def test_lrclib_is_listed_when_the_structure_cache_used_reference_lyrics(tmp_path):
    rec = record.assemble(_track(tmp_path, **{"analysis.json": ANALYSIS,
                                              "structure.json": {"reference": {"coverage": 0.9}}}))
    assert rec["processing"]["outside_calls"] == ["lrclib"]


def test_write_and_assembling_twice_is_deterministic(tmp_path):
    d = _track(tmp_path, **{"analysis.json": ANALYSIS})
    out = record.write(d)
    assert out.name == "analysis_record.json"
    first = out.read_bytes()
    record.write(d)
    assert out.read_bytes() == first
    assert json.loads(first) == record.assemble(d)


def test_every_stub_returns_a_marker_the_schema_accepts():
    for mod in (beat_grid, bpm_window, key, waveform_record):
        out = mod.build(None)
        assert schema.is_status_block(out) and out["status"] == "not_run"
    assert sections.build(None)["sections"] == []
    assert lyrics_record.build(None)["status"] == "not_run"          # PR-8: real, not a stub, but no ASR here
    assert clean_edit.apply(None, {"words": []})["clean"]["status"] == "not_run"


# ------------------------------------------------------------------ metadata
@pytest.mark.parametrize("name, artist, title", [
    ("Artist - Title (Official Video).mp3", "Artist", "Title (Official Video)"),     # split only; cleaning is separate
    ("01. Daft Punk - One More Time.mp3", "Daft Punk", "One More Time"),
    ("Just A Title.wav", None, "Just A Title"),
    ("عمرو دياب - تملي معاك.mp3", "عمرو دياب", "تملي معاك"),
    ("track_with_underscores_only.mp3", None, "track with underscores only"),
    ("AC-DC Thunderstruck.mp3", None, "AC-DC Thunderstruck"),                         # unspaced dash is not a separator
    ("A - B - C.mp3", "A", "B - C"),
    ("", None, None),
])
def test_split_filename(name, artist, title):
    assert metadata.split_filename(name) == (artist, title)


@pytest.mark.parametrize("raw, expected", [
    ("Title (Official Video)", "Title"),
    ("Title [Official Music Video]", "Title"),
    ("Title (Lyrics) [HD]", "Title"),
    ("Song (feat. Someone Else)", "Song"),
    ("Song - Remastered 2011", "Song"),
    ("Song (Remastered)", "Song"),
    ("Song | Official Audio", "Song"),
    ("Song (Live at Wembley)", "Song (Live at Wembley)"),         # not noise: kept
    ("Title", "Title"),
    ("تملي معاك (Official Video)", "تملي معاك"),
])
def test_clean_title(raw, expected):
    assert metadata.clean_title(raw) == expected


def test_metadata_from_tags_beats_the_filename():
    m = metadata.build(tags={"title": "Real Title (Official Audio)", "artist": "Real Artist", "album": "LP"},
                       filename="Other - Name.mp3", language="en")
    assert m == {"title": "Real Title", "artist": "Real Artist", "album": "LP", "source": "tags",
                 "cleaned_from": "Real Title (Official Audio)", "language": "en"}


def test_metadata_empty_tags_fall_back_to_the_cleaned_filename():
    m = metadata.build(tags={"title": "  ", "artist": "x"}, filename="Artist - Title (Official Video).mp3")
    assert (m["title"], m["artist"], m["source"]) == ("Title", "Artist", "filename")
    assert m["cleaned_from"] == "Title (Official Video)"


def test_metadata_user_input_wins_and_unknown_is_honest():
    m = metadata.build(tags={"title": "T"}, filename="a - b.mp3", user={"title": "Typed", "artist": "Me"})
    assert (m["title"], m["artist"], m["source"]) == ("Typed", "Me", "user")
    u = metadata.build(tags={}, filename=None)
    assert u["source"] == "unknown" and u["title"] is None and u["artist"] is None


def test_metadata_title_and_artist_share_one_source():
    m = metadata.build(tags={"title": "", "artist": "Tag Artist"}, filename="Title Only.mp3")
    assert (m["title"], m["artist"], m["source"]) == ("Title Only", None, "filename")


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="ffmpeg/ffprobe not installed")


def _tone(path: Path, *tags: str) -> Path:
    """A one-second synthetic WAV; ffmpeg copies it into a tagged file when tags are given."""
    raw = path.with_suffix(".raw.wav")
    with wave.open(str(raw), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(2 * math.pi * 440 * i / 44100)))
                               for i in range(44100)))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-c:a", "pcm_s16le"]
    for tag in tags:
        cmd += ["-metadata", tag]
    subprocess.run([*cmd, "-f", "wav", str(path)], check=True)
    raw.unlink()
    return path


@needs_ffmpeg
def test_tags_are_read_from_a_synthetic_file(tmp_path):
    f = _tone(tmp_path / "x.wav", "title=Tamally Maak", "artist=Amr Diab", "album=Album")
    assert metadata.read_tags(f) == {"title": "Tamally Maak", "artist": "Amr Diab", "album": "Album"}
    m = metadata.build(path=f)
    assert (m["title"], m["artist"], m["album"], m["source"]) == ("Tamally Maak", "Amr Diab", "Album", "tags")


@needs_ffmpeg
def test_an_untagged_file_uses_its_name_and_the_assembler_passes_the_path(tmp_path):
    d = _track(tmp_path, **{"analysis.json": ANALYSIS})
    f = _tone(tmp_path / "Some Artist - Some Song (Official Video).wav")
    assert metadata.read_tags(f) == {"title": None, "artist": None, "album": None}
    rec = record.assemble(d, audio_path=f)
    assert (rec["metadata"]["title"], rec["metadata"]["artist"], rec["metadata"]["source"]) == (
        "Some Song", "Some Artist", "filename")
    assert ".wav" not in json.dumps(rec) and str(tmp_path) not in json.dumps(rec)


def test_read_tags_never_raises(tmp_path):
    assert metadata.read_tags(tmp_path / "missing.mp3") == {}
    (tmp_path / "junk.mp3").write_bytes(b"not audio")
    assert metadata.read_tags(tmp_path / "junk.mp3") in ({}, {"title": None, "artist": None, "album": None})


def test_build_does_not_change_its_inputs():
    tags = {"title": "A (Lyrics)", "artist": "B"}
    snapshot = copy.deepcopy(tags)
    metadata.build(tags=tags)
    assert tags == snapshot
