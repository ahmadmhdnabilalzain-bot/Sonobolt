#!/usr/bin/env python3
"""Fetch openly licensed test material for the analysis metrics, verify checksums.

Plan and licence readings: docs/analysis/OPEN-TEST-DATA.md (3 Dec 2026).

Rules enforced in code:
  * a source is fetched only if BOTH its audio licence and its label licence are in
    ALLOWED_LICENCES (no NC, ND, ShareAlike, "research only" or unstated);
  * a source with a recorded `blocker` (unverified rights) is refused;
  * the destination must be outside any git work tree, so audio never reaches a commit;
  * every file is checked against the source's published md5 and its sha256 is written
    to MANIFEST.json beside the data.

Usage:
  python tools/analysis/fetch_open_data.py --list
  python tools/analysis/fetch_open_data.py --dest /data/open-test guitarset egmd_midi
  python tools/analysis/fetch_open_data.py --dest /data/open-test --include-large groove_full

Standard library only. Not legal advice: licence readings need counsel before any shipped use.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

# Plain permissive licences only. ShareAlike (CC BY-SA) is deliberately absent.
ALLOWED_LICENCES = frozenset({"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "MIT", "Apache-2.0", "PUBLIC-DOMAIN"})

LARGE_BYTES = 2 * 1024**3  # files above this need --include-large


def _z(rec: str, name: str) -> str:
    return f"https://zenodo.org/records/{rec}/files/{name}?download=1"


_G = "https://storage.googleapis.com/magentadata/datasets"


def _f(url: str, name: str, size: int, md5: str) -> dict:
    return {"url": url, "name": name, "size": size, "md5": md5}


_JL = "https://huggingface.co/datasets/jamendolyrics/jamendolyrics/resolve/de188c963fd4539bc769b3feb83582e5a9595e36/"


def _jl(path: str, size: int, md5: str) -> dict:
    return _f(_JL + urllib.parse.quote(path), "jamendolyrics/" + path.rsplit("/", 1)[-1], size, md5)


# Sizes and md5 come from the Zenodo record API or the HTTP x-goog-hash header,
# read on 3 Dec 2026. Licence evidence is quoted in the doc.
SOURCES: dict[str, dict] = {
    "guitarset": {
        "title": "GuitarSet: annotations + mono mic audio (Zenodo 3371780)",
        "audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
        "metrics": ["tempo", "beats", "downbeats", "key", "genre"],
        "files": [
            _f(_z("3371780", "annotation.zip"), "guitarset/annotation.zip", 39132574, "b39b78e63d3446f2e54ddb7a54df9b10"),
            _f(_z("3371780", "audio_mono-mic.zip"), "guitarset/audio_mono-mic.zip", 656927981, "275966d6610ac34999b58426beb119c3"),
        ],
    },
    "groove_midionly": {
        "title": "Groove MIDI (MIDI only, tempo labels)",
        "audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
        "metrics": ["tempo"],
        "files": [_f(f"{_G}/groove/groove-v1.0.0-midionly.zip", "groove/groove-v1.0.0-midionly.zip", 3260318, "0b59b75f6048a60f60f0ffe2e1410d07")],
    },
    "groove_full": {
        "title": "Groove MIDI with drum audio (5.1 GB)",
        "audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
        "metrics": ["tempo", "beats", "genre"],
        "files": [_f(f"{_G}/groove/groove-v1.0.0.zip", "groove/groove-v1.0.0.zip", 5111599714, "99db7e2a087761a913b2abfb19e86181")],
    },
    "egmd_midi": {
        "title": "E-GMD index CSV + MIDI (render audio ourselves or by range read)",
        "audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
        "metrics": ["tempo"],
        "files": [
            _f(f"{_G}/e-gmd/v1.0.0/e-gmd-v1.0.0.csv", "egmd/e-gmd-v1.0.0.csv", 9614713, "a212cb4b1aec205ef1882d9f9bb6150a"),
            _f(f"{_G}/e-gmd/v1.0.0/e-gmd-v1.0.0-midi.zip", "egmd/e-gmd-v1.0.0-midi.zip", 107076192, "c41050781bd6f4e240efb7a71c924cee"),
        ],
    },
    "aam_annotations": {
        "title": "AAM Artificial Audio Multitracks: annotations (tempo/key changes, beats, segments)",
        "audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
        "metrics": ["tempo", "dynamic_tempo", "beats", "downbeats", "key", "sections"],
        "files": [
            _f(_z("5794629", "0001-1000-annotations-v1.1.0.zip"), "aam/0001-1000-annotations-v1.1.0.zip", 8451769, "fab44c247f53292e7f4c37d4850aed70"),
            _f(_z("5794629", "1001-2000-annotations-v1.1.0.zip"), "aam/1001-2000-annotations-v1.1.0.zip", 8601012, "5ad193fc1bbc5987436667371771eecb"),
            _f(_z("5794629", "2001-3000-annotations-v1.1.0.zip"), "aam/2001-3000-annotations-v1.1.0.zip", 8745087, "61956732ad1751f9491a3ba4983a763e"),
        ],
    },
    "aam_mixes_2001_3000": {
        "title": "AAM mixes, songs 2001-3000 (14.8 GB; the set with most tempo changes was measured here)",
        "audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
        "metrics": ["tempo", "dynamic_tempo", "beats", "downbeats", "key", "sections"],
        "files": [_f(_z("5794629", "2001-3000-audio-mixes.zip"), "aam/2001-3000-audio-mixes.zip", 14778424664, "cf716165098919cfa1b144705204ebfc")],
    },
    "candombe": {
        "title": "Uruguayan candombe drumming, beats and downbeats (Zenodo 6533068)",
        "audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
        "metrics": ["beats", "downbeats", "non_western_rhythm"],
        "files": [
            _f(_z("6533068", "candombe_annotations.zip"), "candombe/candombe_annotations.zip", 272783, "f78aff60aa413cb4960c0c77cc31c243"),
            _f(_z("6533068", "candombe_audio.zip"), "candombe/candombe_audio.zip", 658498237, "ccd7f437024807b1a52c0818aa0b7f06"),
        ],
    },
    "jamendolyrics": {
        "title": "JamendoLyrics: only the songs under plain CC BY (audio + line timing)",
        # Per song: JamendoLyrics.csv LicenseType "BY" / "CC BY"; the version (3.0) is read from each mp3's own tag.
        # One song listed as BY is left out: its mp3 tag says Sampling+ 1.0, which the rule refuses.
        # Line timing: the repository's MIT LICENSE excludes only lyrics/ and mp3/.
        "audio_licence": "CC-BY-3.0", "labels_licence": "MIT",
        "metrics": ["vocal_spans"],
        # md5 taken at the pinned revision from files matching its published LFS sha256 / git blob ids.
        "files": [
            _jl("JamendoLyrics.csv", 12775, "7549506a6684a856fe324de3ef1ced29"),
            _jl("LICENSE", 1337, "58cd81ea0a475923b1e79a121dda47a2"),
            _jl("subsets/en/mp3/Rxbyn_-_Bad_Side.mp3", 5672448, "204ff9f45522e9715829aa1416abf52c"),
            _jl("annotations/lines/Rxbyn_-_Bad_Side.csv", 3951, "6d96806ad18484be2409e04a20660956"),
            _jl("subsets/en/mp3/Cortez_-_Feel__Stripped_.mp3", 5947904, "3c93a810173e3651396bbb75252586f2"),
            _jl("annotations/lines/Cortez_-_Feel__Stripped_.csv", 2782, "6788b0277dae53f78718cc5e63177b48"),
            _jl("subsets/fr/mp3/CHRISTMAS_AVEC_TOI_-_imfreshyourepretty.mp3", 6289920, "30a5397fea7aa3e0f0586185075a2fda"),
            _jl("annotations/lines/CHRISTMAS_AVEC_TOI_-_imfreshyourepretty.csv", 2877, "a4d64085785b118338c27300650e410a"),
            _jl("subsets/fr/mp3/Le_musée_d'air_contemporain_-_KPTN.mp3", 4502016, "fccbae272c840adb08bfd1c659623c7a"),
            _jl("annotations/lines/Le_musée_d'air_contemporain_-_KPTN.csv", 2747, "25f84f8d0d5a26143e69d0ad7e94fda7"),
        ],
    },
    # ---- refused on purpose: kept so the refusal is visible and testable ----
    "slakh_redux": {
        "title": "Slakh2100 redux (104 GB)",
        "audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
        "metrics": ["tempo", "beats", "key"],
        "blocker": "MIDI come from Lakh (licence page unreadable here; transcriptions of copyrighted songs); audio rendered with commercial Kontakt patches. Needs counsel.",
        "files": [_f(_z("4599666", "slakh2100_flac_redux.tar.gz"), "slakh/slakh2100_flac_redux.tar.gz", 104322767708, "f4b71b6c45ac9b506f59788456b3f0c4")],
    },
    "salsa_fragments": {
        "title": "Salsa dataset audio fragments",
        "audio_licence": "CC-BY-4.0", "labels_licence": "CC-BY-4.0",
        "metrics": ["beats", "downbeats"],
        "blocker": "Fragments are cut from commercial recordings; the record's CC BY on them is not verified to be the rightsholder's grant.",
        "files": [_f(_z("13120822", "audio_fragments.zip"), "salsa/audio_fragments.zip", 322587919, "4e3936244b230fa9855e3b42d53201d1")],
    },
    "giantsteps_beatport_key": {
        "title": "Beatport EDM Key (Zenodo 1101082)",
        "audio_licence": "CC-BY-SA-4.0", "labels_licence": "CC-BY-SA-4.0",
        "metrics": ["key"],
        "blocker": "ShareAlike, and the audio belongs to Beatport.",
        "files": [_f(_z("1101082", "audio.zip"), "beatport_key/audio.zip", 2127891180, "f490ee6c23578482d6fcfa11b82636a1")],
    },
    "mtg_jamendo": {
        "title": "MTG-Jamendo",
        "audio_licence": "CC-BY-NC-SA-4.0", "labels_licence": "CC-BY-NC-SA-4.0",
        "metrics": ["genre"],
        "blocker": "Non-commercial.",
        "files": [],
    },
}


class Refused(Exception):
    """A source failed the licence or safety gate."""


def check_source(sid: str, include_large: bool = False) -> dict:
    """Return the source or raise Refused. This is the licence gate."""
    if sid not in SOURCES:
        raise Refused(f"{sid}: unknown source")
    s = SOURCES[sid]
    for key in ("audio_licence", "labels_licence"):
        lic = s.get(key)
        if lic not in ALLOWED_LICENCES:
            raise Refused(f"{sid}: {key} {lic!r} is not in the allowlist {sorted(ALLOWED_LICENCES)}")
    if s.get("blocker"):
        raise Refused(f"{sid}: blocked: {s['blocker']}")
    if not s["files"]:
        raise Refused(f"{sid}: no files listed")
    for f in s["files"]:
        if not f.get("md5"):
            raise Refused(f"{sid}: {f['name']} has no checksum")
        if f["size"] > LARGE_BYTES and not include_large:
            raise Refused(f"{sid}: {f['name']} is {f['size'] / 1e9:.1f} GB; pass --include-large")
    return s


def inside_git_worktree(path: Path) -> bool:
    p = path
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        r = subprocess.run(["git", "-C", str(p), "rev-parse", "--is-inside-work-tree"],
                           capture_output=True, text=True)
    except FileNotFoundError:
        return False
    return r.returncode == 0 and r.stdout.strip() == "true"


def _digests(path: Path) -> tuple[str, str]:
    md5, sha = hashlib.md5(), hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            md5.update(chunk)
            sha.update(chunk)
    return md5.hexdigest(), sha.hexdigest()


def _download(url: str, part: Path, size: int) -> None:
    have = part.stat().st_size if part.exists() else 0
    if have > size:
        part.unlink()
        have = 0
    if have == size:
        return
    req = urllib.request.Request(url, headers={"User-Agent": "open-data-fetch"})
    if have:
        req.add_header("Range", f"bytes={have}-")
    with urllib.request.urlopen(req, timeout=60) as resp:
        if have and resp.status != 206:
            have = 0
            part.unlink()
        with part.open("ab" if have else "wb") as out:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)


def fetch_file(f: dict, dest: Path) -> dict:
    target = dest / f["name"]
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        part = target.with_name(target.name + ".part")
        _download(f["url"], part, f["size"])
        part.rename(target)
    md5, sha = _digests(target)
    if target.stat().st_size != f["size"] or md5 != f["md5"]:
        target.rename(target.with_name(target.name + ".bad"))
        raise Refused(f"{f['name']}: checksum or size mismatch (md5 {md5}); moved to .bad")
    return {"name": f["name"], "size": f["size"], "md5": md5, "sha256": sha, "url": f["url"]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", nargs="*", help="source ids (see --list)")
    ap.add_argument("--list", action="store_true", help="show sources and whether each passes the gate")
    ap.add_argument("--dest", help="directory OUTSIDE git for the data")
    ap.add_argument("--include-large", action="store_true", help="allow files above 2 GB")
    ap.add_argument("--dry-run", action="store_true", help="run the gate, download nothing")
    a = ap.parse_args(argv)

    if a.list or not a.sources:
        for sid, s in SOURCES.items():
            try:
                check_source(sid, include_large=True)
                state = "ok"
            except Refused as e:
                state = f"REFUSED ({str(e).split(': ', 1)[1]})"
            gb = sum(f["size"] for f in s["files"]) / 1e9
            print(f"{sid:26s} {gb:8.2f} GB  {s['audio_licence']}/{s['labels_licence']}  {state}")
        return 0

    if not a.dest:
        print("--dest is required", file=sys.stderr)
        return 2
    dest = Path(a.dest).expanduser().resolve()
    if inside_git_worktree(dest):
        print(f"refused: {dest} is inside a git work tree; audio must never be committed", file=sys.stderr)
        return 2
    try:
        chosen = [(sid, check_source(sid, a.include_large)) for sid in a.sources]
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    if a.dry_run:
        for sid, s in chosen:
            print(f"would fetch {sid}: {len(s['files'])} files, {sum(f['size'] for f in s['files']) / 1e6:.1f} MB")
        return 0

    dest.mkdir(parents=True, exist_ok=True)
    manifest_path = dest / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    for sid, s in chosen:
        entries = [fetch_file(f, dest) for f in s["files"]]
        manifest[sid] = {"audio_licence": s["audio_licence"], "labels_licence": s["labels_licence"], "files": entries}
        manifest_path.write_text(json.dumps(manifest, indent=2))
        print(f"{sid}: {len(entries)} files verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
