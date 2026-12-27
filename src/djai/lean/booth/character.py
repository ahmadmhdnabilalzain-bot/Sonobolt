"""What a DJ plans a set by, for every song folder (DJAI-577): energy, brightness, genre, singing, groove, instruments and
which songs sound alike. Read from the song's own audio: no list of known songs, no title, nothing typed by a person.

    python -m djai.lean.booth.character SONGS_DIR              # writes character.json per folder, prints the lines
    python -m djai.lean.booth.character SONGS_DIR --evidence   # every value with what it rests on and how it was tested

``measure`` writes ``character.json`` once per song (again only when ``mix.npy`` or ``VERSION`` changes); the tagger runs
only there. ``text`` compares the songs and gives the lines for the list.

Each figure carries its method and limits (``METHODS``). ``SHOWN`` names the figures that did better than chance on open
labelled sets (``tools/qa/character_eval.py``, numbers in docs/proof/CHARACTER-20261227.md); the others are not printed.
A value of None is "not sure". No figure here is a probability.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .. import energy, genre, timbre
from . import sections as section_file
from . import sheet, song as deck_song
from .song import BEATS

VERSION = 2
NAME = "character.json"
SHOWN = frozenset({"energy", "kick", "swing"})      # passed on songs or played drum parts; see TESTED
PATTERNS_SHOWN = frozenset({"four_on_floor", "backbeat", "sparse"})   # the others have no labelled audio to test on
TESTED = {
    "energy": "PASSED: rank correlation 0.57 (95 % 0.53-0.60) with listeners' arousal ratings on 1802 song excerpts of 45 s "
              "(DEAM); chance 0. Sections shorter than that are not tested",
    "brightness": "not tested on songs (single notes only: bright above dark in 99 %, chance 50 %)",
    "genre": "test not finished",
    "sung": "test not finished",
    "kick": "PASSED on played drum parts (323, Groove): 4 on the floor right 69 % of 16 called (chance 8 %), backbeat 61 % of "
            "151 (chance 43 %); other pattern names untested, so not shown",
    "swing": "PASSED on the same drum parts, narrowly for straight: swung right 49 % of 37 (chance 26 %), straight 84 % of 94 "
             "(chance 74 %)",
    "instruments": "test not finished",
    "alike": "test not finished",
    "arabic": "not tested (follows the transcription)",
}
CONFIDENCE_MIN = energy.LOOKUP_CONFIDENCE       # energy.py's own, unvalidated: under it the figure is called not sure

GENRE_LABELS = ("Pop music", "Hip hop music", "Rock music", "Heavy metal", "Punk rock", "Rhythm and blues", "Soul music",
                "Reggae", "Country", "Funk", "Folk music", "Middle Eastern music", "Jazz", "Disco", "Classical music",
                "Electronic music", "House music", "Techno", "Dubstep", "Drum and bass", "Electronic dance music",
                "Trance music", "Music of Latin America", "Salsa music", "Flamenco", "Blues", "Music of Africa", "Afrobeat",
                "Music of Asia", "Music of Bollywood")
GENRE_MIN = 0.10                # under this the tagger hardly hears any genre
GENRE_CLOSE = 0.8               # the second this near the first: both are named and neither is sure
INSTRUMENTS = {"guitar": ("Guitar", "Electric guitar", "Acoustic guitar"), "piano": ("Piano", "Electric piano"),
               "organ": ("Organ", "Electronic organ", "Hammond organ"), "synthesizer": ("Synthesizer",),
               "violin": ("Violin, fiddle",), "cello": ("Cello",), "flute": ("Flute",), "saxophone": ("Saxophone",),
               "trumpet": ("Trumpet",), "trombone": ("Trombone",), "clarinet": ("Clarinet",), "accordion": ("Accordion",),
               "banjo": ("Banjo",), "mandolin": ("Mandolin",), "ukulele": ("Ukulele",),
               "mallet percussion": ("Mallet percussion", "Marimba, xylophone", "Vibraphone", "Glockenspiel")}
INSTRUMENT_MIN = 0.10           # an instrument is named when its mean over the windows reaches this
BRIGHT_HZ = (400.0, 6400.0)     # spectral centroid read as 0 and 100, on a log scale (four octaves)
SECTION_MIN_S = 8.0
SUNG_BEATS = 2                  # a bar is sung when this many of its beats have voice
FREE_BARS = 8                   # a voice-free stretch worth naming
SWUNG, STRAIGHT = 0.60, 0.55    # where the offbeat falls in the beat: 0.5 straight, 0.67 triplet swing
OFFBEATS_MIN = 32
KICK_WORDS = {"four_on_floor": "4 on the floor", "backbeat": "backbeat", "dembow": "dembow", "maqsoum": "maqsum",
              "half_time_trap": "half-time trap", "half_time_dubstep": "half-time", "breakbeat_dnb": "breakbeat",
              "breakbeat_dnb_half": "breakbeat", "afro_tresillo": "afro tresillo", "amapiano_log": "amapiano",
              "sparse": "hardly any drums"}

METHODS = {
    "energy": "energy.py's ridge regression (flatness, drum onset rate, level range) on the mix alone, 0 to 100, one scale "
              "for every song; fitted to published values of 27 songs; a section is read the same way on its own audio",
    "brightness": "power-weighted spectral centroid of the mix, 400 Hz = 0 and 6400 Hz = 100 on a log scale; this is the "
                  "tone of the recording, not the mood of the song",
    "genre": "PANNs Cnn14 AudioSet genre tags, mean of six 10 s windows; the number is the tagger's score, not a chance; "
             "the tagger knows no dembow, trap, maqsum or khaleeji class",
    "sung": "bars with voice on two beats or more, read on the separated voice part as the sheet does; leftovers of other "
            "instruments in that part count as voice",
    "kick": "drum part folded on a 16-step bar and matched with genre_rules.json's templates; one pattern for the whole song",
    "swing": "median place of the drum onsets between two beats, against the on-beat ones; eighth-note swing only, a swung "
             "sixteenth is not seen",
    "instruments": "PANNs Cnn14 AudioSet tags on the same windows; quiet or short instruments are missed",
    "alike": "cosine of the songs' mean Cnn14 embeddings: alike for the tagger's ear, which was not trained to compare songs",
    "arabic": "share of the heard words written in Arabic script (words.json); it follows the transcription",
}


def energy_of(x: np.ndarray, rate: int, bpm: float | None) -> dict:
    """0 to 100 and the features behind it, from the mix alone (no stems), so it is what was tested."""
    found = energy.estimate(x, None, rate, bpm)
    seen = found["features"]
    return {"energy": round(100 * found["energy"]), "centroid_hz": seen["centroid_hz"],
            "evidence": {"flatness": seen["flatness"], "drum_onsets_per_s": seen["drum_onset_rate"],
                         "level_range_db": seen["st_range_db"], "confidence": found["confidence"],
                         "unlike_the_fitted_songs": found["out_of_range"]}}


def brightness(centroid_hz: float) -> int:
    lo, hi = np.log2(BRIGHT_HZ)
    return int(round(100 * np.clip((np.log2(max(centroid_hz, 1.0)) - lo) / (hi - lo), 0.0, 1.0)))


def genre_call(tags: dict[str, float]) -> dict:
    """The strongest genre tags: one when clear, two when close, none when the tagger hardly hears one."""
    ranked = sorted(((tags.get(name, 0.0), name) for name in GENRE_LABELS), reverse=True)
    (top, first), (second, other) = ranked[0], ranked[1]
    if top < GENRE_MIN:
        return {"names": [], "score": round(top, 2), "sure": False}
    close = second >= GENRE_CLOSE * top
    return {"names": [first, other] if close else [first], "score": round(top, 2), "sure": not close}


def instruments_of(tags: dict[str, float]) -> list[str]:
    scores = {name: max(tags.get(label, 0.0) for label in labels) for name, labels in INSTRUMENTS.items()}
    return sorted((n for n, v in scores.items() if v >= INSTRUMENT_MIN), key=lambda n: -scores[n])[:4]


def singing(sung: list[str]) -> dict:
    """Share of sung bars and the voice-free stretches, ``[first bar, last bar]`` counted from 1, from the sheet's rows."""
    bars = [row.count("x") >= SUNG_BEATS for row in sung]
    free, start = [], None
    for k, voiced in enumerate([*bars, True]):
        if not voiced and start is None:
            start = k
        elif voiced and start is not None:
            if k - start >= FREE_BARS:
                free.append([start + 1, k])
            start = None
    return {"share": round(100 * sum(bars) / len(bars)) if bars else None, "free": free}


def swing_of(drums: np.ndarray, rate: int, bpm: float, beat0_s: float) -> dict:
    """``{"feel": "straight"|"swung"|None, "offbeat": median place in the beat, "n"}``."""
    from scipy.signal import find_peaks      # deferred: scipy is heavy

    y = genre.resample(genre.to_mono(drums), rate, genre.RATE)
    lanes = genre.onset_lanes(y)
    env = lanes["mid"] + lanes["high"]
    hop_s = genre.HOP / genre.RATE
    peaks, _ = find_peaks(env, height=0.25 * float(np.percentile(env, 99.5)), distance=max(1, int(0.05 / hop_s)))
    place = ((peaks * hop_s - beat0_s) * bpm / 60.0) % 1.0
    near = (place + 0.5) % 1.0 - 0.5                      # signed distance to the nearest beat
    on = near[np.abs(near) < 0.2]
    if len(on) < OFFBEATS_MIN:
        return {"feel": None, "offbeat": None, "n": 0}
    place = (place - float(np.median(on))) % 1.0          # against the song's own on-beat hits: peaks lead the grid
    off = place[(place > 0.38) & (place < 0.80)]
    if len(off) < OFFBEATS_MIN:
        return {"feel": None, "offbeat": None, "n": int(len(off))}
    median = float(np.median(off))
    feel = "swung" if median >= SWUNG else "straight" if median <= STRAIGHT else None
    return {"feel": feel, "offbeat": round(median, 3), "n": int(len(off))}


def groove_of(drums: np.ndarray, rate: int, bpm: float, beat0_s: float) -> dict:
    """Kick pattern and swing from the drum part and the grid."""
    bar_s = BEATS * 60.0 / bpm
    downbeats = np.arange(beat0_s, len(drums) / rate + 1e-9, bar_s)
    features = genre.rhythm_features(drums, rate, downbeats)
    features["bpm"] = bpm
    found = genre.match_rhythm(features)
    return {"pattern": None if found["pattern"] == "unclear" else found["pattern"], "match": found["score"],
            **{f"swing_{k}": v for k, v in swing_of(drums, rate, bpm, beat0_s).items()}}


def arabic_share(words: list[dict] | None) -> int | None:
    if not words:
        return None
    hits = sum(any("\u0600" <= c <= "\u06ff" for c in w["word"]) for w in words)
    return round(100 * hits / len(words))


def heard(x: np.ndarray, rate: int) -> dict | None:
    """Genre, instruments and embedding from the tagger, or None where it is not installed."""
    if not genre.tagger_available():
        return None
    windows, embeddings = genre.tag_windows(x, rate)
    tags = genre._named(np.mean(windows, axis=0), floor=0.0)
    return {"genre": genre_call(tags), "instruments": instruments_of(tags), "embedding": timbre.mean_embedding(embeddings)}


def _sung_rows(folder: Path, song: deck_song.DeckSong) -> list[str]:
    path = folder / "sheet.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))["sung"]
    return sheet.measure(song)["sung"]


def measure(folder: str | Path) -> dict:
    """The song's ``character.json``, read from the folder when it is current."""
    folder = Path(folder)
    stat = (folder / "mix.npy").stat()
    stamp = [VERSION, stat.st_mtime_ns, stat.st_size]
    path = folder / NAME
    if path.is_file():
        kept = json.loads(path.read_text(encoding="utf-8"))
        if kept.get("stamp") == stamp and (kept.get("tagged") or not genre.tagger_available()):
            return kept
    song = deck_song.load(folder)
    mix = song.read("mix", 0, len(song.audio["mix"]))
    whole = energy_of(mix, song.rate, song.bpm)
    parts = []
    for s in (section_file.read(folder) or {}).get("sections", []):
        a, b = (int(round(song.at(1 + s[k]))) for k in ("start_bar", "end_bar"))
        a, b = max(a, 0), min(b, len(mix))
        got = energy_of(mix[a:b], song.rate, song.bpm) if b - a >= SECTION_MIN_S * song.rate else {}
        parts.append({"label": s["label"], "start_bar": s["start_bar"] + 1, "end_bar": s["end_bar"],
                      "energy": got.get("energy"), "evidence": got.get("evidence")})
    drums = song.read("drums", 0, len(mix))
    tagger = heard(mix, song.rate)
    rows = _sung_rows(folder, song)
    words = section_file.words_of(folder)
    out = {"stamp": stamp, "no": song.no, "energy": whole["energy"], "brightness": brightness(whole["centroid_hz"]),
           "energy_evidence": whole["evidence"], "centroid_hz": whole["centroid_hz"], "sung_rows": rows, "words": len(words or []),
           "sections": parts, "sung": singing(rows),
           "groove": groove_of(drums, song.rate, song.bpm, song.beat0 / song.rate),
           "arabic": arabic_share(words), "tagged": tagger is not None,
           **(tagger or {}), "methods": METHODS}
    try:
        path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    except OSError:             # a folder that cannot be written is measured again next time
        pass
    return out


def alike(records: list[dict], n: int = 5) -> dict[str, tuple[list[str], list[str]]]:
    """Per song number the ``n`` most and ``n`` least alike others; with few songs the two lists never overlap."""
    out = {}
    for one in records:
        scored = [(timbre.cosine(one.get("embedding"), two.get("embedding")), two["no"]) for two in records if two is not one]
        ranked = [no for c, no in sorted(((c, no) for c, no in scored if c is not None), key=lambda t: (-t[0], t[1]))]
        near = min(n, (len(ranked) + 1) // 2)
        far = min(n, len(ranked) - near)
        out[one["no"]] = (ranked[:near], ranked[::-1][:far])
    return out


def _line(r: dict, pair: tuple[list[str], list[str]], shown: frozenset) -> str:
    first, second = [], []
    if "energy" in shown:
        inside = ", ".join(f"{s['label']} {s['start_bar']}: {s['energy']}" for s in r["sections"] if s["energy"] is not None)
        first.append(f"energy (rough) {r['energy']}" + (f" ({inside})" if inside else ""))
    if "brightness" in shown:
        first.append(f"brightness {r['brightness']}")
    if "genre" in shown:
        g = r.get("genre") or {"names": []}
        first.append("genre not sure" + (f" ({' or '.join(g['names'])})" if g["names"] else "") if not g.get("sure")
                     else f"{g['names'][0]} {g['score']}")
    if "arabic" in shown and (r.get("arabic") or 0) >= 50:
        first.append("Arabic words")
    if "sung" in shown and r["sung"]["share"] is not None:
        free = ", ".join(f"{a}-{b}" for a, b in r["sung"]["free"])
        second.append(f"sung {r['sung']['share']} % of bars" + (f", no voice in {free}" if free else ""))
    g = r["groove"]
    if "kick" in shown:
        second.append(KICK_WORDS[g["pattern"]] if g["pattern"] in PATTERNS_SHOWN else "drum pattern not sure")
    if "swing" in shown and g["swing_feel"]:
        second.append(g["swing_feel"])
    if "instruments" in shown and r.get("instruments"):
        second.append(", ".join(r["instruments"]))
    if "alike" in shown and pair[0]:
        second.append(f"like {' '.join(pair[0])}" + (f"; unlike {' '.join(pair[1])}" if pair[1] else ""))
    return f"  {r['no']} | " + " | ".join(first) + ("\n     " + " | ".join(second) if second else "")


def lines(records: list[dict], shown: frozenset = SHOWN) -> str:
    pairs = alike(records)
    scales = [w for k, w in (("energy", "energy (rough) 0-100 (section and its first bar: energy)"),
                             ("brightness", "brightness 0 dark to 100 bright")) if k in shown]
    head = "CHARACTER OF THE SONGS (measured from the audio; estimates" + (": " + ", ".join(scales) if scales else "") + ")"
    return "\n".join([head, *(_line(r, pairs.get(r["no"], ([], [])), shown) for r in records)])


def evidence(r: dict, pair: tuple[list[str], list[str]]) -> str:
    """Every value of one song with what it rests on, "not sure" where it is, whether or not the list shows it."""
    e, g = r["energy_evidence"], r["groove"]
    doubt = "" if e["confidence"] >= CONFIDENCE_MIN and not e["unlike_the_fitted_songs"] else "  NOT SURE"
    out = [f"SONG {r['no']}",
           f"  energy {r['energy']}{doubt} | flatness {e['flatness']}, {e['drum_onsets_per_s']} drum onsets/s, level range "
           f"{e['level_range_db']} dB | confidence {e['confidence']} (energy.py's, unvalidated; at most 0.5 without a drum stem)"
           + (f" | unlike the fitted songs in {', '.join(e['unlike_the_fitted_songs'])}" if e["unlike_the_fitted_songs"] else "")]
    for s in r["sections"]:
        v = s["evidence"]
        out.append(f"    {s['label']} bars {s['start_bar']}-{s['end_bar']}: "
                   + ("too short, not measured" if v is None else
                      f"energy {s['energy']} | {v['drum_onsets_per_s']} drum onsets/s, level range {v['level_range_db']} dB"))
    out.append(f"  brightness {r['brightness']} | spectral centroid {r['centroid_hz']:.0f} Hz")
    found = r.get("genre")
    out.append("  genre not sure: no tagger here" if found is None else
               f"  genre {' or '.join(found['names']) or 'none heard'}{'' if found['sure'] else '  NOT SURE'} | tag score "
               f"{found['score']}")
    share = r["sung"]["share"]
    out.append(f"  sung {share} % of {len(r['sung_rows'])} bars | no voice for {FREE_BARS} bars or more: "
               f"{', '.join(f'{a}-{b}' for a, b in r['sung']['free']) or 'nowhere'} | words heard {r['words']}, "
               f"in Arabic script {'not known' if r['arabic'] is None else str(r['arabic']) + ' %'}")
    out.append("    beats with voice, bar by bar: " + " ".join(r["sung_rows"]))
    name = g["pattern"]
    out.append(f"  drum pattern {name or 'none'}{'' if name in PATTERNS_SHOWN else '  NOT SURE'} | template match {g['match']}")
    out.append(f"  feel {g['swing_feel'] or 'NOT SURE'} | offbeat at {g['swing_offbeat']} of the beat ({g['swing_n']} onsets; "
               "0.5 straight, 0.67 swung)")
    out.append(f"  instruments {', '.join(r.get('instruments') or []) or 'none named  NOT SURE'}")
    out.append(f"  like {' '.join(pair[0]) or 'NOT SURE'} | unlike {' '.join(pair[1]) or 'NOT SURE'}")
    return "\n".join(out)


def report(records: list[dict]) -> str:
    pairs = alike(records)
    head = ["CHARACTER, WITH EVIDENCE. How each figure is made and how far it has been tested:"]
    head += [f"  {k}: {METHODS[k]}. TEST: {TESTED[k]}." for k in METHODS]
    head.append(f"The list shows: {', '.join(sorted(SHOWN))}.")
    return "\n".join(head + [evidence(r, pairs.get(r["no"], ([], []))) for r in records])


def records_of(songs_dir: str | Path) -> list[dict]:
    """One record a song folder, measuring what has no current ``character.json``."""
    folders = sorted(p for p in Path(songs_dir).iterdir() if (p / "song.json").is_file())
    return [measure(p) for p in folders]


def text(songs_dir: str | Path) -> str:
    """The lines for the list."""
    return lines(records_of(songs_dir))


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.character")
    ap.add_argument("songs")
    ap.add_argument("--evidence", action="store_true", help="every value with what it rests on")
    args = ap.parse_args(argv)
    records = records_of(args.songs)
    sys.stdout.write((report(records) if args.evidence else lines(records)) + "\n")


if __name__ == "__main__":
    main()
