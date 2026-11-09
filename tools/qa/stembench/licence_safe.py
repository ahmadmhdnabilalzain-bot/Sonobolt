"""The licence-safe test set for stems scoring, judge calibration and held-out comparisons (DJAI-212).

Only music whose licence allows commercial use (CC0, CC BY) is read. MUSDB18, DSD100, MedleyDB and MoisesDB are
research-only or non-commercial: every tool built on this module refuses them (``refuse_restricted``).

The audio lives outside Git (``$DJAI_LICENCE_SAFE``, default ``DJAI-lean/datasets/licence-safe``). Git holds only
``licence_safe_index.json``: per track the licence, attribution, the files with their sha256, and the role of each
file (drums, bass, vocals, melody). A track's reference mix is the **sum of its stems**: the authors' own masters
do not null against their stems (bus processing, different lengths), so a master is never used.

    python tools/qa/stembench/licence_safe.py build ROOT      # rebuild the index from the downloaded packs
    python tools/qa/stembench/licence_safe.py check ROOT      # verify every file's sha256 against the index
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
INDEX = HERE / "licence_safe_index.json"
DEFAULT_ROOT = Path(r"C:\Users\Opera\Projects\DJAI-lean\datasets\licence-safe")
RATE, ROLES = 44100, ("drums", "bass", "vocals", "melody")
COMMERCIAL_OK = ("CC0-1.0", "CC-BY-3.0", "CC-BY-4.0")
RESTRICTED = ("musdb", "dsd100", "medleydb", "moisesdb", "mixing secrets", "mixingsecrets", "cambridge-mt")
MIN_SECONDS = 30


def refuse_restricted(*things) -> None:
    """Stop on any path or name that points at a research-only or non-commercial set (DJAI-212)."""
    for t in things:
        s = str(t).lower().replace("_", "").replace(" ", "")
        for bad in RESTRICTED:
            if bad.replace(" ", "") in s:
                raise SystemExit(
                    f"refusing '{t}': {bad.upper()} is research-only or non-commercial (DJAI-212). Use the licence-safe set: "
                    f"{INDEX.name}, docs/stems/LICENCE-SAFE-SET.md.")


def root_dir(arg: str | None = None) -> Path:
    r = Path(arg or os.environ.get("DJAI_LICENCE_SAFE") or DEFAULT_ROOT)
    refuse_restricted(r)
    return r


def load_index() -> list[dict]:
    tracks = json.loads(INDEX.read_text(encoding="utf-8"))["tracks"]
    for t in tracks:
        if t["licence_id"] not in COMMERCIAL_OK:
            raise SystemExit(f"{t['id']}: licence {t['licence_id']} does not allow commercial use")
    return tracks


def split_of(track_id: str) -> str:
    """Fixed before any number was computed: a third of the tracks (by the hash of the id) are the test split."""
    return "test" if int(hashlib.sha256(track_id.encode()).hexdigest(), 16) % 3 == 0 else "train"


def _read(path: Path, pan: str | None) -> np.ndarray:
    x, sr = sf.read(str(path), dtype="float32", always_2d=True)
    if x.shape[1] == 1:
        z = np.zeros_like(x)
        x = {"L": np.hstack((x, z)), "R": np.hstack((z, x))}.get(pan, np.hstack((x, x)))
    x = x[:, :2]
    if sr != RATE:
        g = gcd(sr, RATE)
        x = resample_poly(x, RATE // g, sr // g, axis=0).astype(np.float32)
    return x


def read_track(entry: dict, root: Path) -> dict[str, np.ndarray]:
    """The track's stems (only the roles it has), stereo float32 at 44.1 kHz, zero-padded to the longest file."""
    out: dict[str, np.ndarray] = {}
    for f in entry["files"]:
        x = _read(root / f["path"], f.get("pan"))
        cur = out.get(f["role"])
        if cur is None:
            out[f["role"]] = x
        else:
            n = max(len(cur), len(x))
            out[f["role"]] = np.pad(cur, ((0, n - len(cur)), (0, 0))) + np.pad(x, ((0, n - len(x)), (0, 0)))
    n = max(len(v) for v in out.values())
    return {k: np.pad(v, ((0, n - len(v)), (0, 0))).astype(np.float32) for k, v in out.items()}


def windows(stems: dict, seconds: int = 30, step_s: int = 5, count: int = 3) -> list[int]:
    """Up to ``count`` non-overlapping window starts (samples, 5 s grid), best first: the start that maximises the
    quietest present stem's RMS, so every present source plays."""
    w, step = seconds * RATE, step_s * RATE
    n = min(len(v) for v in stems.values())
    cum = {k: np.concatenate(([0.0], np.cumsum(np.sum(v[:n].astype(np.float64) ** 2, axis=1)))) for k, v in stems.items()}
    starts = list(range(0, max(1, n - w + 1), step))
    score = {a: min(cum[k][min(a + w, n)] - cum[k][a] for k in stems) for a in starts}
    chosen: list[int] = []
    for a in sorted(starts, key=lambda a: -score[a]):
        if score[a] > 0 and all(abs(a - b) >= w for b in chosen):
            chosen.append(a)
        if len(chosen) == count:
            break
    return chosen


def clips(entry: dict, root: Path, count: int = 3, seconds: int = 30) -> list[dict]:
    st = read_track(entry, root)
    out = []
    for a in windows(st, seconds, count=count):
        out.append({k: v[a:a + seconds * RATE].copy() for k, v in st.items()})
    return out


# --------------------------------------------------------------------------------------------- index builder
def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def _drum(n: str) -> bool:
    return bool(re.search(r"kick|snare|hat|drum|amen|clap|percuss|cymbal|\btom\b|timpani|castanet|heart ?beat|tambour", n, re.I))


def _bass(n: str) -> bool:
    return bool(re.search(r"bass|808|\bsub\b", n, re.I))


def _arte(n: str) -> str | None:                      # Arteshtorm: instrument names, no vocals in any of the five
    if re.search(r"sfx|gun reload|radio fm|splash noiz|fx ", n, re.I):
        return "melody"
    return "drums" if _drum(n) else "bass" if _bass(n) else "melody"


def _prefix(*pairs):
    def f(n: str) -> str | None:
        for pat, role in pairs:
            if re.search(pat, n, re.I):
                return role
        return "melody"
    return f


# id: (folder under ROOT, role rule over the file name, metadata)
def _packs() -> dict:
    cc4, cc3, cc0 = "CC-BY-4.0", "CC-BY-3.0", "CC0-1.0"
    lic = {cc4: "https://creativecommons.org/licenses/by/4.0/", cc3: "https://creativecommons.org/licenses/by/3.0/",
           cc0: "https://creativecommons.org/publicdomain/zero/1.0/"}
    wain = lambda n: ("drums" if re.search(r"drum", n, re.I) else "bass" if re.search(r"bass", n, re.I) else None if n == "mix.mp3" else "melody")  # noqa: E731
    P = {
        "pick-a-side": ("genre-packs/ia-pick-a-side-snyder/extracted/Pick A Side/stems", _prefix((r"vocals", "vocals"), (r"drums|percussion", "drums"), (r"bass", "bass")),
                        dict(title="Pick A Side", author="Eric Snydr (Vermin Industries LLC)", licence_id=cc4, genre="unstated (band: vocals, drums, bass, guitar, keys, strings)",
                             page="https://archive.org/details/pick-a-side_202604", kind="real-multitrack")),
        "vasas-living-room-floor": ("genre-packs/ia-vasas-living-room-floor", _prefix((r"dm1", "drums"), (r"bass", "bass"), (r"vocals", "vocals")),
                                    dict(title="Living Room Floor", author="Mike Vasas", licence_id=cc3, genre="funk / neo-soul (live-played)",
                                         page="https://archive.org/details/living-room-floor-mike-vasas-full-song-multitrack", kind="real-multitrack")),
        "van-klimen-cabeza-de-platino": ("other-sources/internet-archive/ia-LDQT-STEMS-cabeza-de-platino-128", _prefix((r"BATERIA", "drums"), (r"BAJO", "bass"), (r"VOZ|COROS", "vocals")),
                                         dict(title="Cabeza de Platino (LDQT stems)", author="Van Klimen", licence_id=cc4, genre="Spanish-language pop / electronic",
                                              page="https://archive.org/details/LDQT-STEMS", kind="real-multitrack")),
        "ten-letters-into-the-light": ("other-sources/internet-archive/ia-tenletters-intothelightstems-reality", lambda n: None if n.endswith(".mp3") or "-1.wav" in n else ("drums" if "Drums" in n else "bass" if "Bass" in n else "vocals" if "Vocal" in n else "melody"),
                                       dict(title="Into The Light feat. ESARA (Reality stems)", author="Ten Letters", licence_id=cc0, genre="unstated (band + female vocal, cello, flute, sax)",
                                            page="https://archive.org/details/tenletters-intothelightstems-reality", kind="real-multitrack")),
        "opticalnoise-mirage": ("genre-packs/fs-opticalnoise-mirage", _prefix((r"drums", "drums"), (r"bass", "bass"), (r"vocals", "vocals")),
                                dict(title="Mirage", author="opticalnoisee", licence_id=cc4, genre="electronic (not verified by ear)",
                                     page="https://freesound.org/people/opticalnoisee/sounds/851410/", kind="real-multitrack")),
        "deadrobot-orion": ("genre-packs/fs-drm-orion-144bpm", lambda n: None if "Full-Mix" in n else ("drums" if re.search(r"Kick|Snare|Percussion|Fills", n) else "bass" if "Bass" in n else "vocals" if "Vocals" in n else "melody"),
                            dict(title="Orion (144 BPM kit)", author="deadrobotmusic", licence_id=cc0, genre="EDM / dance (author tags: edm, dance, lofi)",
                                 page="https://freesound.org/people/deadrobotmusic/sounds/623297/", kind="real-multitrack")),
        "deadrobot-web-crawler": ("genre-packs/fs-drm-web-crawler-174bpm", lambda n: None if "Full-Mix" in n else ("drums" if re.search(r"Kick|Snare|Percussion", n) else "bass" if "Bass" in n else "vocals" if "Vocals" in n else "melody"),
                                  dict(title="Web Crawler (174 BPM kit)", author="deadrobotmusic", licence_id=cc0, genre="drum and bass / EDM",
                                       page="https://freesound.org/people/deadrobotmusic/sounds/623187/", kind="real-multitrack")),
        "jcmac-let-me-get-a-drink": ("genre-packs/fs-jcmac-let-me-get-a-drink", lambda n: None if "BAD-CUT" in n else ("drums" if "drums" in n else "bass" if "bass" in n else "vocals" if "vocals" in n else "melody"),
                                     dict(title="Let Me Get a Drink", author="J.C.MAC", licence_id=cc4, genre="hip-hop / pop (not verified by ear)",
                                          page="https://freesound.org/people/J.C.MAC/packs/40534/", kind="real-multitrack")),
        "pascoe-file-bomb": ("genre-packs/ia-pascoe-file-bomb-140bpm", lambda n: ("drums" if re.match(r"0[1-7] ", n) else "bass" if re.match(r"(08|09|10|11) ", n) else "melody"),
                             dict(title="File Bomb (140 BPM)", author="Richard Pascoe", licence_id=cc0, genre="dubstep / reggae (sub bass)",
                                  page="https://archive.org/details/FileBombRemixPackage", kind="real-multitrack")),
    }
    for slug, folder, title, genre, lid, page in (
            ("under-the-over", "ia-wainwright-under-the-over-house-120bpm", "Under The Over", "house", cc0, "https://archive.org/details/StemCombo1"),
            ("hardcore-1", "ia-wainwright-hardcore-1-160bpm", "Hardcore 1", "hardcore (160 BPM)", cc3, "https://archive.org/details/andrewrichardwainwright_hotmail_Mix_201702"),
            ("death-of-ase", "ia-wainwright-death-of-ase-dnb", "Death of Ase (Grieg) drum & bass", "drum and bass", cc3, "https://archive.org/details/andrewrichardwainwright_hotmail_Mix_20160814"),
            ("trance-17", "ia-wainwright-trance-17", "Trance 17", "trance", cc0, "https://archive.org/details/andrewrichardwainwright_hotmail_Mix_20170216"),
            ("zopiclone", "ia-wainwright-zopiclone", "Zopiclone", "electronic", cc0, "https://archive.org/details/Zopiclone"),
            ("sizzle", "ia-wainwright-sizzle", "Sizzle", "electronic", cc0, "https://archive.org/details/andrewrichardwainwright_hotmail_Mix_20160423"),
            ("fdt-y", "ia-wainwright-fdt-y", "FDT Y", "electronic", cc3, "https://archive.org/details/andrewrichardwainwright_hotmail_Mix_20170420")):
        P[f"wainwright-{slug}"] = (f"genre-packs/{folder}", wain, dict(title=title, author="Andrew Richard Wainwright (archive.org uploader account)", licence_id=lid,
                                                                       genre=genre, page=page, kind="real-multitrack"))
    art_pages = {"out-of-control": "OutofControl-Stems", "welcome-to-paradtise": "hq-rock-kit", "dull-jungle": "DullJungleB-Side-Stems",
                 "mirage-or-quantum": "mirageorquantumb-side-stems", "baussea": "BAuSSea-Stems"}
    for slug, folder, title, genre in (
            ("out-of-control", "ia-arteshtorm-out-of-control-163bpm", "Out of Control", "drum and bass / jungle (163 BPM)"),
            ("welcome-to-paradtise", "ia-arteshtorm-welcome-to-paradtise-193bpm", "Welcome to Paradtise", "rock / metal-leaning (193 BPM, distortion guitar)"),
            ("dull-jungle", "ia-arteshtorm-dull-jungle-b-side", "Dull Jungle B-Side", "jungle with distortion guitar and orchestra"),
            ("mirage-or-quantum", "ia-arteshtorm-mirage-or-quantum-b-side", "Mirage or quantum? B-Side", "orchestral / metal chords with 808"),
            ("baussea", "ia-arteshtorm-baussea", "BAuSSea", "EDM")):
        P[f"arteshtorm-{slug}"] = (f"genre-packs/{folder}", _arte, dict(title=title, author="Arteshtorm", licence_id=cc4, genre=genre,
                                                                          page=f"https://archive.org/details/{art_pages[slug]}", kind="real-multitrack"))
    for name, (folder, rule, meta) in P.items():
        meta["licence_url"] = lic[meta["licence_id"]]
    return P


def _albumdb(root: Path) -> dict:
    base = "academic/albumdb/extracted/stems_mixed"
    meta = dict(author="Tom McKenzie, Emmanouil Moliner Juanpere, Alex Wright (AlbumDB)", licence_id="CC-BY-4.0",
                licence_url="https://creativecommons.org/licenses/by/4.0/", genre="indie rock / folk (lead and backing vocals)",
                page="https://zenodo.org/records/19683001", kind="real-multitrack")
    out = {}
    for d in sorted((root / base).iterdir()):
        if d.is_dir() and not d.name.startswith("10 "):         # song 10 has no drums
            out[f"albumdb-{d.name[:2]}-{re.sub('[^a-z0-9]+', '-', d.name[3:].lower()).strip('-')}"] = (f"{base}/{d.name}", None, {**meta, "title": d.name[3:]})
    return out


def _albumdb_role(n: str) -> str:
    return "drums" if re.match(r"(drums|perc)_", n) else "bass" if n.startswith("bass") else "vocals" if n.startswith("vox") else "melody"


def build(root: Path) -> dict:
    refuse_restricted(root)
    tracks, skipped = [], []
    for tid, (folder, rule, meta) in {**_packs(), **_albumdb(root)}.items():
        rule = rule or _albumdb_role
        files, seen = [], set()
        for p in sorted((root / folder).rglob("*")):
            if not p.is_file() or p.suffix.lower() not in (".wav", ".mp3", ".ogg", ".flac"):
                continue
            role = rule(p.name)
            if role is None:
                continue
            h = _sha(p)
            if h in seen:
                skipped.append(f"{tid}: duplicate {p.name}")
                continue
            seen.add(h)
            info = sf.info(str(p))
            pan = "L" if re.search(r"_l\.wav$", p.name) else "R" if re.search(r"_r\.wav$", p.name) else None
            files.append({"path": p.relative_to(root).as_posix(), "role": role, "sha256": h, "seconds": round(info.duration, 1),
                          "channels": info.channels, "codec": p.suffix.lower().lstrip("."), **({"pan": pan} if pan and info.channels == 1 else {})})
        roles = {f["role"] for f in files}
        longest = max((f["seconds"] for f in files), default=0)
        if not {"drums", "melody"} <= roles or longest < MIN_SECONDS:
            skipped.append(f"{tid}: roles {sorted(roles)}, {longest}s")
            continue
        tracks.append({"id": tid, "title": meta["title"], "author": meta["author"], "licence_id": meta["licence_id"],
                       "licence_url": meta["licence_url"], "source_page": meta["page"], "genre": meta["genre"], "kind": meta["kind"],
                       "has_vocals": "vocals" in roles, "split": split_of(tid), "files": files,
                       "attribution": f"\"{meta['title']}\" by {meta['author']}, {meta['licence_id']} ({meta['licence_url']}), {meta['page']}"})
    doc = {"note": "Reference mix = sum of the stems. Audio is not in Git. See docs/stems/LICENCE-SAFE-SET.md.", "tracks": tracks}
    INDEX.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"tracks": len(tracks), "skipped": skipped}


def check(root: Path) -> int:
    bad = 0
    for t in load_index():
        for f in t["files"]:
            if not (root / f["path"]).exists() or _sha(root / f["path"]) != f["sha256"]:
                print("MISMATCH", t["id"], f["path"])
                bad += 1
    print("sha256 check:", "all files match" if not bad else f"{bad} problems")
    return 1 if bad else 0


NOTICE = HERE.parents[2] / "third_party" / "licence-safe-music" / "NOTICE.md"


def notice_text() -> str:
    """The attribution CC BY asks for, one line per track, generated from the index so it cannot drift from it."""
    lines = ["# Licence-safe test music: attributions", "",
             "Generated by `python tools/qa/stembench/licence_safe.py notice` from `tools/qa/stembench/licence_safe_index.json`.",
             "The audio is **not** in this repository (DJAI-037). It is used only to test and calibrate the stem judge and to compare",
             "stem recipes (docs/stems/LICENCE-SAFE-SET.md). Each work is used under its own licence; no endorsement by the",
             "authors is implied. Stems were summed, windowed and resampled for measurement; no stem is redistributed.", "",
             "CC BY 3.0: https://creativecommons.org/licenses/by/3.0/ . CC BY 4.0: https://creativecommons.org/licenses/by/4.0/ .",
             "CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/ (attribution is not required; it is given anyway).", ""]
    lines += [f"- `{t['id']}`: {t['attribution']}" for t in load_index()]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if sys.argv[1] == "notice":
        NOTICE.parent.mkdir(parents=True, exist_ok=True)
        NOTICE.write_text(notice_text(), encoding="utf-8")
        sys.exit(0)
    cmd, r = sys.argv[1], root_dir(sys.argv[2] if len(sys.argv) > 2 else None)
    if cmd == "build":
        res = build(r)
        print(json.dumps(res, indent=1))
    else:
        sys.exit(check(r))
