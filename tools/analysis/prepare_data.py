#!/usr/bin/env python3
"""Download openly licensed test songs and turn them into scoreboard cases (contract: tools/analysis/cases.py).

    python -m tools.analysis.prepare_data --data DIR aam guitarset candombe groove jamendo [--limit N]

DIR must be outside git. It receives ``sources/`` (downloads), ``audio/``, ``cases/`` and ``MANIFEST.json``. Which songs are
prepared, and their tune/heldout split, come from the committed lists ``tools/analysis/splits/<dataset>.json``. Every source
passes the licence gate of fetch_open_data first. Running again skips what is already there and verified.
Needs soundfile; groove also needs librosa, numpy and mido. How each label is made: docs/analysis/OPEN-TEST-DATA.md.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.request
import zipfile
import zlib
from pathlib import Path

from . import fetch_open_data as fod
from .cases import write_case
from .datasets import load_jams

SPLITS_DIR = Path(__file__).parent / "splits"
CHUNK = 4 * 1024 * 1024
RETRIES = 5


class PrepareError(Exception):
    """Something about a source file or a split list is not as expected."""


def _retry(what: str, fn):
    for attempt in range(1, RETRIES + 1):
        try:
            return fn()
        except (OSError, http.client.HTTPException) as e:     # URLError, timeouts, resets, cut-off bodies
            if attempt == RETRIES:
                raise PrepareError(f"{what}: {e} (after {RETRIES} attempts; run again to resume)") from e
            print(f"  retry {attempt}/{RETRIES - 1} for {what}: {e}", file=sys.stderr)
            time.sleep(5 * attempt)


# --------------------------------------------------------------------------- remote zip (HTTP Range)

class HttpRangeFile(io.RawIOBase):
    """A read-only seekable file over HTTP Range, so zipfile can read single members of a huge archive."""

    def __init__(self, url: str, size: int):
        self.url, self.size, self.pos = url, size, 0
        self._start, self._buf = 0, b""

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset + (0, self.pos, self.size)[whence]
        return self.pos

    def _request(self, start: int, end: int) -> bytes:
        req = urllib.request.Request(self.url, headers={"User-Agent": "open-data-fetch", "Range": f"bytes={start}-{end - 1}"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            if resp.status != 206:
                raise PrepareError(f"{self.url}: server ignored the Range request (status {resp.status})")
            total = resp.headers.get("Content-Range", "").rsplit("/", 1)[-1]
            if total != str(self.size):
                raise PrepareError(f"{self.url}: remote size {total} is not the listed {self.size}")
            data = resp.read()
        if len(data) != end - start:
            raise OSError(f"short read ({len(data)} of {end - start} bytes)")
        return data

    def prefetch(self, start: int, length: int) -> None:
        """Load [start, start+length) into the buffer, in retried pieces."""
        end = min(start + length, self.size)
        parts = [_retry(f"range {a}", lambda a=a: self._request(a, min(a + CHUNK, end))) for a in range(start, end, CHUNK)]
        self._start, self._buf = start, b"".join(parts)

    def readinto(self, b):
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        if not (self._start <= self.pos and self.pos + n <= self._start + len(self._buf)):
            self.prefetch(self.pos, max(n, 256 * 1024))
        offset = self.pos - self._start
        b[:n] = self._buf[offset:offset + n]
        self.pos += n
        return n


def _file_digests(path: Path) -> tuple[int, str]:
    crc, sha = 0, hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            crc = zlib.crc32(chunk, crc)
            sha.update(chunk)
    return crc, sha.hexdigest()


def extract_member(zf: zipfile.ZipFile, name: str, dest: Path, remote: HttpRangeFile | None = None) -> dict:
    """Write one zip member to dest, checked against the CRC32 and size in the central directory."""
    try:
        info = zf.getinfo(name)
    except KeyError:
        raise PrepareError(f"{name}: not in the archive") from None
    if not (dest.exists() and dest.stat().st_size == info.file_size and _file_digests(dest)[0] == info.CRC):
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        if remote:                                 # local header (30 bytes + name + extra) and data in one go
            remote.prefetch(info.header_offset, info.compress_size + 30 + len(name.encode()) + 1024)
        try:
            with zf.open(info) as src, part.open("wb") as out:
                shutil.copyfileobj(src, out, 1 << 20)          # zipfile raises BadZipFile on a CRC mismatch
        except zipfile.BadZipFile as e:
            part.unlink(missing_ok=True)
            raise PrepareError(f"{name}: {e}") from e
        if part.stat().st_size != info.file_size:
            raise PrepareError(f"{name}: size {part.stat().st_size}, expected {info.file_size}")
        part.replace(dest)
    return {"size": info.file_size, "crc32": f"{info.CRC:08x}", "sha256": _file_digests(dest)[1]}


# --------------------------------------------------------------------------- sources under one data folder

class Store:
    """The data folder: gated downloads, zip members, and MANIFEST.json."""

    def __init__(self, root: Path):
        self.root = root
        self._remote: dict[str, tuple[zipfile.ZipFile, HttpRangeFile]] = {}
        path = root / "MANIFEST.json"
        self.manifest = json.loads(path.read_text()) if path.exists() else {}

    def _entry(self, sid: str) -> dict:
        s = fod.check_source(sid, include_large=True)
        entry = self.manifest.setdefault(sid, {})
        entry.update(audio_licence=s["audio_licence"], labels_licence=s["labels_licence"])
        entry.setdefault("files", {})
        entry.setdefault("members", {})
        return entry

    def save(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "MANIFEST.json").write_text(json.dumps(self.manifest, indent=1, sort_keys=True))

    def _spec(self, sid: str, name: str) -> dict:
        for f in fod.check_source(sid, include_large=True)["files"]:
            if Path(f["name"]).name == name or f["name"] == name:
                return f
        raise PrepareError(f"{sid}: no file {name!r} listed in fetch_open_data")

    def whole_file(self, sid: str, name: str) -> Path:
        """Download (resumable) and checksum one listed file."""
        spec, entry = self._spec(sid, name), self._entry(sid)
        target = self.root / "sources" / spec["name"]
        done = entry["files"].get(spec["name"])
        if not (done and target.exists() and target.stat().st_size == spec["size"]):
            entry["files"][spec["name"]] = _retry(spec["name"], lambda: fod.fetch_file(spec, self.root / "sources"))
            self.save()
        return target

    def member_of_file(self, sid: str, archive: str, member: str, dest: Path) -> Path:
        """One member of a whole, checksummed zip."""
        with zipfile.ZipFile(self.whole_file(sid, archive)) as zf:
            self._entry(sid)["members"][f"{archive}!{member}"] = extract_member(zf, member, dest)
        return dest

    def remote_zip(self, sid: str, archive: str) -> tuple[zipfile.ZipFile, HttpRangeFile]:
        key = f"{sid}/{archive}"
        if key not in self._remote:
            spec = self._spec(sid, archive)
            raw = HttpRangeFile(spec["url"], spec["size"])
            self._remote[key] = zipfile.ZipFile(raw), raw
        return self._remote[key]

    def member_of_url(self, sid: str, archive: str, member: str, dest: Path) -> Path:
        """One member of a remote zip, by HTTP Range: verified by CRC32 and size instead of the whole-file md5."""
        key = f"{archive}!{member}"
        done = self._entry(sid)["members"].get(key)
        if not (done and dest.exists() and _file_digests(dest)[1] == done["sha256"]):
            zf, raw = self.remote_zip(sid, archive)
            self._entry(sid)["members"][key] = extract_member(zf, member, dest, raw)
            self.save()
        return dest


# --------------------------------------------------------------------------- shared helpers

def duration_of(path: Path) -> float:
    import soundfile
    return round(float(soundfile.info(str(path)).duration), 3)


def _round(times) -> list[float]:
    return [round(float(t), 4) for t in times]


def _within(times, duration: float) -> list[float]:
    return _round(t for t in times if 0 <= t < duration)


def _case(store: Store, audio: Path, **labels) -> dict:
    return {"audio": audio.relative_to(store.root).as_posix(), "duration_s": duration_of(audio), **labels}


# --------------------------------------------------------------------------- AAM (synthetic full songs)

AAM_ANNOTATIONS = "2001-3000-annotations-v1.1.0.zip"
AAM_MIXES = "2001-3000-audio-mixes.zip"


def _arff_rows(text: str) -> list[list[str]]:
    """Data rows of the AAM ARFF files (some have no @DATA line, so every non-@ line is data)."""
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith(("@", "%"))]
    return list(csv.reader(lines, quotechar="'"))


def parse_aam_beats(text: str, end_s: float | None = None) -> tuple[list[float], list[float]]:
    """beatinfo rows are ``time, bar, quarter, chord``. At some segment changes the file first lists one bar of the old
    segment and then restarts at the boundary; the later rows win, so those phantom beats are dropped."""
    kept: list[tuple[float, int]] = []
    for row in _arff_rows(text):
        t, quarter = float(row[0]), int(row[2])
        while kept and kept[-1][0] >= t - 0.1:     # 0.1 s is below any real beat spacing
            kept.pop()
        kept.append((t, quarter))
    kept = [(t, q) for t, q in kept if end_s is None or t < end_s - 0.05]
    return [t for t, _ in kept], [t for t, q in kept if q == 1]


def aam_key(text: str) -> str:
    """'A#min' -> 'A# minor'."""
    m = re.fullmatch(r"([A-G][#b]?)(maj|min)", text)
    if not m:
        raise PrepareError(f"unreadable AAM key {text!r}")
    return f"{m[1]} {'major' if m[2] == 'maj' else 'minor'}"


def parse_aam_segments(text: str) -> dict:
    """segments rows are ``start, letter, tempo, key, instruments, generator``; the 'end' row closes the song."""
    rows = _arff_rows(text)
    body = [r for r in rows if r[1] != "end"]
    end = next((float(r[0]) for r in rows if r[1] == "end"), None)
    tempos, keys = {float(r[2]) for r in body}, {r[3] for r in body}
    return {
        "bpm": tempos.pop() if len(tempos) == 1 else None,
        "key": aam_key(keys.pop()) if len(keys) == 1 else None,
        "sections": [[round(float(r[0]), 4), r[1]] for r in body],
        "end_s": end,
        "tags": ["synthetic"] + [tag for tag, col in (("dynamic_tempo", 2), ("key_change", 3))
                                 if len({r[col] for r in body}) > 1],
    }


def build_aam(store: Store, cid: str) -> dict:
    ann = store.whole_file("aam_annotations", AAM_ANNOTATIONS)
    with zipfile.ZipFile(ann) as zf:
        seg = parse_aam_segments(zf.read(f"{cid}_segments.arff").decode("utf-8"))
        beats, downs = parse_aam_beats(zf.read(f"{cid}_beatinfo.arff").decode("utf-8"), seg["end_s"])
    audio = store.member_of_url("aam_mixes_2001_3000", AAM_MIXES, f"{cid}_mix.flac", store.root / "audio/aam" / f"{cid}.flac")
    case = _case(store, audio, bpm=seg["bpm"], key=seg["key"], sections=seg["sections"], section_labels="other",
                 vocal_spans=[], tags=seg["tags"])
    case["beats"], case["downbeats"] = _within(beats, case["duration_s"]), _within(downs, case["duration_s"])
    return case


# --------------------------------------------------------------------------- GuitarSet

def guitarset_id(stem: str) -> str:
    """'00_Rock1-90-C#_comp' -> '00_Rock1-90-Cs_comp' ('#' is not file-name safe in the case contract)."""
    return stem.replace("#", "s")


def parse_beat_positions(jams_text: str) -> tuple[list[float], list[float]]:
    """GuitarSet's ``beat_position`` annotation: each value is {position, measure, ...}; position 1 is the downbeat."""
    for ann in json.loads(jams_text)["annotations"]:
        if ann["namespace"] == "beat_position":
            obs = sorted(ann["data"], key=lambda o: o["time"])
            return [o["time"] for o in obs], [o["time"] for o in obs if int(o["value"]["position"]) == 1]
    raise PrepareError("no beat_position annotation")


def build_guitarset(store: Store, cid: str) -> dict:
    with zipfile.ZipFile(store.whole_file("guitarset", "annotation.zip")) as zf:
        stems = {guitarset_id(Path(n).stem): n for n in zf.namelist() if n.endswith(".jams")}
    if cid not in stems:
        raise PrepareError(f"guitarset: no annotation for {cid}")
    jams = store.member_of_file("guitarset", "annotation.zip", stems[cid], store.root / "sources/guitarset/jams" / f"{cid}.jams")
    audio = store.member_of_file("guitarset", "audio_mono-mic.zip", f"{Path(stems[cid]).stem}_mic.wav",
                                 store.root / "audio/guitarset" / f"{cid}.wav")
    known = load_jams(jams)
    beats, downs = parse_beat_positions(jams.read_text(encoding="utf-8"))
    player, rest = cid.split("_", 1)
    tags = ["guitar", f"player_{player}", f"style_{rest.split('-')[0].rstrip('123')}", cid.rsplit("_", 1)[1]]
    case = _case(store, audio, bpm=known.get("bpm"), key=known.get("key"), tags=tags)
    case["beats"], case["downbeats"] = _within(beats, case["duration_s"]), _within(downs, case["duration_s"])
    return case


# --------------------------------------------------------------------------- Candombe

def parse_candombe_beats(text: str) -> tuple[list[float], list[float]]:
    """Rows are ``time,bar.beat``; beat 1 is the downbeat."""
    beats, downs = [], []
    for row in csv.reader(text.splitlines()):
        if not row:
            continue
        try:
            t, beat = float(row[0]), int(row[1].strip().split(".")[1])
        except (IndexError, ValueError):
            raise PrepareError(f"unreadable candombe row {row!r}") from None
        beats.append(t)
        if beat == 1:
            downs.append(t)
    return sorted(beats), sorted(downs)


def build_candombe(store: Store, cid: str) -> dict:
    ann = store.whole_file("candombe", "candombe_annotations.zip")
    with zipfile.ZipFile(ann) as zf:
        beats, downs = parse_candombe_beats(zf.read(f"candombe_annotations/with_bar_number/{cid}.csv").decode("utf-8"))
    with zipfile.ZipFile(store.whole_file("candombe", "candombe_audio.zip")) as zf:
        found = [n for n in zf.namelist() if Path(n).stem == cid and Path(n).suffix.lower() in (".flac", ".wav")]
    if len(found) != 1:
        raise PrepareError(f"candombe: expected one audio file for {cid}, found {found}")
    audio = store.member_of_file("candombe", "candombe_audio.zip", found[0],
                                 store.root / "audio/candombe" / f"{cid}{Path(found[0]).suffix.lower()}")
    case = _case(store, audio, tags=["percussion_only", "non_western"])
    case["beats"], case["downbeats"] = _within(beats, case["duration_s"]), _within(downs, case["duration_s"])
    return case


# --------------------------------------------------------------------------- Groove (drums played to a click)

GROOVE_ZIP = "groove-v1.0.0.zip"
KICK, BACKBEAT, CRASH = {36}, {37, 38, 40}, {49, 52, 55, 57}


def read_midi_notes(path: Path) -> list[tuple[float, int, int]]:
    """[(seconds, note, velocity)] of every note-on."""
    import mido
    t, out = 0.0, []
    for msg in mido.MidiFile(str(path)):           # iteration yields delta times in seconds
        t += msg.time
        if msg.type == "note_on" and msg.velocity:
            out.append((t, msg.note, msg.velocity))
    return out


def audio_onsets(path: Path) -> list[float]:
    import librosa
    y, sr = librosa.load(str(path), sr=22050)
    return list(librosa.onset.onset_detect(y=y, sr=sr, hop_length=128, units="time"))


def check_groove_grid(notes, onsets, bpm: float) -> tuple[bool, bool]:
    """Is the click grid ``k * 60 / bpm`` from time 0 right for this recording? Returns (beats_ok, downbeats_ok).

    beats_ok:     the audio shares the MIDI's time base (>= 90 % of audio onsets within 50 ms of a note), and kick, snare
                  and crash hits sit on the grid clearly more (1.3x) than on the grid shifted by 1/4, 1/2 or 3/4 beat.
    downbeats_ok: in 4/4 from time 0, the snare is mainly on beats 2 and 4 (2x) and kick + crash favour beat 1 over 3 (1.2x).
    """
    if not notes or not onsets:
        return False, False
    times = sorted(t for t, _, _ in notes)
    near = sum(any(abs(o - t) <= 0.05 for t in times) for o in onsets)
    beat = 60.0 / bpm
    accents = [(t / beat, n, v) for t, n, v in notes if n in KICK | BACKBEAT | CRASH]

    def on_grid(shift):
        return sum(v for pos, _, v in accents if abs((pos - shift + 0.5) % 1 - 0.5) <= 0.125)

    beats_ok = near >= 0.9 * len(onsets) and on_grid(0) > 0 and on_grid(0) >= 1.3 * max(on_grid(s) for s in (.25, .5, .75))
    if not beats_ok:
        return False, False
    by_beat = {"snare": [0.0] * 4, "down": [0.0] * 4}
    for pos, note, vel in accents:
        if abs(pos - round(pos)) <= 0.125:
            by_beat["snare" if note in BACKBEAT else "down"][round(pos) % 4] += vel
    s, d = by_beat["snare"], by_beat["down"]
    return True, s[1] + s[3] >= 2 * (s[0] + s[2]) and d[0] > 0 and d[0] >= 1.2 * d[2]


def groove_id(row_id: str) -> str:
    return row_id.replace("/", "_")


def build_groove(store: Store, cid: str) -> dict:
    info = store.root / "sources/groove/info.csv"
    store.member_of_url("groove_full", GROOVE_ZIP, "groove/info.csv", info)
    with info.open(newline="", encoding="utf-8") as fh:
        rows = {groove_id(r["id"]): r for r in csv.DictReader(fh)}
    row = rows.get(cid)
    if not row or not row["audio_filename"] or row["time_signature"] != "4-4":
        raise PrepareError(f"groove: {cid} is not a 4/4 performance with audio")
    midi = store.member_of_url("groove_full", GROOVE_ZIP, f"groove/{row['midi_filename']}",
                               store.root / "sources/groove/midi" / f"{cid}.mid")
    audio = store.member_of_url("groove_full", GROOVE_ZIP, f"groove/{row['audio_filename']}",
                                store.root / "audio/groove" / f"{cid}.wav")
    bpm = float(row["bpm"])
    notes = read_midi_notes(midi)
    beats_ok, downs_ok = check_groove_grid(notes, audio_onsets(audio), bpm)
    case = _case(store, audio, bpm=bpm, vocal_spans=[],
                 tags=["drums_only", f"style_{row['style'].split('/')[0]}", row["drummer"]])
    if beats_ok:
        last = max(t for t, _, _ in notes) + 30.0 / bpm       # no beats over the tail after the playing stops
        grid = [k * 60.0 / bpm for k in range(int(case["duration_s"] * bpm / 60) + 1)]
        grid = [t for t in grid if t <= last]
        case["beats"] = _within(grid, case["duration_s"])
        if downs_ok:
            case["downbeats"] = _within(grid[::4], case["duration_s"])
    case["tags"].append("grid_downbeats" if downs_ok else "grid_beats" if beats_ok else "grid_unverified")
    return case


# --------------------------------------------------------------------------- JamendoLyrics (vocal timing)

JAMENDO_ALLOWED = {"BY", "CC BY"}                 # per-song LicenseType; anything with SA, NC or ND is refused


def slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", plain.lower()).strip("_")


def merge_spans(lines: list[tuple[float, float]], max_gap: float = 1.0) -> list[list[float]]:
    """Sung lines, joined when the silence between them is shorter than max_gap seconds."""
    out: list[list[float]] = []
    for a, b in sorted(lines):
        if out and a - out[-1][1] < max_gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [_round(span) for span in out]


JAMENDO_TAG = "creativecommons.org/licenses/by/3.0"


def audio_licence_tag(path: Path) -> str:
    """The licence URL written in the audio file's own copyright tag ("" when there is none)."""
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format_tags=copyright", "-of", "default=nw=1:nk=1", str(path)]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def check_licence_tag(cid: str, tag: str) -> None:
    """The CSV says which songs are CC BY; the file must not say something else."""
    if JAMENDO_TAG not in tag:
        raise PrepareError(f"jamendo {cid}: the audio file's licence tag is {tag!r}, not CC BY 3.0")


def jamendo_song(rows: list[dict], cid: str) -> dict:
    """The CSV row of a song, only if that song's own licence passes."""
    for r in rows:
        if slug(Path(r["Filepath"]).stem) == cid:
            if " ".join(r["LicenseType"].split()) not in JAMENDO_ALLOWED:
                raise PrepareError(f"jamendo {cid}: LicenseType {r['LicenseType']!r} is not plain CC BY")
            return r
    raise PrepareError(f"jamendo: no song {cid} in JamendoLyrics.csv")


def build_jamendo(store: Store, cid: str) -> dict:
    with store.whole_file("jamendolyrics", "JamendoLyrics.csv").open(newline="", encoding="utf-8") as fh:
        row = jamendo_song(list(csv.DictReader(fh)), cid)
    stem = Path(row["Filepath"]).stem
    mp3 = store.whole_file("jamendolyrics", f"{stem}.mp3")
    check_licence_tag(cid, audio_licence_tag(mp3))
    lines = store.whole_file("jamendolyrics", f"{stem}.csv")
    with lines.open(newline="", encoding="utf-8") as fh:
        spans = merge_spans([(float(r["start_time"]), float(r["end_time"])) for r in csv.DictReader(fh)])
    audio = store.root / "audio/jamendo" / f"{cid}.mp3"
    audio.parent.mkdir(parents=True, exist_ok=True)
    if not (audio.exists() and audio.stat().st_size == mp3.stat().st_size):
        audio.unlink(missing_ok=True)
        os.link(mp3, audio)
    case = _case(store, audio, tags=["vocals", f"lang_{slug(row['Language'])}", f"genre_{slug(row['Genre'])}"])
    case["vocal_spans"] = [[a, min(b, case["duration_s"])] for a, b in spans]
    return case


# --------------------------------------------------------------------------- splits and command line

BUILDERS = {"aam": build_aam, "guitarset": build_guitarset, "candombe": build_candombe,
            "groove": build_groove, "jamendo": build_jamendo}


def load_split(dataset: str, splits_dir: Path = SPLITS_DIR) -> dict[str, list[str]]:
    path = splits_dir / f"{dataset}.json"
    if not path.exists():
        raise PrepareError(f"no split list {path}")
    lists = json.loads(path.read_text(encoding="utf-8"))
    tune, held = lists["tune"], lists["heldout"]
    if len(set(tune + held)) != len(tune) + len(held):
        raise PrepareError(f"{path.name}: an id is listed twice")
    return {"tune": tune, "heldout": held}


def select(lists: dict[str, list[str]], limit: int | None = None) -> list[tuple[str, str]]:
    """[(id, split)] alternating tune and heldout in list order, so a small --limit covers both."""
    queues = {k: list(lists[k]) for k in ("tune", "heldout")}
    out = []
    while any(queues.values()):
        out += [(queues[k].pop(0), k) for k in ("tune", "heldout") if queues[k]]
    return out[:limit] if limit is not None else out


def prepare(store: Store, dataset: str, limit: int | None = None) -> int:
    chosen = select(load_split(dataset), limit)
    for n, (cid, split) in enumerate(chosen, 1):
        case = {"id": cid, "dataset": dataset, "split": split, **BUILDERS[dataset](store, cid)}
        write_case(store.root, case)
        print(f"{dataset} {n}/{len(chosen)} {split:7s} {cid}", flush=True)
    store.save()
    return len(chosen)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("datasets", nargs="+", choices=sorted(BUILDERS))
    ap.add_argument("--data", required=True, help="data folder OUTSIDE git")
    ap.add_argument("--limit", type=int, help="only the first N songs per dataset, alternating tune/heldout")
    a = ap.parse_args(argv)
    root = Path(a.data).expanduser().resolve()
    if fod.inside_git_worktree(root):
        print(f"refused: {root} is inside a git work tree; audio must never be committed", file=sys.stderr)
        return 2
    store = Store(root)
    try:
        for name in a.datasets:
            prepare(store, name, a.limit)
    except (PrepareError, fod.Refused) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
