"""The screen's data: one dict from a score, its receipt and the song folders."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE, audio_io
from .. import scratch as scratch_engine
from ..booth import chains, crossfader
from ..booth import heard
from ..booth import library as song_list
from ..booth import notes, sections as section_file, shelf
from ..booth import score as booth_score
from ..booth import song as deck_song
from ..booth import turntable
from ..booth.song import BEATS, CONTROLS, DeckSong

PEAKS_PER_S = 100
CURVE_HZ = 200              # the record's place and the fader during a scratch
ZOOM_HZ = 1000              # the close view of the scratched sound
LEVEL_HZ = 20               # the finished mix's peaks, for the master meter
ROW_PEAKS = 160             # the small overview of every song of the list
READ_S = 20                 # a control is made from two files, this many seconds at a time
WEB = Path(__file__).with_name("web")
FONTS = ("host-grotesk.woff2", "martian-mono.woff2", "OFL-HostGrotesk.txt", "OFL-MartianMono.txt")


def _used(score: dict) -> set[str]:
    return {x["song"] for key in ("plays", "scratches", "shots") for x in score.get(key, []) if "song" in x}


def peaks(song: DeckSong, part: str) -> list[int]:
    """Largest sample of every 10 ms of one file or control, 0 to 255 (255 = full scale). A file is read in its own
    numbers (a copy as floats of every part of every song was most of the time an export took); a control (voice, music,
    beat) is made from two files, a stretch at a time."""
    hop = song.rate // PEAKS_PER_S
    if part in CONTROLS:
        frames, step = len(song.audio["mix"]), READ_S * PEAKS_PER_S * hop
        return [v for a in range(0, frames, step) for v in _peaks(song.read(part, a, min(a + step, frames)), hop)]
    x = song.audio[part]
    whole = len(x) - len(x) % hop
    blocks = x[:whole].reshape(whole // hop, -1)
    top = np.maximum(blocks.max(axis=1).astype(np.float32), -blocks.min(axis=1).astype(np.float32)) * song.scale
    tail = [] if whole == len(x) else _peaks(np.asarray(x[whole:], np.float32) * song.scale, hop)
    return np.rint(np.clip(top, 0, 1) * 255).astype(int).tolist() + tail


def _peaks(audio: np.ndarray, hop: int) -> list[int]:
    x = np.abs(audio).max(axis=1)
    x = np.pad(x, (0, -len(x) % hop)).reshape(-1, hop).max(axis=1)
    return np.rint(np.clip(x, 0, 1) * 255).astype(int).tolist()


def _row_wave(folder: Path) -> list[int]:
    """``ROW_PEAKS`` peaks of a song's mix, 0 to 255 of its loudest: enough to see its shape in a row of the list."""
    x = np.load(folder / "mix.npy", mmap_mode="r")
    hop = max(1, len(x) // ROW_PEAKS)
    blocks = x[: len(x) // hop * hop].reshape(len(x) // hop, -1)[:ROW_PEAKS]
    top = np.maximum(blocks.max(axis=1).astype(np.float64), -blocks.min(axis=1).astype(np.float64))
    return np.rint(top / max(top.max(initial=0.0), 1e-9) * 255).astype(int).tolist()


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


def _curves(did: dict, asked: dict, bpm: float, beat: float, rate: int) -> scratch_engine.Curves:
    """The turntable's own curves of the phrase as it was played, for written moves and for a named pattern alike."""
    if "moves" not in did:
        return turntable._pattern(asked["spec"], bpm, rate, [])[0]
    moves = [{"t": (m["at"] - 1) * beat, "T": m["beats"] * beat, "a": m["from_ms"] / 1000, "b": m["to_ms"] / 1000,
              "shape": m["shape"]} for m in did["moves"]]
    fader = [((a - 1) * beat, (b - 1) * beat, level[0] if level else 1.0) for a, b, *level in did["fader"]]
    return turntable._curves(moves, fader, did["beats"] * beat, rate)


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
        beats = float(did.get("beats", asked["spec"].get("beats", 0)))
        c = _curves(did, asked, 60.0 / beat, beat, song.rate)
        step = song.rate // CURVE_HZ
        position, gain = c.position[c.pre::step], c.gain[c.pre::step]
        cue = song.at(float(asked["cue_bar"])) / song.rate
        low, high = min(0.0, float(position.min())) - 0.1, float(position.max()) + 0.25
        a, b = int((cue + low) * song.rate), int((cue + high) * song.rate)
        common = {"start": start, "end": start + beats * beat, "song": asked["song"], "part": asked["part"], "cue": cue,
                  "name": did.get("pattern") or "written moves",
                  "record": np.rint(position * 1000).astype(int).tolist(),       # ms of source from the cue
                  "fader": (gain > 0.5 * min((o[2] for o in did.get("fader", []) if len(o) > 2), default=1.0)).astype(int).tolist(),   # open, part open too
                  "zoom": {"from": low, "peaks": _peaks(song.read(asked["part"], a, b), song.rate // ZOOM_HZ)}}
        out.append(common)
    return out


def _shots(score: dict, songs: dict[str, DeckSong], tempo) -> list[dict]:
    out = []
    for h in score.get("shots", []):
        if "song" not in h:             # a ready sound called by name (``soundshot``): its name, where it is heard
            for at in h.get("at", []):
                start = booth_score.frame(tempo, float(at)) / tempo.rate
                out.append({"start": start, "end": start + 0.5, "song": str(h.get("sound")), "part": "sound"})
            continue
        length = float(h["beats"]) * 60.0 / songs[h["song"]].bpm
        for at in h["at"]:
            start = booth_score.frame(tempo, float(at)) / tempo.rate
            out.append({"start": start, "end": start + length, "song": h["song"], "part": h["part"]})
    return out


def _info(row: dict) -> dict:
    """What a deck's head shows of a song; what the folder does not hold stays None."""
    cues = [{"name": m["name"], "at": m["at"]} for m in row.get("marks") or [] if m["cue"]]
    return {**{k: row.get(k) for k in ("title", "artist", "key", "camelot", "key_weak", "seconds", "energy", "locked", "barCheck")},
            "sections": [{k: s.get(k) for k in ("label", "number", "start_bar", "end_bar")} for s in row.get("sections") or []],
            "cues": cues}


def _energy(noted, measured: dict | None) -> str | None:
    """The energy as it was noted, else the estimate from 0 to 1 (``~`` when weak), else not known."""
    if noted:
        return str(noted)
    if not measured or measured.get("energy") is None:
        return None
    return f"{measured['energy']:.2f}{'~' if (measured.get('confidence') or 0) < heard.WEAK else ''}"


def _short_key(said: str | None) -> str | None:
    """A key or mode in a few words: ``probably a quarter-tone mode, tonic F# (not sure), ...`` is a sentence, not a key."""
    if not said:
        return said
    short = said.removeprefix("probably ").removeprefix("a ").split(":")[0].split(";")[0].split(",")[0]
    return "quarter-tone" if short.startswith("quarter-tone") else short


def _bar_check(found: dict | None) -> dict | None:
    """The grid check of the song as its folder holds it (bars counted from 1); None when it was never checked."""
    if not isinstance(found, dict) or "bars" not in found:
        return None
    return {"off": [b["bar"] for b in found.get("off") or []], "disputed": list(found.get("disputed") or []),
            "notJudged": list(found.get("not_judged") or []), "bars": found["bars"]}


def _kept(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _rows(songs_dir: Path) -> list[dict]:
    """The song list the screen draws, from what the folders already hold. Nothing is measured here: ``library.rows``
    measures metre, rhythm, energy, tune and mode of every song it has not seen, which is what the DJ needs and took the
    export a quarter of a minute a song. What a folder has not measured yet is shown as not known."""
    broken, out = shelf.broken(songs_dir), []
    for folder in sorted(p for p in songs_dir.iterdir() if (p / "song.json").is_file() and p.name not in broken):
        record, measured = _kept(folder / "song.json"), _kept(folder / "sheet.json")
        found = section_file.read(folder) or {"sections": [{**s, "lines": []} for s in record.get("sections") or []]}
        try:
            noted = notes.read(folder)
        except ValueError:
            noted = {}
        key = song_list.key_of(record, measured, _kept(folder / "mode.json").get("mode"))
        about = found.get("song") or {}
        out.append({
            "no": record["no"], "title": noted.get("title") or about.get("title"),
            "artist": noted.get("artist") or about.get("artist"), "bpm": record["bpm"], **key,
            "key": _short_key(key["key"]),
            "seconds": round(len(np.load(folder / "mix.npy", mmap_mode="r")) / SAMPLE_RATE, 1),
            "energy": _energy(noted.get("energy"), _kept(folder / "heard.json").get("energy")),
            "warnings": list(found.get("warnings") or []), "bars": record["bars"], "beat0": record["beat0"] / SAMPLE_RATE,
            "wave": _row_wave(folder), "locked": bool(record.get("locked")),
            "barCheck": _bar_check(record.get("bar_check")),
            "marks": song_list.marks_of(folder, record, SAMPLE_RATE),
            "sections": [{"label": s["label"], "number": s.get("number"), "start_bar": s["start_bar"], "end_bar": s["end_bar"],
                          "certainty": s.get("certainty"), "unmatched": s.get("unmatched", False),
                          "lines": [{"text": x["text"], "at": x["start_s"], "from": x.get("from")} for x in s["lines"]]}
                         for s in found["sections"]]})
    return out


def _moved(play: dict, tempo) -> dict:
    """What the screen needs to follow a record that does not run evenly: "gone" (the song bars passed, along a tempo that
    rises or falls) and "late" ([[mix bar, bars later]] of a ride, a bend or a nudge)."""
    out = {}
    if "_curve" in play:
        n = float(play["bars"])
        out["gone"] = np.round(booth_score.used(play, np.linspace(0.0, n, int(np.ceil(n * 64)) + 1)), 6).tolist()
    points = booth_score.bend_points(play, tempo) if "bend" in play else play.get("ride")
    nudge = float(play.get("nudge_ms") or 0)
    if points or nudge:
        def bar_ms(bar: float) -> float:
            return 1000 * BEATS * (booth_score.frame(tempo, bar + 1 / BEATS) - booth_score.frame(tempo, bar)) / tempo.rate

        out["late"] = [[float(b), round((float(ms) + nudge) / bar_ms(float(b)), 7)]
                       for b, ms in points or [[play["at"], 0.0]]]
    return out


def data(score: dict, receipt: dict, songs: dict[str, DeckSong], rows: list[dict] = (), mix: np.ndarray | None = None,
         rate: int = 44100) -> dict:
    if receipt.get("refused"):
        raise ValueError("the receipt says this score was refused: there is no mix to show")
    rate = next(iter(songs.values())).rate
    tempo = booth_score.tempo_map(score, rate)
    bars = float(score["bars"])
    beats = np.arange(int(np.ceil(bars)) * BEATS + 1)
    lines = score.get("crossfader") or []
    # what was really played (censor, crossfader, tuning) is in the receipt; a receipt without it shows the score as written
    played = (receipt.get("did") or {}).get("plays")
    score = {**score, "plays": played, "crossfader": []} if played else booth_score.own_tempo(crossfader.expand(score))
    plays = score.get("plays", [])
    used = sorted(_used(score))
    listed = {r["no"]: r for r in rows}
    deck = decks(plays)
    return {
        "bars": bars,
        "beats": np.round(np.asarray(tempo.beat_to_seconds(beats), float), 5).tolist(),
        "songs": {no: {"bpm": songs[no].bpm, "beat0": songs[no].beat0 / rate, "bars": songs[no].bars,
                       "peaks": {word: peaks(songs[no], word) for word in CONTROLS},
                       "info": _info(listed.get(no) or {})} for no in used},
        "plays": [{**{k: v for k, v in p.items() if k not in ("why", "_curve")}, **_moved(p, tempo), "deck": d}
                  for p, d in zip(plays, deck)],
        "decks": max([4, *[d + 1 for d in deck]]),
        "scratches": _scratches(score, receipt, songs, tempo),
        "shots": _shots(score, songs, tempo),
        "effects": [{k: e[k] for k in ("at", "beats", "kind")} for e in score.get("effects", [])],
        "crossfader": lines if isinstance(lines, list) else [lines],
        "master": score.get("master") or {},
        "library": list(rows),
        "level": [] if mix is None else _peaks(mix if mix.ndim == 2 else mix[:, None], rate // LEVEL_HZ),
        "peaksPerSecond": PEAKS_PER_S,
        "curveHz": CURVE_HZ, "zoomHz": ZOOM_HZ, "levelHz": LEVEL_HZ,
        "version": receipt.get("version"),
    }


def write(score_file: str | Path, songs_dir: str | Path, run_dir: str | Path, fonts: Path | None = None) -> Path:
    """``run_dir`` holds ``mix.wav`` and ``receipt.json`` (``booth.run``); returns ``run_dir / "screen"``."""
    run_dir, songs_dir = Path(run_dir), Path(songs_dir)
    score = json.loads(Path(score_file).read_text(encoding="utf-8"))
    receipt = json.loads((run_dir / "receipt.json").read_text(encoding="utf-8"))
    score = chains.expand(score, songs_dir)         # chains, drops and rises as the booth played them
    songs = {no: deck_song.load(songs_dir / no) for no in sorted(_used(score))}
    screen = data(score, receipt, songs, _rows(songs_dir), audio_io.load(run_dir / "mix.wav"), SAMPLE_RATE)
    screen["audio"] = "mix.mp3" if (run_dir / "mix.mp3").is_file() else "mix.wav"      # a tenth of the size for a phone
    out = run_dir / "screen"
    out.mkdir(parents=True, exist_ok=True)
    for f in WEB.iterdir():
        shutil.copyfile(f, out / f.name)
    for name in FONTS:                  # our site's OFL fonts when run from the repository; system fonts otherwise
        source = (fonts or Path(__file__).parents[4] / "site-v3" / "assets" / "fonts") / name
        if source.is_file():
            shutil.copyfile(source, out / name)
    shutil.copyfile(run_dir / screen["audio"], out / screen["audio"])
    (out / "data.json").write_text(json.dumps(screen, separators=(",", ":")), encoding="utf-8")
    return out
