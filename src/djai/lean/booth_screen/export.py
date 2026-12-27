"""The screen's data: one dict from a score, its receipt and the song folders."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

from ..booth import score as booth_score
from ..booth import song as deck_song
from ..booth.song import BEATS, PARTS, DeckSong

PEAKS_PER_S = 100
WEB = Path(__file__).with_name("web")
FONTS = ("host-grotesk.woff2", "martian-mono.woff2", "OFL-HostGrotesk.txt", "OFL-MartianMono.txt")


def _used(score: dict) -> set[str]:
    return {x["song"] for key in ("plays", "scratches", "shots") for x in score.get(key, [])}


def peaks(song: DeckSong, part: str) -> list[int]:
    """Largest sample of every 10 ms of one part, 0 to 255 (255 = full scale)."""
    hop = song.rate // PEAKS_PER_S
    x = np.abs(np.asarray(song.audio[part], np.float32)).max(axis=1) * song.scale
    x = np.pad(x, (0, -len(x) % hop)).reshape(-1, hop).max(axis=1)
    return np.rint(np.clip(x, 0, 1) * 255).astype(int).tolist()


def decks(plays: list[dict]) -> list[int]:
    """A deck (0 to 3, more if five plays overlap) for every play, in the order given. A play that follows another of
    its song stays on that deck when it is free, as a DJ would."""
    ends: list[float] = []
    songs: list[str] = []
    out = [0] * len(plays)
    for i in sorted(range(len(plays)), key=lambda i: plays[i]["at"]):
        p = plays[i]
        free = [d for d, end in enumerate(ends) if end <= p["at"] + 1e-6]
        same = [d for d in free if songs[d] == p["song"]]
        d = same[0] if same else (free[0] if free and (len(ends) >= 2 or ends[free[0]] < p["at"] - 1e-6) else len(ends))
        if d == len(ends):
            ends.append(0.0)
            songs.append("")
        ends[d], songs[d], out[i] = p["at"] + p["bars"], p["song"], d
    return out


def _scratches(score: dict, receipt: dict, songs: dict[str, DeckSong], tempo) -> list[dict]:
    out = []
    for r in receipt.get("scratches", []):
        k = r["scratch"] - 1
        if r.get("refused") or not r.get("did"):
            continue
        asked, did = score["scratches"][k], r["did"]
        song = songs[asked["song"]]
        start = booth_score.frame(tempo, float(asked["at"])) / tempo.rate
        # the engine plays the whole phrase at the tempo of its first bar
        beat = (booth_score.frame(tempo, float(asked["at"]) + 1) / tempo.rate - start) / BEATS
        common = {"start": start, "end": start + float(did.get("beats", asked["spec"].get("beats", 0))) * beat,
                  "song": asked["song"], "part": asked["part"], "cue": song.at(float(asked["cue_bar"])) / song.rate}
        if "moves" in did:
            common["moves"] = [{"start": start + (m["at"] - 1) * beat, "length": m["beats"] * beat,
                                "from": m["from_ms"] / 1000, "to": m["to_ms"] / 1000, "shape": m["shape"]}
                               for m in did["moves"]]
            common["fader"] = [[start + (a - 1) * beat, start + (b - 1) * beat] for a, b in did["fader"]]
        else:                                          # a named pattern: its moves are not in the receipt
            common.update(pattern=did["pattern"], moves=None, fader=None)
        out.append(common)
    return out


def _shots(score: dict, songs: dict[str, DeckSong], tempo) -> list[dict]:
    out = []
    for h in score.get("shots", []):
        length = float(h["beats"]) * 60.0 / songs[h["song"]].bpm
        for at in h["at"]:
            start = booth_score.frame(tempo, float(at)) / tempo.rate
            out.append({"start": start, "end": start + length, "song": h["song"], "part": h["part"]})
    return out


def data(score: dict, receipt: dict, songs: dict[str, DeckSong]) -> dict:
    if receipt.get("refused"):
        raise ValueError("the receipt says this score was refused: there is no mix to show")
    rate = next(iter(songs.values())).rate
    tempo = booth_score.tempo_map(score, rate)
    bars = float(score["bars"])
    beats = np.arange(int(np.ceil(bars)) * BEATS + 1)
    plays = score.get("plays", [])
    used = sorted(_used(score))
    deck = decks(plays)
    return {
        "bars": bars,
        "beats": np.round(np.asarray(tempo.beat_to_seconds(beats), float), 5).tolist(),
        "songs": {no: {"bpm": songs[no].bpm, "beat0": songs[no].beat0 / rate, "bars": songs[no].bars,
                       "peaks": {word: peaks(songs[no], stem) for word, stem in PARTS.items()}} for no in used},
        "plays": [{**{k: v for k, v in p.items() if k != "why"}, "deck": d} for p, d in zip(plays, deck)],
        "decks": max([4, *[d + 1 for d in deck]]),
        "scratches": _scratches(score, receipt, songs, tempo),
        "shots": _shots(score, songs, tempo),
        "master": score.get("master") or {},
        "peaksPerSecond": PEAKS_PER_S,
        "version": receipt.get("version"),
    }


def write(score_file: str | Path, songs_dir: str | Path, run_dir: str | Path, fonts: Path | None = None) -> Path:
    """``run_dir`` holds ``mix.wav`` and ``receipt.json`` (``booth.run``); returns ``run_dir / "screen"``."""
    run_dir, songs_dir = Path(run_dir), Path(songs_dir)
    score = json.loads(Path(score_file).read_text(encoding="utf-8"))
    receipt = json.loads((run_dir / "receipt.json").read_text(encoding="utf-8"))
    songs = {no: deck_song.load(songs_dir / no) for no in sorted(_used(score))}
    screen = data(score, receipt, songs)
    out = run_dir / "screen"
    out.mkdir(parents=True, exist_ok=True)
    for f in WEB.iterdir():
        shutil.copyfile(f, out / f.name)
    for name in FONTS:                  # our site's OFL fonts when run from the repository; system fonts otherwise
        source = (fonts or Path(__file__).parents[4] / "site-v3" / "assets" / "fonts") / name
        if source.is_file():
            shutil.copyfile(source, out / name)
    shutil.copyfile(run_dir / "mix.wav", out / "mix.wav")
    (out / "data.json").write_text(json.dumps(screen, separators=(",", ":")), encoding="utf-8")
    return out
