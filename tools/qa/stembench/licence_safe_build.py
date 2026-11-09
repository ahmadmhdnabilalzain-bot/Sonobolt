"""Builds ``licence_safe_index.json`` and the attribution notice from the downloaded packs (DJAI-212).

    python tools/qa/stembench/licence_safe_build.py build ROOT    # hash every file, assign roles, write the index
    python tools/qa/stembench/licence_safe_build.py check ROOT    # verify every file's sha256 against the index
    python tools/qa/stembench/licence_safe_build.py notice        # rewrite third_party/licence-safe-music/NOTICE.md

A pack's role rule maps a file name to drums, bass, vocals or melody (everything else), or skips the file (a master
mix, a duplicate take). The rules are by file name only: nobody listened to the stems.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import soundfile as sf

import licence_safe as LS

NOTICE = Path(__file__).resolve().parents[3] / "third_party" / "licence-safe-music" / "NOTICE.md"
AUDIO_SUFFIXES = (".wav", ".mp3", ".ogg", ".flac")
MIN_SECONDS = 30
LICENCE_URLS = {"CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
                "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
                "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/"}
IA = "https://archive.org/details/"
FS = "https://freesound.org/people/"


@dataclass(frozen=True)
class Rule:
    """First matching pattern decides the role; no match is melody; ``skip`` drops the file."""
    order: tuple[tuple[str, str], ...] = ()
    skip: str | None = None

    def role_of(self, name: str) -> str | None:
        if self.skip and re.search(self.skip, name, re.I):
            return None
        return next((role for role, pat in self.order if re.search(pat, name, re.I)), "melody")


@dataclass(frozen=True)
class Pack:
    id: str
    folder: str
    rule: Rule
    title: str
    author: str
    licence_id: str
    genre: str
    page: str


DRUM_WORDS = r"kick|snare|hat|drum|amen|clap|percuss|cymbal|\btom\b|timpani|castanet|heart ?beat"
STANDARD = Rule((("drums", "drum"), ("bass", "bass")), skip=r"^mix\.mp3$")                       # Wainwright's naming
ARTESHTORM = Rule((("melody", r"sfx|gun reload|radio fm|splash noiz|fx "), ("drums", DRUM_WORDS), ("bass", r"bass|808|\bsub\b")))
WAINWRIGHT = "Andrew Richard Wainwright (archive.org uploader account)"
ALBUMDB_AUTHORS = "Tom McKenzie, Emmanouil Moliner Juanpere, Alex Wright (AlbumDB)"


def _arteshtorm(slug: str, folder: str, title: str, genre: str, page: str) -> Pack:
    return Pack(f"arteshtorm-{slug}", f"genre-packs/{folder}", ARTESHTORM, title, "Arteshtorm", "CC-BY-4.0", genre, IA + page)


def _wainwright(slug: str, folder: str, title: str, genre: str, licence_id: str, page: str) -> Pack:
    return Pack(f"wainwright-{slug}", f"genre-packs/{folder}", STANDARD, title, WAINWRIGHT, licence_id, genre, IA + page)


PACKS = (
    Pack("pick-a-side", "genre-packs/ia-pick-a-side-snyder/extracted/Pick A Side/stems",
         Rule((("vocals", "vocals"), ("drums", "drums|percussion"), ("bass", "bass"))), "Pick A Side",
         "Eric Snydr (Vermin Industries LLC)", "CC-BY-4.0", "unstated (band: vocals, drums, bass, guitar, keys, strings)", IA + "pick-a-side_202604"),
    Pack("vasas-living-room-floor", "genre-packs/ia-vasas-living-room-floor",
         Rule((("drums", "dm1"), ("bass", "bass"), ("vocals", "vocals"))), "Living Room Floor", "Mike Vasas", "CC-BY-3.0",
         "funk / neo-soul (live-played)", IA + "living-room-floor-mike-vasas-full-song-multitrack"),
    Pack("van-klimen-cabeza-de-platino", "other-sources/internet-archive/ia-LDQT-STEMS-cabeza-de-platino-128",
         Rule((("drums", "BATERIA"), ("bass", "BAJO"), ("vocals", "VOZ|COROS"))), "Cabeza de Platino (LDQT stems)", "Van Klimen",
         "CC-BY-4.0", "Spanish-language pop / electronic", IA + "LDQT-STEMS"),
    Pack("ten-letters-into-the-light", "other-sources/internet-archive/ia-tenletters-intothelightstems-reality",
         Rule((("drums", "Drums"), ("bass", "Bass"), ("vocals", "Vocal")), skip=r"\.mp3$|-1\.wav$"),
         "Into The Light feat. ESARA (Reality stems)", "Ten Letters", "CC0-1.0",
         "unstated (band + female vocal, cello, flute, sax)", IA + "tenletters-intothelightstems-reality"),
    Pack("opticalnoise-mirage", "genre-packs/fs-opticalnoise-mirage",
         Rule((("drums", "drums"), ("bass", "bass"), ("vocals", "vocals"))), "Mirage", "opticalnoisee", "CC-BY-4.0",
         "electronic (not verified by ear)", FS + "opticalnoisee/sounds/851410/"),
    Pack("deadrobot-orion", "genre-packs/fs-drm-orion-144bpm",
         Rule((("drums", "Kick|Snare|Percussion|Fills"), ("bass", "Bass"), ("vocals", "Vocals")), skip="Full-Mix"),
         "Orion (144 BPM kit)", "deadrobotmusic", "CC0-1.0", "EDM / dance (author tags: edm, dance, lofi)",
         FS + "deadrobotmusic/sounds/623297/"),
    Pack("deadrobot-web-crawler", "genre-packs/fs-drm-web-crawler-174bpm",
         Rule((("drums", "Kick|Snare|Percussion"), ("bass", "Bass"), ("vocals", "Vocals")), skip="Full-Mix"),
         "Web Crawler (174 BPM kit)", "deadrobotmusic", "CC0-1.0", "drum and bass / EDM", FS + "deadrobotmusic/sounds/623187/"),
    Pack("jcmac-let-me-get-a-drink", "genre-packs/fs-jcmac-let-me-get-a-drink",
         Rule((("drums", "drums"), ("bass", "bass"), ("vocals", "vocals")), skip="BAD-CUT"),      # one vocal take is a bad edit
         "Let Me Get a Drink", "J.C.MAC", "CC-BY-4.0", "hip-hop / pop (not verified by ear)", FS + "J.C.MAC/packs/40534/"),
    Pack("pascoe-file-bomb", "genre-packs/ia-pascoe-file-bomb-140bpm",
         Rule((("drums", r"^0[1-7] "), ("bass", r"^(08|09|10|11) "))), "File Bomb (140 BPM)", "Richard Pascoe", "CC0-1.0",
         "dubstep / reggae (sub bass)", IA + "FileBombRemixPackage"),
    _wainwright("under-the-over", "ia-wainwright-under-the-over-house-120bpm", "Under The Over", "house", "CC0-1.0", "StemCombo1"),
    _wainwright("hardcore-1", "ia-wainwright-hardcore-1-160bpm", "Hardcore 1", "hardcore (160 BPM)", "CC-BY-3.0",
                "andrewrichardwainwright_hotmail_Mix_201702"),
    _wainwright("death-of-ase", "ia-wainwright-death-of-ase-dnb", "Death of Ase (Grieg) drum & bass", "drum and bass", "CC-BY-3.0",
                "andrewrichardwainwright_hotmail_Mix_20160814"),
    _wainwright("trance-17", "ia-wainwright-trance-17", "Trance 17", "trance", "CC0-1.0", "andrewrichardwainwright_hotmail_Mix_20170216"),
    _wainwright("zopiclone", "ia-wainwright-zopiclone", "Zopiclone", "electronic", "CC0-1.0", "Zopiclone"),
    _wainwright("sizzle", "ia-wainwright-sizzle", "Sizzle", "electronic", "CC0-1.0", "andrewrichardwainwright_hotmail_Mix_20160423"),
    _wainwright("fdt-y", "ia-wainwright-fdt-y", "FDT Y", "electronic", "CC-BY-3.0", "andrewrichardwainwright_hotmail_Mix_20170420"),
    _arteshtorm("out-of-control", "ia-arteshtorm-out-of-control-163bpm", "Out of Control", "drum and bass / jungle (163 BPM)", "OutofControl-Stems"),
    _arteshtorm("welcome-to-paradtise", "ia-arteshtorm-welcome-to-paradtise-193bpm", "Welcome to Paradtise",
                "rock / metal-leaning (193 BPM, distortion guitar)", "hq-rock-kit"),
    _arteshtorm("dull-jungle", "ia-arteshtorm-dull-jungle-b-side", "Dull Jungle B-Side", "jungle with distortion guitar and orchestra",
                "DullJungleB-Side-Stems"),
    _arteshtorm("mirage-or-quantum", "ia-arteshtorm-mirage-or-quantum-b-side", "Mirage or quantum? B-Side",
                "orchestral / metal chords with 808", "mirageorquantumb-side-stems"),
    _arteshtorm("baussea", "ia-arteshtorm-baussea", "BAuSSea", "EDM", "BAuSSea-Stems"),
)
ALBUMDB_RULE = Rule((("drums", r"^(drums|perc)_"), ("bass", "^bass"), ("vocals", "^vox")))
ALBUMDB_DIR = "academic/albumdb/extracted/stems_mixed"


def _albumdb_packs(root: Path) -> list[Pack]:
    """One pack per song folder; song 10 has no drums and is left out."""
    packs = []
    for d in sorted((root / ALBUMDB_DIR).iterdir()):
        if d.is_dir() and not d.name.startswith("10 "):
            slug = re.sub("[^a-z0-9]+", "-", d.name[3:].lower()).strip("-")
            packs.append(Pack(f"albumdb-{d.name[:2]}-{slug}", f"{ALBUMDB_DIR}/{d.name}", ALBUMDB_RULE, d.name[3:], ALBUMDB_AUTHORS,
                              "CC-BY-4.0", "indie rock / folk (lead and backing vocals)", "https://zenodo.org/records/19683001"))
    return packs


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 22):
            h.update(block)
    return h.hexdigest()


def _track_files(pack: Pack, root: Path, skipped: list[str]) -> list[dict]:
    files, seen = [], set()
    for path in sorted((root / pack.folder).rglob("*")):
        role = pack.rule.role_of(path.name) if path.is_file() and path.suffix.lower() in AUDIO_SUFFIXES else None
        if role is None:
            continue
        digest = _sha256(path)
        if digest in seen:
            skipped.append(f"{pack.id}: duplicate {path.name}")
            continue
        seen.add(digest)
        info = sf.info(str(path))
        pan = "L" if re.search(r"_l\.wav$", path.name) else "R" if re.search(r"_r\.wav$", path.name) else None
        files.append({"path": path.relative_to(root).as_posix(), "role": role, "sha256": digest, "seconds": round(info.duration, 1),
                      "channels": info.channels, "codec": path.suffix.lower().lstrip("."), **({"pan": pan} if pan and info.channels == 1 else {})})
    return files


def build(root: Path) -> tuple[dict, list[str]]:
    """The index document for the packs under ``root``, and a line for each pack or file that was left out."""
    LS.refuse_restricted(root)
    tracks, skipped = [], []
    for pack in (*PACKS, *_albumdb_packs(root)):
        files = _track_files(pack, root, skipped)
        roles = {f["role"] for f in files}
        longest = max((f["seconds"] for f in files), default=0)
        if not {"drums", "melody"} <= roles or longest < MIN_SECONDS:
            skipped.append(f"{pack.id}: roles {sorted(roles)}, {longest}s")
            continue
        url = LICENCE_URLS[pack.licence_id]
        tracks.append({"id": pack.id, "title": pack.title, "author": pack.author, "licence_id": pack.licence_id, "licence_url": url,
                       "source_page": pack.page, "genre": pack.genre, "kind": "real-multitrack", "has_vocals": "vocals" in roles,
                       "split": LS.split_of(pack.id), "files": files,
                       "attribution": f"\"{pack.title}\" by {pack.author}, {pack.licence_id} ({url}), {pack.page}"})
    return {"note": "Reference mix = sum of the stems. Audio is not in Git. See docs/stems/LICENCE-SAFE-SET.md.", "tracks": tracks}, skipped


def check(root: Path) -> int:
    """Number of indexed files that are missing or whose sha256 differs."""
    bad = 0
    for t in LS.load_index():
        for f in t["files"]:
            if not (root / f["path"]).exists() or _sha256(root / f["path"]) != f["sha256"]:
                print("MISMATCH", t["id"], f["path"])
                bad += 1
    print("sha256 check:", "all files match" if not bad else f"{bad} problems")
    return 1 if bad else 0


def notice_text() -> str:
    """The attribution CC BY asks for, one line per track, generated from the index so it cannot drift from it."""
    header = ["# Licence-safe test music: attributions", "",
              "Generated by `python tools/qa/stembench/licence_safe_build.py notice` from `tools/qa/stembench/licence_safe_index.json`.",
              "The audio is **not** in this repository (DJAI-037). It is used only to test and calibrate the stem judge and to compare",
              "stem recipes (docs/stems/LICENCE-SAFE-SET.md). Each work is used under its own licence; no endorsement by the",
              "authors is implied. Stems were summed, windowed and resampled for measurement; no stem is redistributed.", "",
              "CC BY 3.0: https://creativecommons.org/licenses/by/3.0/ . CC BY 4.0: https://creativecommons.org/licenses/by/4.0/ .",
              "CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/ (attribution is not required; it is given anyway).", ""]
    return "\n".join(header + [f"- `{t['id']}`: {t['attribution']}" for t in LS.load_index()]) + "\n"


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "notice":
        NOTICE.parent.mkdir(parents=True, exist_ok=True)
        NOTICE.write_text(notice_text(), encoding="utf-8")
    elif command == "build":
        doc, skipped = build(LS.root_dir(sys.argv[2]))
        LS.INDEX.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{len(doc['tracks'])} tracks; left out: {skipped}")
    elif command == "check":
        sys.exit(check(LS.root_dir(sys.argv[2])))
    else:
        raise SystemExit("usage: licence_safe_build.py build|check ROOT, or notice")
