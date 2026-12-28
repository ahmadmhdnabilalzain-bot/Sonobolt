"""Faults only a listener judges (``KINDS.md``), planted in real freely licensed songs.

    build: PYTHONPATH=src python -m tools.dj_ear.kinds build --songs DIR_OF_MP3 --seed N --out DIR   (demucs, beat_this)
    ask:   DJAI_LISTENER=qwen PYTHONPATH=src python -m tools.dj_ear.kinds ask --set DIR --cap-usd 1 --out A.json

``build`` writes outside Git: the files, ``truth.json`` and each fault's measured size. ``ask`` sends nothing unless the
listener is switched on; not to be run before the owner agrees (DJAI-562).
"""
from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pyloudnorm
import soundfile as sf
from scipy.signal import butter, istft, sosfiltfilt, stft

RATE = 44100
KINDS = ("muddy", "harsh", "robot_voice", "scrambled_join")
PER_SIDE, PASS_RIGHT = 10, 16
HEARD = ("robot_voice", "scrambled_join")      # muddy and harsh: a free comparison finds them (KINDS.md)
BANDS = {"muddy": (200.0, 500.0), "harsh": (2500.0, 5000.0)}
BOOST_DB, LUFS, BARS, PEAK = 6.0, -16.0, 16, 0.8
QUESTIONS = {"muddy": "Is this recording muddy: a thick, unclear build-up in the low middle?",
             "harsh": "Is this recording harsh: a sharp, tiring edge in the upper middle?",
             "robot_voice": "Does the singing voice sound robotic or synthetic, as if its pitch were flattened by a machine?",
             "scrambled_join": "Around the middle two parts are joined. Is the bar right after the join broken up, its beats "
                               "out of order?"}


def boost(x: np.ndarray, band: tuple[float, float], db: float = BOOST_DB) -> np.ndarray:
    """``x`` with ``band`` raised by ``db``."""
    part = sosfiltfilt(butter(2, band, "bandpass", fs=RATE, output="sos"), x, axis=0)
    return x + (10 ** (db / 20) - 1) * part


def robot(voice: np.ndarray) -> np.ndarray:
    """Every short frame rebuilt with zero phase: the words stay, the pitch becomes one machine tone; level kept."""
    out = np.zeros_like(voice)
    for c in range(voice.shape[1]):
        _, _, z = stft(voice[:, c], RATE, nperseg=1024, noverlap=768)
        _, y = istft(np.abs(z), RATE, nperseg=1024, noverlap=768)
        out[:, c] = y[:len(voice)] if len(y) >= len(voice) else np.pad(y, (0, len(voice) - len(y)))
    before, after = np.sqrt(np.mean(voice ** 2)), np.sqrt(np.mean(out ** 2))
    return out * (before / max(after, 1e-9))


def scramble(x: np.ndarray, start: int, bar: int, order=(2, 0, 3, 1)) -> np.ndarray:
    """The bar at frame ``start`` with its beats in ``order``, each with 5 ms fades."""
    beat = bar // 4
    out = x.copy()
    ramp = np.linspace(0, 1, int(0.005 * RATE))[:, None]
    for to, source in enumerate(order):
        part = x[start + source * beat:start + (source + 1) * beat].copy()
        part[:len(ramp)] *= ramp
        part[-len(ramp):] *= ramp[::-1]
        out[start + to * beat:start + (to + 1) * beat] = part
    return out


def level(x: np.ndarray) -> np.ndarray:
    """At one loudness, so that level says nothing; peaks under the booth's -1 dBTP ceiling and 10 ms fades at both
    ends, so that an excerpt's cut is not itself a fault."""
    loud = pyloudnorm.Meter(RATE).integrated_loudness(x)
    x = x * 10 ** ((LUFS - loud) / 20)
    x = x * min(1.0, PEAK / max(float(np.abs(x).max()), 1e-9))
    ramp = np.linspace(0, 1, int(0.010 * RATE))[:, None]
    x[:len(ramp)] *= ramp
    x[-len(ramp):] *= ramp[::-1]
    return x


def band_db(x: np.ndarray, band: tuple[float, float]) -> float:
    """The band's level against the whole, in dB."""
    part = sosfiltfilt(butter(4, band, "bandpass", fs=RATE, output="sos"), x, axis=0)
    return float(10 * np.log10(np.mean(part ** 2) / max(np.mean(x ** 2), 1e-12)))


def separate(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(voice, the rest)`` by htdemucs."""
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "x.wav"
        sf.write(source, x, RATE, subtype="FLOAT")
        subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "--two-stems", "vocals", "--float32", "-o",
                        folder, str(source)], check=True, capture_output=True)
        base = Path(folder) / "htdemucs" / "x"
        return tuple(sf.read(base / f"{n}.wav")[0][:len(x)] for n in ("vocals", "no_vocals"))


def excerpts(songs: list[tuple[np.ndarray, np.ndarray]], count: int, rng: random.Random) -> list[tuple[int, int, int]]:
    """``count`` of ``(song, first downbeat index, bar frames)``, ``BARS`` bars long, no two overlapping, spread over the
    songs; only near silence is refused."""
    options = []
    for n, (audio, down) in enumerate(songs):
        bar = int(round(float(np.median(np.diff(down))) * RATE))
        for first in range(0, len(down) - BARS - 1, BARS):
            a = int(down[first] * RATE)
            part = audio[a:a + BARS * bar]
            if len(part) == BARS * bar and np.sqrt(np.mean(part ** 2)) > 0.02:
                options.append((n, first, bar))
    rng.shuffle(options)
    used: dict[int, int] = {}
    chosen = []
    for option in sorted(options, key=lambda o: rng.random()):
        if len(chosen) < count and used.get(option[0], 0) < count // len(songs) + 2:
            chosen.append(option)
            used[option[0]] = used.get(option[0], 0) + 1
    if len(chosen) < count:
        raise SystemExit(f"only {len(chosen)} excerpts for {count} files")
    return chosen


def build(paths: list[Path], seed: int, out: Path, downbeats_of, load) -> list[dict]:
    rng = random.Random(seed)
    songs = [(load(p), np.asarray(downbeats_of(p), float)) for p in sorted(paths)]
    plan = [(kind, bad) for kind in KINDS for bad in (True, False) for _ in range(PER_SIDE)]
    rng.shuffle(plan)
    picks = excerpts(songs, len(plan), rng)
    (out / "twins").mkdir(parents=True, exist_ok=True)      # each faulty file without its fault: for checks, not ears
    rows = []
    for n, ((kind, bad), (song, first, bar)) in enumerate(zip(plan, picks), 1):
        audio, down = songs[song]
        a = int(down[first] * RATE)
        x = audio[a:a + BARS * bar].astype(np.float64)
        row = {"name": f"K{n:02d}", "kind": kind, "faulty": bad, "song": song, "start": a, "bar_frames": bar}
        if kind in BANDS:
            y, clean = boost(x, BANDS[kind]) if bad else x, x
            row["measured_db"] = round(band_db(y, BANDS[kind]) - band_db(x, BANDS[kind]), 1)
        elif kind == "robot_voice":
            voice, rest = separate(x)
            new = robot(voice) if bad else voice
            y, clean = new + rest, voice + rest
            row["voice_share"] = round(float(np.sqrt(np.mean(voice ** 2) / max(np.mean(x ** 2), 1e-12))), 2)
            row["voice_likeness"] = round(float(np.corrcoef(voice.ravel(), new.ravel())[0, 1]), 2)
        else:                                            # a join in the middle: skip four bars on, as an edit would
            half = BARS // 2 * bar
            later = a + half + 4 * bar
            y = np.concatenate((x[:half], audio[later:later + half].astype(np.float64)))
            if len(y) < BARS * bar:
                y = x.copy()
            clean = y.copy()
            y = scramble(y, half, bar) if bad else y
            part = slice(half, half + bar)
            row["changed"] = round(float(np.mean(np.abs(y[part] - clean[part])) / max(np.mean(np.abs(clean[part])), 1e-9)), 2)
        sf.write(out / f"{row['name']}.wav", level(y), RATE, subtype="PCM_16")
        if bad:
            sf.write(out / "twins" / f"{row['name']}.wav", level(clean), RATE, subtype="PCM_16")
        rows.append(row)
    (out / "truth.json").write_text(json.dumps(rows, indent=1))
    return rows


def read(text: str) -> bool | None:
    try:
        answer = str(json.loads(re.search(r"\{.*\}", text, re.S).group(0))["answer"]).strip().lower()
    except (AttributeError, ValueError, KeyError, TypeError):
        return None
    return {"yes": True, "no": False}.get(answer)


def mark(rows: list[dict], answers: dict[str, bool | None]) -> dict:
    out = {}
    for kind in KINDS:
        part = [r for r in rows if r["kind"] == kind]
        right = sum(answers.get(r["name"]) is r["faulty"] for r in part)
        out[kind] = {"files": len(part), "right": right, "passed": len(part) == 2 * PER_SIDE and right >= PASS_RIGHT}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(prog="dj_ear.kinds")
    parser.add_argument("step", choices=("build", "ask"))
    for name in ("songs", "out", "set"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--cap-usd", type=float, default=0.0)
    args = parser.parse_args()
    if args.step == "build":
        if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
            parser.error("--out must be outside the repository (DJAI-037)")
        from beat_this.inference import File2Beats

        model = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)

        def load(path: Path) -> np.ndarray:
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"],
                                 check=True, capture_output=True).stdout
            return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()

        rows = build(sorted(args.songs.glob("*.mp3")), args.seed, args.out, lambda p: model(str(p))[1], load)
        print(f"{len(rows)} files")
        return
    from djai.lean import listen_api
    from djai.lean.listen_api import qwen

    if args.out.exists():
        parser.error(f"{args.out} exists: each file is heard once")
    rows = [r for r in json.loads((args.set / "truth.json").read_text()) if r["kind"] in HEARD]
    listener, budget, answers = qwen.Qwen(), listen_api.Budget(args.cap_usd), {}
    for row in rows:
        audio, rate = sf.read(args.set / f"{row['name']}.wav", dtype="float32")
        prompt = f'{QUESTIONS[row["kind"]]} Many recordings are fine. JSON only: {{"answer":"yes or no"}}'
        try:
            answers[row["name"]] = read(listen_api.listen(listener, audio.mean(axis=1), rate, prompt, budget).text)
        except listen_api.ListenerOff as exc:
            raise SystemExit(f"stopped after {len(answers)} files: {exc}") from exc
        except listen_api.ListenerFailed:
            answers[row["name"]] = None
        args.out.write_text(json.dumps({"answers": answers, "spent_usd": budget.spent_usd}, indent=1))
    result = mark(rows, answers)
    args.out.write_text(json.dumps({"answers": answers, "spent_usd": budget.spent_usd, "result": result}, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
