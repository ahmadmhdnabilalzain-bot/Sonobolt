"""Our own stem renderer: clean drums, bass and melody stems with known truth, from code and samples we may use.

    python -m djai.lean.stems_own.render OUT --songs 40 --seed 1 [--kit SOUND_LIB_DIR] [--split train]

Dance-music parts are synthetic in real records too, so the sound itself is close to the real thing: saw bass, 808, supersaw,
pluck, pad. Patterns are generated, or read from a MIDI file we may use (Groove MIDI is CC BY). Every part starts on a downbeat
at a fixed tempo, so ``data.py`` can beat-lock them. Output files are dry, flagged so the mix recipe adds a room.

No vocals here: code can't make a believable voice, and nobody has shown that training on one transfers to real songs.
This code makes data, and says nothing about how well a model trained on it does on real music.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import lfilter

from . import SAMPLE_RATE as SR

GM_DRUMS = {35: "kick", 36: "kick", 38: "snare", 40: "snare", 37: "snare", 39: "clap", 42: "hat_closed", 44: "hat_closed",
            22: "hat_closed", 54: "hat_closed", 56: "hat_closed", 26: "hat_open", 46: "hat_open", 41: "tom", 43: "tom", 45: "tom",
            47: "tom", 48: "tom", 50: "tom", 58: "tom", 49: "cymbal_crash", 52: "cymbal_crash", 55: "cymbal_crash",
            57: "cymbal_crash", 51: "cymbal_ride", 53: "cymbal_ride", 59: "cymbal_ride"}
PAN = {"kick": 0.0, "snare": 0.0, "clap": 0.0, "hat_closed": 0.25, "hat_open": 0.25, "tom": -0.3,
       "cymbal_crash": -0.4, "cymbal_ride": 0.4}


def read_midi(path: str | Path) -> list[tuple[float, float, int, int]]:
    """Standard MIDI file to notes (start_s, duration_s, pitch, velocity). Follows the tempo map."""
    b = Path(path).read_bytes()
    if b[:4] != b"MThd" or len(b) < 14:
        raise ValueError(f"{path}: not a MIDI file")
    ntrks, division = struct.unpack(">HH", b[10:14])
    if division & 0x8000:
        raise ValueError(f"{path}: SMPTE time isn't supported")
    pos, events = 8 + struct.unpack(">I", b[4:8])[0], []
    def varlen(at: int) -> tuple[int, int]:
        n = 0
        while True:
            c = b[at]
            at += 1
            n = (n << 7) | (c & 0x7F)
            if c < 0x80:
                return n, at

    for _ in range(ntrks):
        end = pos + 8 + struct.unpack(">I", b[pos + 4:pos + 8])[0]
        pos, tick, status = pos + 8, 0, 0
        while pos < end:
            delta, pos = varlen(pos)
            tick += delta
            head = b[pos]
            if head == 0xFF:                  # meta and sysex leave the channel's running status alone
                kind = b[pos + 1]
                n, pos = varlen(pos + 2)
                if kind == 0x51:
                    events.append((tick, 0, int.from_bytes(b[pos:pos + 3], "big"), 0))
                pos += n
                continue
            if head in (0xF0, 0xF7):
                n, pos = varlen(pos + 1)
                pos += n
                continue
            if head >= 0x80:
                status = head
                pos += 1
            size = 1 if status & 0xF0 in (0xC0, 0xD0) else 2
            if status & 0xF0 in (0x80, 0x90):
                events.append((tick, 1, b[pos], b[pos + 1] if status & 0xF0 == 0x90 else 0))
            pos += size
        pos = end
    notes, on, tempo, last_tick, t = [], {}, 500000, 0, 0.0
    for tick, kind, a, v in sorted(events, key=lambda e: e[:2]):
        t += (tick - last_tick) * tempo / division / 1e6
        last_tick = tick
        if kind == 0:
            tempo = a
        elif v:
            if a in on:                       # struck again before its note-off
                s0, v0 = on[a]
                notes.append((s0, t - s0, a, v0))
            on[a] = (t, v)
        elif a in on:
            s, vel = on.pop(a)
            notes.append((s, t - s, a, vel))
    notes += [(s, 0.1, a, v) for a, (s, v) in on.items()]
    return sorted(notes)


def load_kit(root: str | Path, rng: np.random.Generator, per_class: int = 4) -> tuple[dict, list]:
    """Pick samples per drum class from our sound library, CC0 only, by its own manifest. Classes it lacks come from
    ``synth_kit``, so no hit goes silently missing. Returns (kit, entries used)."""
    root = Path(root)
    entries = [e for e in json.loads((root / "manifest.json").read_text(encoding="utf-8"))["entries"]
               if e.get("license") == "CC0-1.0" and e["category"] in PAN]
    kit, used = {}, []
    for cat in PAN:
        pool = [e for e in entries if e["category"] == cat]
        for e in (rng.permutation(pool)[:per_class] if pool else []):
            x, sr = sf.read(root / e["path"], dtype="float32", always_2d=True)
            if sr == SR:
                kit.setdefault(cat, []).append(x.mean(axis=1))
                used.append(e["path"])
    return {**synth_kit(rng), **kit}, used


def synth_kit(rng: np.random.Generator) -> dict:
    """A kit from code alone, varied per song: for when no library is on hand."""
    def noise_hit(ms, lo):
        m = int(ms * SR / 1000)
        x = np.diff(rng.standard_normal(m + 1)) if lo else rng.standard_normal(m)
        return (x * np.exp(-5 * np.arange(m) / m)).astype(np.float32)

    def kick():
        m, t0, f0 = int(0.35 * SR), rng.uniform(0.02, 0.06), rng.uniform(42, 60)
        t = np.arange(m) / SR
        return (np.sin(2 * np.pi * (f0 * t + (rng.uniform(100, 180)) * t0 * (1 - np.exp(-t / t0))))
                * np.exp(-t / rng.uniform(0.08, 0.2))).astype(np.float32)
    snare_tone = int(0.2 * SR)
    t = np.arange(snare_tone) / SR
    body = (np.sin(2 * np.pi * rng.uniform(170, 240) * t) * np.exp(-t / 0.05)).astype(np.float32)
    return {"kick": [kick()], "snare": [0.6 * body + 0.5 * noise_hit(200, False)], "clap": [noise_hit(180, False)],
            "hat_closed": [noise_hit(45, True)], "hat_open": [noise_hit(300, True)], "cymbal_crash": [noise_hit(1500, True)],
            "cymbal_ride": [noise_hit(700, True)], "tom": [(np.sin(2 * np.pi * rng.uniform(90, 200) * t) * np.exp(-t / 0.09)).astype(np.float32)]}


def render_drums(notes, kit: dict, rng: np.random.Generator, seconds: float) -> np.ndarray:
    """One sample per hit, round-robin by chance, velocity as level, each class at its own place in stereo."""
    out = np.zeros((int(seconds * SR), 2), np.float32)
    for start, _, pitch, vel in notes:
        cat = GM_DRUMS.get(pitch)
        if cat not in kit:
            continue
        x = kit[cat][rng.integers(len(kit[cat]))]
        at = int(start * SR)
        n = min(len(x), len(out) - at)
        if n <= 0:
            continue
        a = (PAN[cat] + 1) * np.pi / 4
        g = (vel / 127) ** 1.5
        out[at:at + n, 0] += g * np.cos(a) * x[:n]
        out[at:at + n, 1] += g * np.sin(a) * x[:n]
    return out


def _saw(f: float, n: int, phase: float = 0.0) -> np.ndarray:
    return 2.0 * ((f * np.arange(n) / SR + phase) % 1.0) - 1.0


def _lowpass(x: np.ndarray, hz: float) -> np.ndarray:
    a = 1.0 - np.exp(-2 * np.pi * hz / SR)
    return lfilter([a], [1.0, a - 1.0], x)


def voice(kind: str, f: float, seconds: float, rng: np.random.Generator) -> np.ndarray:
    """One synthesised note, stereo-free, ending at zero so notes don't click."""
    n = max(int(seconds * SR), 32)
    t = np.arange(n) / SR
    if kind == "sub":          # sine bass
        x = np.sin(2 * np.pi * f * t)
    elif kind == "808":        # pitched drum-like bass, the hard case against kick
        x = np.sin(2 * np.pi * (f * t + 4.0 * 0.03 * f * (1 - np.exp(-t / 0.03)))) * np.exp(-t / max(seconds * 0.6, 0.05))
    elif kind == "sawbass":
        x = _lowpass(_saw(f, n), rng.uniform(300, 1200))
    elif kind == "fmbass":
        x = np.sin(2 * np.pi * f * t + rng.uniform(1, 5) * np.exp(-t / 0.08) * np.sin(2 * np.pi * 2 * f * t))
    elif kind == "supersaw":   # layered detuned saws, the classic EDM lead and stack
        x = sum(_saw(f * 2 ** (d / 1200), n, rng.random()) for d in rng.uniform(-30, 30, 7)) / 3
    elif kind == "pad":
        x = sum(np.sin(2 * np.pi * f * h * t + rng.random() * 6.3) / h for h in (1, 2, 3, 4)) * np.minimum(t / 0.2, 1)
    elif kind == "pluck":      # plucked attacks look percussive: the melody-in-drums case
        x = _saw(f, n) * np.exp(-t / rng.uniform(0.08, 0.3))
    elif kind == "bell":
        x = np.sin(2 * np.pi * f * t + 2 * np.sin(2 * np.pi * 3.5 * f * t) * np.exp(-t / 0.2)) * np.exp(-t / 0.5)
    else:
        raise ValueError(kind)
    return (x * np.minimum(1.0, (n - np.arange(n)) / (0.005 * SR))).astype(np.float32)


SCALE = np.array([0, 2, 3, 5, 7, 8, 10])
PROGRESSIONS = ((0, 5, 3, 6), (0, 3, 4, 3), (5, 3, 0, 4), (0, 6, 5, 4), (0, 0, 3, 4), (3, 4, 0, 5))
GROOVES = {"four": {0: 36, 1: 36, 2: 36, 3: 36}, "two": {0: 36, 1: 38, 2.5: 36, 3: 38}, "break": {0: 36, 0.75: 36, 1: 38, 2.5: 36, 3: 38}}


def random_song(rng: np.random.Generator, kit: dict | None = None, bars: int = 32) -> dict:
    """drums, bass and other on one tempo and key, from the first downbeat, as arrays L, 2 with no room."""
    bpm = float(rng.choice((90.0, 100.0, 110.0, 120.0, 128.0, 140.0, 150.0, 174.0)))
    beat = 60.0 / bpm
    seconds = bars * 4 * beat
    root = float(rng.uniform(38.0, 62.0))
    prog = PROGRESSIONS[rng.integers(len(PROGRESSIONS))]
    groove = GROOVES[str(rng.choice(list(GROOVES)))]
    bass_kind = str(rng.choice(("sub", "808", "sawbass", "fmbass")))
    lead_kind, pad_kind = str(rng.choice(("supersaw", "pluck", "bell"))), str(rng.choice(("pad", "supersaw")))
    notes, bass, other = [], np.zeros(int(seconds * SR), np.float32), np.zeros((int(seconds * SR), 2), np.float32)
    density = rng.choice((1, 2))
    for b in range(bars):
        t0 = b * 4 * beat
        deg = prog[b % len(prog)]
        semis = SCALE[deg % 7]
        for pos, pitch in groove.items():
            notes.append((t0 + pos * beat, 0.1, pitch, int(rng.integers(90, 127))))
        for s in range(16):
            if rng.random() < 0.8:
                notes.append((t0 + s * beat / 4, 0.05, 42, int(rng.integers(50, 100))))
        if b % 4 == 0:
            notes.append((t0, 0.3, 49, 100))
        for k in range(4 * int(density)):       # bass locks to the beat, on purpose: that is what real tracks do
            at = int((t0 + k * beat / int(density)) * SR)
            x = voice(bass_kind, root * 2 ** (semis / 12), beat / int(density), rng)
            n = min(len(x), len(bass) - at)
            bass[at:at + n] += x[:n]
        for s in range(8):                       # melody on the off-beats and the on-beats
            if rng.random() < 0.6:
                f = root * 4 * 2 ** (SCALE[(deg + int(rng.integers(5))) % 7] / 12)
                at = int((t0 + s * beat / 2) * SR)
                x = voice(lead_kind, f, beat, rng)
                n = min(len(x), len(other) - at)
                pan = float(rng.uniform(0.2, 0.8)) * np.pi / 2
                other[at:at + n, 0] += 0.5 * np.cos(pan) * x[:n]
                other[at:at + n, 1] += 0.5 * np.sin(pan) * x[:n]
        x = sum(voice(pad_kind, root * 2 * 2 ** (SCALE[(deg + i) % 7] / 12), 4 * beat, rng) for i in (0, 2, 4)) / 3
        at = int(t0 * SR)
        n = min(len(x), len(other) - at)
        other[at:at + n] += 0.3 * x[:n, None]
    drums = render_drums(notes, kit or synth_kit(rng), rng, seconds)
    return {"bpm": bpm, "bar_frames": int(round(4 * beat * SR)), "drums": drums,
            "bass": np.stack((bass, bass), axis=1), "other": other}


def _item(path: Path, stem: str, group: str, split: str, frames: int, licence: dict, **extra) -> dict:
    return {"path": path.name, "stem": stem, "group": group, "split": split, "frames": frames, "dry": True, **licence, **extra,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def _write(path: Path, x: np.ndarray) -> np.ndarray:
    x = x / (float(np.abs(x).max()) + 1e-9) * 0.9
    sf.write(path, x, SR, subtype="PCM_24")
    return x


def build_pool(out: str | Path, songs: int, seed: int, split: str = "train", kit_root: str | Path | None = None) -> list[dict]:
    """Writes one FLAC per stem per song, and returns manifest entries. Stems of a song share a group, so a song stays in one split."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    items = []
    for i in range(songs):
        rng = np.random.default_rng((seed, zlib.crc32(split.encode()), i))   # a split never repeats another's audio
        kit, used = load_kit(kit_root, rng) if kit_root else (None, [])
        s = random_song(rng, kit)
        for stem in ("drums", "bass", "other"):
            path = out / f"{split}_{seed}_{i:04d}_{stem}.flac"
            x = _write(path, s[stem])
            licence = {"licence": "own-code"}
            if stem == "drums" and used:
                licence = {"licence": "CC0-1.0", "source_url": str(Path(kit_root) / "manifest.json"), "kit_files": used}
            items.append(_item(path, stem, f"render-{split}-{seed}-{i}", split, len(x), licence, bpm=s["bpm"], bar_frames=s["bar_frames"]))
    return items


def build_midi_drums(out: str | Path, midi_files: list, seed: int, split: str, attribution: str, source_url: str,
                     kit_root: str | Path | None = None) -> list[dict]:
    """Human drum performances from MIDI we may use (Groove MIDI is CC BY), through a kit we may use. The entry records the
    MIDI's licence and attribution, and lists the kit samples beside them."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    items = []
    for i, m in enumerate(midi_files):
        rng = np.random.default_rng((seed, zlib.crc32(split.encode()), i))
        notes = read_midi(m)
        if not notes:
            continue
        kit, used = load_kit(kit_root, rng) if kit_root else (synth_kit(rng), [])
        path = out / f"{split}_{seed}_midi{i:04d}_drums.flac"
        x = _write(path, render_drums(notes, kit, rng, notes[-1][0] + 2.0))
        items.append(_item(path, "drums", f"midi-{Path(m).parent.name}", split, len(x),
                           {"licence": "CC-BY-4.0", "source_url": source_url, "attribution": attribution},
                           kit_files=used, midi=Path(m).name))
    return items


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--songs", type=int, required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--split", default="train")
    ap.add_argument("--kit")
    a = ap.parse_args(argv)
    items = build_pool(a.out, a.songs, a.seed, a.split, a.kit)
    Path(a.out, f"manifest_{a.split}_{a.seed}.json").write_text(json.dumps(items, indent=1), encoding="utf-8")
    print(f"{len(items)} files in {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
