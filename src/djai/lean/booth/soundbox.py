"""The DJ's small box of single drum hits (DJAI-632): for a soft beat under a song without drums. Two strengths of each,
every file named, pinned and hashed; no library, and no audio in Git.

    python -m djai.lean.booth.soundbox fetch BOX                     # downloads, checks the hashes, measures
    python -m djai.lean.booth.soundbox list BOX                      # what stands beside each sound
    python -m djai.lean.booth.soundbox put BOX SONGS_DIR NAME SOUND ...   # a bank folder of them, through ``bank``

The licences and where they were read: docs/SOUND-SOURCES-20261228.md. Nobody has listened to any of them: "soft" and
"hard" are the makers' own strength layers, "dum" and "tek" were told apart by measure (where the weight lies).
"""
from __future__ import annotations

import hashlib
import json
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

from .. import audio_io, sounds as library
from ..loudness import k_weight

NAME = "box.json"
RATE = 44100
_STRUCK = "Idiophones/Struck Idiophones/"
_DARBUKA = "Membranophones/Struck Membranophones/Darbuka/"
_SWIRLY = "Samples/"
SOUNDS: tuple[tuple[str, str, str, str], ...] = (      # name, source, file in it, what it is
    ("kick_soft", "karoryfer-swirly-drums", _SWIRLY + "marching_kick/marching_kick_vl8_rr1_beater.wav",
     "A softly played kick drum with the beater's click."),
    ("kick_hard", "karoryfer-swirly-drums", _SWIRLY + "marching_kick/marching_kick_vl22_rr1_beater.wav",
     "A firmly played kick drum with the beater's click."),
    ("snare_soft", "karoryfer-swirly-drums", _SWIRLY + "snare_main/snare_hit_vl5_rr1_top.wav", "A soft snare drum hit."),
    ("snare_hard", "karoryfer-swirly-drums", _SWIRLY + "snare_main/snare_hit_vl12_rr1_top.wav", "A firm snare drum hit."),
    ("rim_soft", "karoryfer-gogodze-phu-vol-ii", "Samples/oh_mic/ss_vl2_rr1.wav", "A soft side-stick click on the snare's rim."),
    ("rim_hard", "karoryfer-gogodze-phu-vol-ii", "Samples/oh_mic/ss_vl4_rr1.wav", "A firm side-stick click on the snare's rim."),
    ("hat_closed_soft", "karoryfer-swirly-drums", _SWIRLY + "hat_closed/hh_closed_vl5_rr1.wav", "A soft closed hi-hat."),
    ("hat_closed_hard", "karoryfer-swirly-drums", _SWIRLY + "hat_closed/hh_closed_vl12_rr1.wav", "A firm closed hi-hat."),
    ("hat_open_soft", "karoryfer-swirly-drums", _SWIRLY + "hat_open/hh_open_vl6_rr1.wav", "A soft open hi-hat."),
    ("hat_open_hard", "karoryfer-swirly-drums", _SWIRLY + "hat_open/hh_open_vl14_rr1.wav", "A firm open hi-hat."),
    ("clap_soft", "vcsl", _STRUCK + "Claps/SoloClap_vl1.wav", "One person's soft hand clap."),
    ("clap_hard", "vcsl", _STRUCK + "Claps/SoloClap_vl3.wav", "One person's firm hand clap."),
    ("shaker_short", "vcsl", _STRUCK + "Shaker - Legacy/shake1.wav", "One short shake of a shaker."),
    ("shaker_bright", "vcsl", _STRUCK + "Shaker - Legacy/shake2.wav", "One short, brighter shake of a shaker."),
    ("tambourine_soft", "vcsl", _STRUCK + "Tambourine 1/Tamb1_Hit_v1_rr1_Mid.wav", "A soft tambourine hit."),
    ("tambourine_hard", "vcsl", _STRUCK + "Tambourine 1/Tamb1_Hit_v2_rr1_Mid.wav", "A firm tambourine hit."),
    ("dum_soft", "vcsl", _DARBUKA + "Darbuka_1_hit_vl1_rr1.wav", "A soft low darbuka stroke (dum)."),
    ("dum_hard", "vcsl", _DARBUKA + "Darbuka_1_hit_vl2_rr1.wav", "A firm low darbuka stroke (dum)."),
    ("tek_soft", "vcsl", _DARBUKA + "Darbuka_2_hit_vl1_rr1.wav", "A soft high darbuka stroke (tek)."),
    ("tek_hard", "vcsl", _DARBUKA + "Darbuka_2_hit_vl2_rr1.wav", "A firm high darbuka stroke (tek)."),
)


def url_of(source: str, path: str) -> str:
    """The file at the source's pinned commit (``sounds.SOURCES``)."""
    s = library.SOURCES[source]
    owner_repo = s["repo"].removeprefix("https://github.com/").removesuffix(".git")
    return f"https://raw.githubusercontent.com/{owner_repo}/{s['commit']}/{urllib.parse.quote(path)}"


def _download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def envelope_db(mono: np.ndarray, rate: int) -> np.ndarray:
    """RMS level of every millisecond over the 5 ms from it, dB under the loudest."""
    win, hop = int(0.005 * rate), int(0.001 * rate)
    total = np.concatenate(([0.0], np.cumsum(np.square(np.concatenate((mono, np.zeros(win))), dtype=np.float64))))
    at = np.arange(0, len(mono), hop)
    level = (total[at + win] - total[at]) / win
    return 10 * np.log10(level / max(level.max(), 1e-20) + 1e-12)


def note_of(mono: np.ndarray, rate: int) -> str:
    """``"A2 +12 cents"`` where one note is held, else ``"no pitch"``."""
    import librosa      # deferred: slow to import

    if len(mono) < rate // 4:
        return "no pitch"
    hz, voiced, _ = librosa.pyin(mono.astype(np.float32), fmin=40.0, fmax=2000.0, sr=rate, frame_length=4096)
    got = hz[voiced & np.isfinite(hz)]
    if len(got) < 3 or voiced.mean() < 0.7:
        return "no pitch"
    midi = 69 + 12 * np.log2(got / 440.0)
    if np.subtract(*np.percentile(midi, [75, 25])) > 0.5:
        return "no pitch"
    note = float(np.median(midi))
    name = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")[int(round(note)) % 12]
    return f"{name}{int(round(note)) // 12 - 1} {int(round(100 * (note - round(note)))):+d} cents"


def facts(x: np.ndarray, rate: int) -> dict:
    """What can be measured of one hit ``(frames, channels)``."""
    mono = x.mean(axis=1) if x.ndim == 2 else x
    env = envelope_db(mono, rate)
    top = int(np.argmax(env))
    after = lambda db: int(np.flatnonzero(env[top:] >= db)[-1])          # the last time it is still that loud
    attack = int(np.argmax(env > -30.0))
    spec = np.abs(np.fft.rfft(mono, max(len(mono), 1 << 15))) ** 2
    hz = np.fft.rfftfreq(max(len(mono), 1 << 15), 1 / rate)
    share = lambda a, b: int(round(100 * spec[(hz >= a) & (hz < b)].sum() / max(spec.sum(), 1e-20)))
    low, middle, high = share(0, 120), share(120, 2000), share(2000, rate)
    # momentary loudness as the songs are read: K-weighted, the loudest 400 ms (a shorter hit is padded with silence)
    pad = np.concatenate((mono, np.zeros(int(0.4 * rate))))
    power = np.concatenate(([0.0], np.cumsum(np.square(k_weight(pad.astype(np.float64), rate)))))
    win = int(0.4 * rate)
    loudest = float((power[win:] - power[:-win]).max() / win)
    return {"attack_ms": attack, "loudest_ms": top, "body_ms": after(-12.0), "tail_ms": after(-40.0),
            "lufs": round(-0.691 + 10 * float(np.log10(loudest * 2 + 1e-20)), 1),      # both channels alike
            "under_120_pct": low, "middle_pct": middle, "above_2k_pct": high,
            "phone": "a phone barely plays it" if low > 60 else "a phone plays it", "note": note_of(mono, rate),
            "held": "no, a single hit", "room": "not measured", "noise": "not measured", "listened": "nobody"}


def fetch(box: str | Path, *, download=_download) -> dict:
    """Every sound of the box into ``box`` as 44.1 kHz WAV (silence before and after trimmed, peak -1 dBFS), with
    ``box.json``. A file whose bytes are not the recorded ones is refused."""
    box = Path(box)
    box.mkdir(parents=True, exist_ok=True)
    pinned = json.loads(Path(__file__).with_name("soundbox_files.json").read_text(encoding="utf-8"))
    out = {}
    for name, source, path, what in SOUNDS:
        data = download(url_of(source, path))
        if hashlib.sha256(data).hexdigest() != pinned[name]:
            raise ValueError(f"{name}: the downloaded file is not the one that was recorded")
        raw = box / f"{name}.download"
        raw.write_bytes(data)
        x = audio_io.load(raw, RATE)
        raw.unlink()
        x = x[:, None] if x.ndim == 1 else x
        x = library.normalize_peak(library.trim_silence(x, RATE))
        sf.write(box / f"{name}.wav", x.astype(np.float32), RATE, subtype="PCM_24")
        out[name] = {"what": what, "source": source, "licence": library.SOURCES[source]["license"], **facts(x, RATE)}
    _agreed_notes(out)
    (box / NAME).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def _agreed_notes(every: dict) -> None:
    """A note stands only where both strengths of the instrument read the same one (within half a semitone); else it was
    a guess and says "no pitch"."""
    pairs: dict[str, list[dict]] = {}
    for name, f in every.items():
        pairs.setdefault(name.rsplit("_", 1)[0], []).append(f)

    def midi(note: str) -> float | None:
        if note == "no pitch":
            return None
        head, cents, _ = note.split()
        names = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
        return names.index(head.rstrip("0123456789-")) + 12 * int(head.lstrip("ABCDEFG#b")) + int(cents) / 100

    for found in pairs.values():
        read_ = [midi(f["note"]) for f in found]
        if len(found) != 2 or None in read_ or abs(read_[0] - read_[1]) > 0.5:
            for f in found:
                f["note"] = "no pitch"


def read(box: str | Path) -> dict:
    return json.loads((Path(box) / NAME).read_text(encoding="utf-8"))


def load(box: str | Path, name: str) -> tuple[np.ndarray, dict]:
    """``((frames, 2) audio, its facts)``. ``attack_ms`` is where the hit is heard: place the file that much early."""
    every = read(box)
    if name not in every:
        raise ValueError(f"no sound {name!r} in the box: {', '.join(every)}")
    x = audio_io.load(Path(box) / f"{name}.wav", RATE)
    x = x[:, None] if x.ndim == 1 else x
    return np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x, every[name]


def text(every: dict) -> str:
    head = ("SOUND BOX (single drum hits, all peaking at the same level, so soft and hard differ in tone: set the level "
            "yourself; measured, nobody has listened; room and noise not measured). name | what | note | "
            "ms to attack, to loudest | ms body, tail | LUFS (loudest 400 ms) | % under 120 Hz, middle, over 2 kHz")
    return "\n".join([head] + [
        f"  {n} | {f['what']} | {f['note']} | {f['attack_ms']}, {f['loudest_ms']} | {f['body_ms']}, {f['tail_ms']} | "
        f"{f['lufs']} | {f['under_120_pct']}, {f['middle_pct']}, {f['above_2k_pct']}"
        + (", a phone barely plays it" if f["under_120_pct"] > 60 else "") for n, f in every.items()])


def put(box: str | Path, songs_dir: str | Path, no: str, names: list[str], *, bpm: float = 120.0) -> Path:
    """A bank folder of these sounds, the first on bar 1, the next on the next free bar line."""
    from . import bank      # deferred: the bank pulls the engine's deck code

    return bank.bank(songs_dir, no, [(n, load(box, n)[0]) for n in names], bpm=bpm, part="drums")


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.soundbox")
    sub = ap.add_subparsers(dest="do", required=True)
    for name in ("fetch", "list", "put"):
        sub.add_parser(name).add_argument("box")
    sub.choices["put"].add_argument("songs")
    sub.choices["put"].add_argument("name")
    sub.choices["put"].add_argument("sounds", nargs="+")
    a = ap.parse_args(argv)
    try:
        if a.do == "put":
            out = f"bank written: {put(a.box, a.songs, a.name, a.sounds)}"
        else:
            out = text(fetch(a.box) if a.do == "fetch" else read(a.box))
    except ValueError as exc:
        ap.error(str(exc))
    sys.stdout.write(out + "\n")


if __name__ == "__main__":
    main()
