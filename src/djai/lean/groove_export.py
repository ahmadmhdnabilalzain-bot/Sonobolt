"""Deliver a groove intro: the ``Edit`` as a tagged 320 kbps MP3, and a rekordbox collection XML with its grid and cues.

The MP3 copies title, artist, album, year and cover from the original file, sets the BPM tag, and carries no other
input metadata (DJAI-272). Its true peak is measured on the decoded file and kept at or under ``CEILING_DBTP``; the
decoded file is checked again by ``file_check``.

Limits:

- ffmpeg only; tags that are not title, artist, album, year or cover are dropped.
- The XML follows Pioneer's published element list (``xml_format_list``: DJ_PLAYLISTS / COLLECTION / TRACK / TEMPO /
  POSITION_MARK / PLAYLISTS). No rekordbox here: the import itself is NOT verified.
- ``REKORDBOX_MP3_OFFSET_S`` is an assumption from third-party measurements, not from Pioneer. See its comment.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from pathlib import Path
from urllib.parse import quote

import numpy as np

from . import audio_io
from .groove_types import BEATS, Edit
from .limiter import true_peak_dbtp

RATE_OUT = 44100  # delivery format: CD rate, what every player takes
BITRATE = "320k"  # CBR, the delivery format
CEILING_DBTP = -1.0  # true peak allowed in the decoded MP3 (INTROS-V3 acceptance 3)
TRIM_MARGIN_DB = 0.15  # lands under the ceiling although the next encode's overshoot differs a little
ENCODE_TRIES = 4  # each try removes the measured excess; more than this means something else is wrong
NAME_MAX = 180  # characters of a file name, safe on every file system once a folder is in front
NAME_BYTES = 200  # and UTF-8 bytes: Linux stops at 255, Arabic letters take two, CJK three
# Where rekordbox places time 0 of a CBR MP3 with an "Info" header, relative to a gapless decoder (ffmpeg, whose
# timeline every time in this package uses): the Info frame played as silence (1152 samples) plus encoder delay (576)
# plus decoder delay (529) = 2257 samples at 44.1 kHz. Two independent third-party measurements agree (about 51 ms and
# 49 ms); older converter notes speak of 26 ms between applications. NOT verified here: import one file and look.
REKORDBOX_MP3_OFFSET_S = 2257 / 44100
TEXT_TAGS = ("title", "artist", "album")  # copied to the MP3
HINT_TAGS = ("genre", "language")  # read for beat_layer only, never written
_CONTROL = re.compile(r"[\x00-\x1f\x7f\ud800-\udfff\ufffe\uffff]+")  # not allowed in XML


def read_tags(path: str | Path) -> dict:
    """``{title, artist, album, year}`` of any FFmpeg-readable file (missing keys are absent) and ``cover``: bool.
    Also ``genre`` and ``language`` when tagged."""
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format_tags:stream_tags:stream=codec_type",
            "-of",
            "json",
            str(Path(path).absolute()),  # a leading "-" or "name:" is not an option or protocol
        ],
        capture_output=True,
        check=True,
    ).stdout
    info = json.loads(out.decode("utf-8", "replace") or "{}")
    merged: dict[str, str] = {}
    streams = info.get("streams", [])
    # Ogg keeps tags on the audio stream, everything else on the container: the container wins
    sources = [s.get("tags", {}) for s in streams if s.get("codec_type") == "audio"]
    for tags in [*sources, info.get("format", {}).get("tags", {})]:
        clean = {k.lower(): _CONTROL.sub(" ", str(v)).strip() for k, v in tags.items()}
        merged.update({k: v for k, v in clean.items() if v})
    result = {k: merged[k] for k in (*TEXT_TAGS, *HINT_TAGS) if k in merged}
    year = re.search(
        r"(?:19|20)\d\d",
        merged.get("date") or merged.get("tyer") or merged.get("year") or "",
    )
    if year:
        result["year"] = year.group(0)
    result["cover"] = any(s.get("codec_type") == "video" for s in streams)
    return result


def tempo_text(bpm: float) -> str:
    """The tempo as the tag says it: whole where it is whole, else its decimals. Rounded to a whole number, 100.5 BPM would be over a second off after four minutes."""
    return f"{bpm:.3f}".rstrip("0").rstrip(".")


def safe_part(text: str) -> str:
    """Text usable in a file name on Windows, macOS and Linux; non-Latin letters stay."""
    text = unicodedata.normalize("NFC", text)
    text = "".join(c for c in text if unicodedata.category(c)[0] != "C")
    text = re.sub(r'[<>:"/\\|?*]+', " ", text)
    return re.sub(r"\s+", " ", text).strip(" .")


def file_name(tags: dict, source_stem: str, *, number: int | None = None) -> str:
    """``NN - Artist - Title.mp3`` when both tags exist, else the source's own name. ``number``: position in the batch;
    without one, the digits the source name starts with."""
    if number is None:
        lead = re.match(r"\s*(\d{1,3})(?!\d)", source_stem)
        number = int(lead.group(1)) if lead else None
    artist, title = safe_part(tags.get("artist", "")), safe_part(tags.get("title", ""))
    if artist and title:
        body = f"{artist} - {title}"
    else:
        body = safe_part(
            re.sub(r"^\s*\d{1,3}(?!\d)[\s._-]*", "", source_stem)
            if number is not None
            else source_stem
        )
    head = f"{number:02d}" if number is not None else ""
    name = " - ".join(p for p in (head, body) if p) or "intro"
    name = name[:NAME_MAX].encode()[:NAME_BYTES].decode("utf-8", "ignore")
    return name.rstrip(" .") + ".mp3"


def _encode(
    wav: Path, source: Path | None, target: Path, tags: dict, cover: bool
) -> None:
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(wav)]
    if cover and source is not None:
        cmd += [
            "-i",
            str(source),
            "-map",
            "0:a",
            "-map",
            "1:v:0",
            "-c:v",
            "copy",
            "-disposition:v",
            "attached_pic",
            "-metadata:s:v",
            "comment=Cover (front)",
        ]
    cmd += [
        "-map_metadata",
        "-1",
        "-map_chapters",
        "-1",
        "-fflags",
        "+bitexact",
        "-flags:a",
        "+bitexact",
        "-codec:a",
        "libmp3lame",
        "-b:a",
        BITRATE,
        "-ar",
        str(RATE_OUT),
        "-ac",
        "2",
        "-id3v2_version",
        "3",
    ]
    for key, value in tags.items():
        cmd += ["-metadata", f"{key}={value}"]
    subprocess.run([*cmd, str(target)], check=True, capture_output=True)


def decoded_checks(mp3: Path, edit: Edit, song_audio: np.ndarray | None = None) -> list:
    """``file_check.check`` on the delivered file; ``song_audio``: the untouched song at the file's tempo and rate."""
    from . import (
        file_check,
    )  # deferred: a sibling stage, and only needed when a file exists

    return file_check.check(
        str(mp3), bpm=edit.bpm, intro_bars=edit.intro_bars, rate=edit.rate, source=song_audio, source_at_s=edit.source_at_s,
        loudness_capped=edit.report.get("loudness", {}).get("capped", False), one_tempo_until_s=edit.one_tempo_until_s,
    )


def export(
    edit: Edit,
    source: str | Path,
    out_dir: str | Path,
    *,
    number: int | None = None,
    suffix: bool = False,
    recheck: bool = True,
    song_audio: np.ndarray | None = None,
) -> dict:
    """``edit`` -> one MP3 in ``out_dir``, tagged from ``source`` (title unchanged, plus " (Intro)" with ``suffix``).
    Returns ``{path, name, tags, true_peak_dbtp, trim_db, peak_ok, beat1_s, entry_s, duration_s, bpm, checks}``;
    times are on the gapless-decoded timeline. ``checks`` is None without ``recheck``;
    ``song_audio`` (the song before editing, at the file's tempo) lets them tell its own breaks and ending from ours.
    """
    source, out_dir = Path(source).absolute(), Path(out_dir).absolute()  # ffmpeg reads "-x" and "a:" wrongly
    out_dir.mkdir(parents=True, exist_ok=True)
    found = read_tags(source)
    tags = {k: found[k] for k in TEXT_TAGS if k in found}
    if suffix and "title" in tags:
        tags["title"] += " (Intro)"
    if "year" in found:
        tags["TYER"] = found["year"]  # ID3v2.3 year frame
    tags["TBPM"] = tempo_text(edit.bpm)
    target = out_dir / file_name(found, source.stem, number=number)
    if target.exists() and target.samefile(source):  # original audio is never overwritten, whatever the spelling
        target = target.with_name(f"{target.stem} (Intro).mp3")
    audio = np.asarray(edit.audio, np.float32)
    if not (np.isfinite(audio).all() and np.any(audio)):
        raise ValueError("the edit audio is empty, silent or holds NaN: no file written")
    trim_db = min(0.0, CEILING_DBTP - TRIM_MARGIN_DB - 20 * np.log10(float(np.abs(audio).max())))
    cover = bool(found.get("cover"))
    # built aside and moved in whole: a failure leaves nothing that looks like a delivery
    with tempfile.TemporaryDirectory(dir=out_dir, prefix=".export-") as tmp:
        wav, part = Path(tmp) / "edit.wav", Path(tmp) / "part.mp3"
        for attempt in range(ENCODE_TRIES):
            audio_io.save_wav(wav, audio * np.float32(10 ** (trim_db / 20)), edit.rate)
            try:
                _encode(wav, source, part, tags, cover)
            except subprocess.CalledProcessError:
                if not cover:
                    raise
                cover = False  # a cover ffmpeg cannot copy must not cost the file
                _encode(wav, source, part, tags, cover)
            # FFmpeg prints one decimal, so -0.98 reads -1.0 and passes: the file is also read as its check reads it
            true_peak = max(audio_io.true_peak_dbtp(part), true_peak_dbtp(audio_io.load(part, edit.rate))[0])
            if true_peak <= CEILING_DBTP or attempt == ENCODE_TRIES - 1:
                break
            trim_db -= true_peak - CEILING_DBTP + TRIM_MARGIN_DB
        os.replace(part, target)
    return {
        "path": str(target),
        "name": target.name,
        "tags": {**tags, "cover": cover},
        "true_peak_dbtp": round(float(true_peak), 2),
        "trim_db": round(float(trim_db), 2),
        "peak_ok": bool(true_peak <= CEILING_DBTP),
        "bpm": float(edit.bpm),
        "beat1_s": edit.beat0 / edit.rate,
        "entry_s": edit.entry / edit.rate,
        "duration_s": len(audio) / edit.rate,
        "intro_bars": int(edit.intro_bars),
        "checks": decoded_checks(target, edit, song_audio) if recheck else None,
    }


def _location(path: str | Path, root: str | None) -> str:
    """``file://localhost/...`` URI. ``root``: the folder the files will sit in on the DJ's computer (``C:/Intros``)."""
    p = Path(path)
    full = (
        f"{root.replace(chr(92), '/').rstrip('/')}/{p.name}"
        if root
        else p.resolve().as_posix()
    )
    return "file://localhost/" + quote(full.lstrip("/"), safe="/:")


def rekordbox_xml(
    entries: Sequence[dict],
    path: str | Path,
    *,
    offset_s: float = REKORDBOX_MP3_OFFSET_S,
    root: str | None = None,
    playlist: str = "Intros",
) -> Path:
    """Write a rekordbox collection XML. ``entries``: the dicts ``export`` returns (``path, bpm, beat1_s, entry_s,
    duration_s, tags``). The grid starts on beat 1 of the intro (``beat1_s + offset_s``, Battito 1); memory cues and
    hot cues A and B mark the intro start and the song start."""
    doc = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    ET.SubElement(
        doc, "PRODUCT", Name="rekordbox", Version="6.0.0", Company="AlphaTheta"
    )
    collection = ET.SubElement(doc, "COLLECTION", Entries=str(len(entries)))
    for number, entry in enumerate(entries, 1):
        tags, file = entry.get("tags") or {}, Path(entry["path"])
        attrs = {
            "TrackID": str(number),
            "Name": tags.get("title") or file.stem,
            "Artist": tags.get("artist", ""),
            "Album": tags.get("album", ""),
            "Year": tags.get("TYER", ""),
            "Kind": "MP3 File",
            "Size": str(file.stat().st_size) if file.exists() else "0",
            "TotalTime": str(int(round(entry["duration_s"]))),
            "AverageBpm": f"{entry['bpm']:.2f}",
            "BitRate": BITRATE.rstrip("k"),
            "SampleRate": str(RATE_OUT),
            "Location": _location(file, root),
        }
        track = ET.SubElement(
            collection, "TRACK", {k: v for k, v in attrs.items() if v != ""}
        )
        beat1 = entry["beat1_s"] + offset_s
        ET.SubElement(
            track,
            "TEMPO",
            Inizio=f"{beat1:.3f}",
            Bpm=f"{entry['bpm']:.2f}",
            Metro=f"{BEATS}/4",
            Battito="1",
        )
        marks = (("Intro", beat1), ("Song", entry["entry_s"] + offset_s))
        for hot, (name, start) in enumerate(marks):
            for slot in (-1, hot):  # -1: memory cue; 0 and 1: hot cues A and B
                ET.SubElement(
                    track,
                    "POSITION_MARK",
                    Name=name,
                    Type="0",
                    Start=f"{start:.3f}",
                    Num=str(slot),
                )
    top = ET.SubElement(
        ET.SubElement(doc, "PLAYLISTS"), "NODE", Type="0", Name="ROOT", Count="1"
    )
    node = ET.SubElement(
        top, "NODE", Type="1", Name=playlist, Entries=str(len(entries)), KeyType="0"
    )
    for number in range(1, len(entries) + 1):
        ET.SubElement(node, "TRACK", Key=str(number))
    ET.indent(doc)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(doc).write(path, encoding="UTF-8", xml_declaration=True)
    return path
