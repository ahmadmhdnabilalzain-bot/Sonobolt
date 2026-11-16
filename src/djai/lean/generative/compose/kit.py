"""Recorded one-shots for the composer: a verified CC0 kit that replaces the built-in drum synths when present.

Why. The built-in drums are thin; a recorded kick, hand clap or darbuka sounds like a real instrument. The composer therefore
accepts an optional ``Kit``. Without one (or for a role the kit lacks) it falls back to ``synth.drum_hit``, so nothing breaks
when no audio is installed. The repository holds no audio (DJAI-037); a kit lives in a folder outside Git.

Kit folder. ``kit.json`` plus the WAV files it names (relative paths, no ``..``)::

    {"schema": "djai-compose-kit/1", "name": "...", "created": "2026-11-16",
     "roles": {"kick": [Entry, ...], "kick.boom_bap": [Entry, ...], "snare": [...], "clap": [...], "hat": [...], "ohat": [...],
               "rim": [...], "shaker": [...], "perc_hi": [...], "perc_lo": [...], "tom_hi": [...], "tom_lo": [...],
               "crash": [...], "dum": [...], "tak": [...], "ka": [...]}}
    Entry = {"file": "kick/bd_haus.wav", "sha256": "...", "license": "CC0-1.0", "source": "sonic-pi",
             "source_url": "https://github.com/.../blob/<commit>/<path>", "source_sha256": "<sha of the library file, optional>",
             "name": "bd_haus", "note": ""}

A role named ``role.style`` is used only for that style; ``role`` is the default. The loader REFUSES a kit (``KitError``) when
a file is missing, its SHA-256 differs, its licence is not in ``ALLOWED_LICENSES`` (CC0 / public domain only, DJAI-302: we must
be able to use the sound commercially), its ``source_url`` is not https on ``ALLOWED_HOSTS``, its path leaves the folder, or a
role is unknown. Nothing is partially loaded: a kit is verified as a whole.

Fetching. ``python -m djai.lean.generative.compose.kit fetch OUT`` runs the engine's own sound-library pipeline
(``djai.lean.sounds``: pinned-commit, blobless sparse git checkouts from github.com, licence checks from each pack's evidence),
then ``build`` below picks the curated one-shots, trims them, and writes the kit. Only github.com packs listed in
``sounds.SOURCES`` are used. Freesound needs an API key and a login: it is documented in docs/generative/COMPOSE.md, not scripted.

Limits. The pack is mostly acoustic and Sonic Pi electronic percussion, picked by file name and measured features, not by ear;
nobody has listened to the kit. Licence evidence is whatever ``sounds.SOURCES`` records (README / LICENSE quotes at pinned commits).
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import soundfile as sf

from ... import SAMPLE_RATE
from ...filehash import sha256_file

SCHEMA = "djai-compose-kit/1"
ALLOWED_LICENSES = frozenset({"CC0-1.0", "PUBLIC-DOMAIN", "PDDL-1.0"})
ALLOWED_HOSTS = frozenset({"github.com", "raw.githubusercontent.com", "sfzinstruments.github.io"})
ROLES = ("kick", "snare", "clap", "hat", "ohat", "rim", "shaker", "perc_hi", "perc_lo", "tom_hi", "tom_lo", "crash",
         "dum", "tak", "ka")
MONO_ROLES = frozenset({"kick", "snare", "clap", "dum", "tom_hi", "tom_lo"})   # sit in the centre
MAX_SECONDS = {"kick": 0.7, "snare": 0.6, "clap": 0.45, "hat": 0.25, "ohat": 0.9, "rim": 0.3, "shaker": 0.35, "perc_hi": 0.5,
               "perc_lo": 0.6, "tom_hi": 0.7, "tom_lo": 0.8, "crash": 3.0, "dum": 0.7, "tak": 0.4, "ka": 0.3}
PEAK = 0.9


class KitError(ValueError):
    """The kit is not verified; the message names every problem."""


@dataclass(frozen=True)
class KitEntry:
    role: str
    file: str
    sha256: str
    license: str
    source: str
    source_url: str
    name: str = ""


def _role_base(role: str) -> str:
    return role.split(".", 1)[0]


def _check_entry(root: Path, role: str, e: dict) -> list[str]:
    bad = []
    tag = f"{role}/{e.get('file', '?')}"
    if _role_base(role) not in ROLES:
        bad.append(f"{tag}: unknown role")
    rel = Path(str(e.get("file", "")))
    if not e.get("file") or rel.is_absolute() or ".." in rel.parts:
        return bad + [f"{tag}: path must be relative and inside the kit"]
    if str(e.get("license", "")).upper() not in ALLOWED_LICENSES:
        bad.append(f"{tag}: licence {e.get('license')!r} is not allowed (CC0 or public domain only)")
    u = urlparse(str(e.get("source_url", "")))
    if u.scheme != "https" or u.hostname not in ALLOWED_HOSTS:
        bad.append(f"{tag}: source_url {e.get('source_url')!r} is not https on an allowed host")
    if not re.fullmatch(r"[0-9a-f]{64}", str(e.get("sha256", ""))):
        bad.append(f"{tag}: sha256 missing or malformed")
    p = root / rel
    if not p.is_file():
        bad.append(f"{tag}: file missing")
    elif e.get("sha256") and sha256_file(p) != e["sha256"]:
        bad.append(f"{tag}: SHA-256 differs from the manifest")
    return bad


class Kit:
    """A verified set of one-shots. Build it with ``Kit.load``; never from unchecked files."""

    def __init__(self, root: Path, name: str, roles: dict[str, list[KitEntry]]):
        self.root, self.name, self._roles = root, name, roles
        self._cache: dict[tuple, np.ndarray] = {}

    @classmethod
    def load(cls, folder: str | Path) -> "Kit":
        root = Path(folder).resolve()
        mf = root / "kit.json"
        if not mf.is_file():
            raise KitError(f"{root}: no kit.json")
        try:
            m = json.loads(mf.read_text())
        except json.JSONDecodeError as exc:
            raise KitError(f"kit.json is not valid JSON: {exc}") from exc
        if m.get("schema") != SCHEMA:
            raise KitError(f"unknown kit schema {m.get('schema')!r}")
        problems: list[str] = []
        roles: dict[str, list[KitEntry]] = {}
        for role, entries in (m.get("roles") or {}).items():
            for e in entries:
                problems += _check_entry(root, role, e)
                if not problems:
                    roles.setdefault(role, []).append(KitEntry(role, e["file"], e["sha256"], str(e["license"]), e.get("source", ""),
                                                               e["source_url"], e.get("name", "")))
        if problems:
            raise KitError("kit refused: " + "; ".join(problems))
        if not roles:
            raise KitError("kit has no sounds")
        return cls(root, str(m.get("name", root.name)), roles)

    def roles(self) -> list[str]:
        return sorted(self._roles)

    def _pool(self, role: str, style: str | None) -> list[KitEntry]:
        return (self._roles.get(f"{role}.{style}") if style else None) or self._roles.get(role) or []

    def has(self, role: str, style: str | None = None) -> bool:
        return bool(self._pool(role, style))

    def hit(self, role: str, style: str | None, variant: int, rate: int = SAMPLE_RATE) -> np.ndarray | None:
        """One recorded hit as float64 ``(frames, 2)`` at ``rate``, peak ``PEAK``; ``None`` when the kit lacks the role."""
        pool = self._pool(role, style)
        if not pool:
            return None
        e = pool[variant % len(pool)]
        key = (e.file, rate)
        if key not in self._cache:
            x, sr = sf.read(str(self.root / e.file), dtype="float64", always_2d=True)
            x = np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x[:, :2]
            if _role_base(role) in MONO_ROLES:
                x = np.repeat(x.mean(axis=1, keepdims=True), 2, axis=1)
            if sr != rate:
                from scipy.signal import resample_poly
                from math import gcd
                g = gcd(int(sr), int(rate))
                x = resample_poly(x, rate // g, sr // g, axis=0)
            x = x * (PEAK / max(float(np.abs(x).max()), 1e-9))
            self._cache[key] = x
        return self._cache[key]

    def sounds(self) -> list[dict]:
        """Every entry as plain dicts (for render meta: source and licence of every sound that can be used)."""
        return [{"role": e.role, "file": e.file, "sha256": e.sha256, "license": e.license, "source": e.source,
                 "source_url": e.source_url} for r in sorted(self._roles) for e in self._roles[r]]


# ---- building a kit from the engine's sound library -----------------------------------------------------------------------

# Curated picks: role -> library-file name fragments (matched against the entry path). Chosen from the sound-library manifest by
# name and by measured features (low end for kicks, centroid for hats), not by listening. "role.style" overrides for one style.
PICKS: dict[str, list[str]] = {
    "kick": ["sonic-pi__bd_haus", "sonic-pi__bd_tek", "sonic-pi__bd_klub"],
    "kick.boom_bap": ["sonic-pi__bd_fat", "sonic-pi__drum_heavy_kick", "sonic-pi__bd_sone"],
    "kick.arabic_pop": ["sonic-pi__bd_fat", "sonic-pi__drum_bass_hard", "sonic-pi__bd_pure"],
    "snare": ["sonic-pi__elec_snare", "sonic-pi__sn_generic", "sonic-pi__sn_dub"],
    "snare.boom_bap": ["sonic-pi__drum_snare_hard", "sonic-pi__sn_dolf", "sonic-pi__drum_snare_soft"],
    "clap": ["vcsl__claps_clap_rr1", "vcsl__claps_clap_rr2", "vcsl__claps_clap_rr4", "vcsl__claps_clap_rr6"],
    "hat": ["sonic-pi__hat_hier", "sonic-pi__hat_bdu", "sonic-pi__hat_sci", "sonic-pi__hat_star"],
    "ohat": ["sonic-pi__hat_cats", "sonic-pi__hat_gump", "sonic-pi__hat_noiz"],
    "shaker": ["vcsl__shaker_small_mid_shakerdouble_up_rr1", "vcsl__shaker_small_mid_shakerhighfaster_up_rr1",
               "vcsl__shaker_small_mid_shakerlowfaster_up_rr1"],
    "tom_lo": ["sonic-pi__drum_tom_lo_hard", "sonic-pi__drum_tom_lo_soft"],
    "tom_hi": ["sonic-pi__drum_tom_mid_hard", "sonic-pi__drum_tom_hi_hard"],
    "dum": ["vcsl__darbuka_darbuka_1_hit_vl2_rr1", "vcsl__darbuka_darbuka_1_hit_vl1_rr1"],
    "tak": ["vcsl__darbuka_darbuka_3_hit_vl2_rr1", "vcsl__darbuka_darbuka_2_hit_vl2_rr1", "vcsl__darbuka_darbuka_4_hit_vl2_rr1"],
    "ka": ["vcsl__darbuka_darbuka_5_hit_vl2_rr1", "vcsl__darbuka_darbuka_5_hit_vl1_rr1"],
    "perc_hi": ["vcsl__bongos_bongoh_hit1_v2_rr1_mid", "vcsl__bongos_bongol_hit1_v2_rr1_mid", "vcsl__bongos_bongoh_hit1_v3_rr1_mid"],
    "perc_lo": ["vcsl__conga_conga_hitn_v2_rr1_sum", "vcsl__conga_quinto_hitn_v2_rr1_sum", "vcsl__conga_tumba_hitn_v2_rr1_sum"],
    "crash": ["sonic-pi__drum_cymbal_hard"],
}


def _fade_trim(x: np.ndarray, seconds: float, rate: int) -> np.ndarray:
    n = int(seconds * rate)
    if len(x) <= n:
        return x
    x = x[:n].copy()
    f = min(n, int(0.03 * rate))
    x[-f:] *= np.linspace(1.0, 0.0, f)[:, None]
    return x


def build(lib_root: str | Path, out_dir: str | Path, name: str = "djai-cc0-kit", log=print) -> Path:
    """Write a kit folder from a built ``djai.lean.sounds`` library (CC0 entries only). Returns the kit folder."""
    from ... import sounds as S

    lib = Path(lib_root)
    man = json.loads((lib / "manifest.json").read_text())
    by_name = {e["path"]: e for e in man["entries"]}
    out = Path(out_dir)
    roles: dict[str, list[dict]] = {}
    for role, frags in PICKS.items():
        for frag in frags:
            hits = [p for p in by_name if Path(p).stem.endswith(frag) or Path(p).stem == frag]
            if not hits:
                log(f"  {role}: {frag} not in library, skipped")
                continue
            e = by_name[hits[0]]
            src = S.SOURCES.get(e["source"], {})
            lic = str(e["license"]).upper()
            if lic not in ALLOWED_LICENSES or "repo" not in src:
                log(f"  {role}: {frag} refused (licence {e['license']}, source {e['source']})")
                continue
            x, sr = sf.read(str(lib / e["path"]), dtype="float64", always_2d=True)
            x = _fade_trim(x, MAX_SECONDS[_role_base(role)], sr)
            rel = Path(_role_base(role)) / f"{Path(e['path']).stem}.wav"
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(out / rel), x, sr, subtype="PCM_24")
            base = src["url"].split("/tree/")[0].rstrip("/")
            origin = e.get("origin", "")
            url = f"{base}/blob/{src['commit']}/{origin}" if origin else src["url"]
            roles.setdefault(role, []).append({
                "file": rel.as_posix(), "sha256": sha256_file(out / rel), "license": e["license"], "source": e["source"],
                "source_url": url, "source_sha256": e.get("sha256", ""), "name": Path(e["path"]).stem, "note": e.get("note", "")})
    kit = {"schema": SCHEMA, "name": name, "created": "2026-11-16", "roles": roles}
    (out / "kit.json").write_text(json.dumps(kit, indent=1))
    Kit.load(out)                                   # a kit we write must pass our own loader
    log(f"kit {name}: {sum(len(v) for v in roles.values())} sounds in {len(roles)} roles at {out}")
    return out


PACKS = ["vcsl", "sonic-pi"]            # the packs the curated picks come from (both CC0 on github.com)


def fetch(out: str | Path, work: str | Path | None = None, keep_work: bool = False, log=print) -> Path:
    """Download the CC0 packs from github.com (pinned commits), build the sound library, write the kit. About 0.4 GB of
    temporary space in ``work`` (default ``OUT/_work``), removed afterwards unless ``keep_work``."""
    from ... import sounds as S

    out = Path(out)
    work = Path(work) if work else out / "_work"
    raw, lib = work / "raw", work / "lib"
    S.fetch(raw, only=PACKS, log=log)
    S.build(raw, lib, derive=False, log=log)
    kit = build(lib, out, log=log)
    if not keep_work:
        shutil.rmtree(work, ignore_errors=True)
    return kit


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) >= 2 and a[0] == "fetch":
        fetch(a[1], a[2] if len(a) > 2 else None)
        return 0
    if len(a) == 2 and a[0] == "verify":
        k = Kit.load(a[1])
        print(f"ok: {k.name}, roles {k.roles()}")
        return 0
    print("usage: python -m djai.lean.generative.compose.kit fetch OUT [WORKDIR] | verify KITDIR")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
