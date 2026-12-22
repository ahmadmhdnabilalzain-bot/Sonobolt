"""The analysis command finds the song a work folder was made from."""
import json

from djai.lean import cli


def test_the_analysed_song_is_found_and_a_missing_one_is_none(tmp_path):
    assert cli._analysed_audio(tmp_path) is None
    song = tmp_path / "song.wav"
    (tmp_path / "analysis.json").write_text(json.dumps({"source": {"path": str(song)}}))
    assert cli._analysed_audio(tmp_path) is None
    song.write_bytes(b"x")
    assert cli._analysed_audio(tmp_path) == song


def test_the_analysis_command_passes_the_song_on(tmp_path, monkeypatch):
    from djai.lean.analysis import record

    song = tmp_path / "song.wav"
    song.write_bytes(b"x")
    (tmp_path / "analysis.json").write_text(json.dumps({"source": {"path": str(song)}}))
    seen = {}
    monkeypatch.setattr(record, "write", lambda t, audio_path=None: seen.update({t: audio_path}))
    cli.main(["analysis", str(tmp_path)])
    assert seen == {tmp_path: song}
