"""Puts a recording on a booth deck: the song folder ``song.load`` reads, made with the lean pipeline's own analysis
(DJAI-556). The song is remade to one exact whole-number tempo (``one_tempo``), its stems levelled to the mix first.

The folder holds ``song.json`` (no, bpm, beat0, bars, scale, key, sections, confidence), ``mix.npy`` and the four stems as
int16 (value x ``scale``) and ``sheet.json``, the numbers of the song sheet. No title or artist is written. The recording is
only read.

Limits: the grid, key, sections and words are estimates; ``confidence`` says how the grid was found. A sample over 1.5 is
clipped and counted.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE, groove_build
from ..setplan import estimate_key
from . import sheet, song as deck_song

SCALE = 1.5 / 32767          # int16 with 3.5 dB of room over full scale: separated stems can exceed it


def _int16(x: np.ndarray) -> tuple[np.ndarray, int]:
    v = np.asarray(x, np.float64) / SCALE
    over = int(np.count_nonzero(np.abs(v) > 32767))
    return np.clip(np.rint(v), -32767, 32767).astype(np.int16), over


def make(recording: str | Path, stems_dir: str | Path, out: str | Path, no: str, *, beats=None,
         sections: bool = True) -> Path:
    """``out / no``. ``beats``: ``(beats_s, downbeats_s)`` to skip the tracker; ``sections``: hear the words for them."""
    from ..one_tempo import remake

    recording, folder = Path(recording), Path(out) / no
    files = groove_build.find_stems(Path(stems_dir))
    if files is None:
        raise ValueError("drums, bass, vocals and other (or melody) stems are needed")
    trace, warnings = [], []
    mix, stems = groove_build.load_audio(recording, files)
    stems = groove_build.level_stems(mix, stems, trace, warnings)
    times, downs = groove_build._track(recording, beats, trace, warnings)          # the builder's own tracking step
    song = remake(mix, stems, times, downs, SAMPLE_RATE)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "song.json").unlink(missing_ok=True)                                 # written last: no half folder
    if sections:
        song.report.update(groove_build.tag_hints(recording, warnings))
        groove_build.section_map(song, recording, folder / "work", len(mix) / SAMPLE_RATE, trace, warnings)
        for copy in (folder / "work").glob("*.wav"):      # the words stay cached; the audio copies are a third of a GB a song
            copy.unlink()
    clipped = 0
    for name, audio in (("mix", song.mix), *song.stems.items()):
        data, over = _int16(audio)
        clipped += over
        np.save(folder / f"{name}.npy", data)
    found = estimate_key({k: song.stems[k] for k in ("bass", "other")}, song.rate)
    parts = [{"label": s["label"], "start_bar": int(s["start_bar"]), "end_bar": int(s["end_bar"]), "level": s.get("level")}
             for s in (song.report.get("song_map") or {}).get("sections") or []]
    record = {"no": no, "bpm": float(song.bpm), "beat0": int(song.beat0), "bars": int(song.bars), "scale": SCALE,
              "key": {k: found.get(k) for k in ("key", "camelot", "confidence")}, "sections": parts,
              "confidence": song.report.get("confidence"), "warnings": warnings + list(song.report.get("reasons") or []),
              "clipped_samples": clipped}
    (folder / "song.json").write_text(json.dumps(record), encoding="utf-8")
    measured = sheet.measure(deck_song.load(folder))
    (folder / "sheet.json").write_text(json.dumps(measured), encoding="utf-8")
    return folder


def main(argv=None) -> None:
    """``python -m djai.lean.booth.deck RECORDING STEMS_DIR OUT NO``"""
    import argparse
    import logging

    ap = argparse.ArgumentParser(prog="djai.lean.booth.deck")
    for name in ("recording", "stems", "out", "no"):
        ap.add_argument(name)
    ap.add_argument("--no-sections", action="store_true", help="skip hearing the words for the section map")
    a = ap.parse_args(argv)
    logging.getLogger(__name__).warning("song folder written: %s",
                                        make(a.recording, a.stems, a.out, a.no, sections=not a.no_sections))


if __name__ == "__main__":
    main()
