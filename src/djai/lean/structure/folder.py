"""``structure.json`` for a song folder: sections with bars, the words under each with their times, and how sure each
is (DJAI-569). No hand work.

    python -m djai.lean.structure.folder SONG_DIR... [--title T --artist A | --recording FILE] [--lyrics FILE]

A song folder is what ``booth.deck`` makes: ``song.json`` (bpm, beat0, bars, scale) and mix, drums, bass, vocals,
other as ``.npy``. Every time written is on that audio.

The text comes from ``--lyrics`` or from LRCLIB (title, artist and duration are all that is sent, behind
``DJAI_LYRICS_REF``). It is used only when two models, each on its own, put at least ``GATE_LINES`` of its lines and
``GATE_SHARE`` of them in the same places in this recording: a wrong song is worse than none. Without a text the words
heard are used (when a transcriber is given) and nothing is called sure.

``structure.json`` holds lyric text, so it stays in the song folder; no message or log here does.
"""
from __future__ import annotations

import argparse
import ctypes
import gc
import json
import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from .. import lyrics_agent, lyrics_ref
from ..lyrics_agent import Finding
from . import breaks, dj_names, find, labelled, naming, offset
from .acoustic import RATE, silence_gate
from .borders import Borders, Music, finder, from_music
from .parts import Grid, Line, Part, certainty, on_borders, phrase_phase, rename, sections
from .place import SungLine, Witness, place
from .tokens import tokenize

log = logging.getLogger("djai.lean.structure.folder")     # not __name__: under python -m that is __main__

VERSION = 2
FILE = "structure.json"
GATE_SHARE, GATE_LINES = 0.20, 4       # chosen on the owner's 16 songs, our splitter (docs/lyrics/MEASURED.md)
SONG_SURE_SHARE = 0.5
TRY_TEXTS = 3                          # this many published texts are tried before giving up
UNTEXTED_WORDS = 4                 # fewer words than this outside the text are ad-libs or mishearings
NEAR_LINE_S = 0.5
PHASE_CLEAR = 0.08                     # less change than this at one bar of the phrase: the phase is not used

_SCRIPTS = {"ar": re.compile(r"[\u0600-\u06ff]"), "hi": re.compile(r"[\u0900-\u097f]")}

_NAMES = {"pre_chorus": "prechorus", "post_chorus": "postchorus", "build": "other", "drop": "other",
          "breakdown": "other"}                       # what ``booth.sections`` has no name for

Hear = Callable[[np.ndarray, str], list[Witness]]       # (voice at RATE, all the text) -> witnesses
Transcribe = Callable[[np.ndarray], list[dict]]         # voice at RATE -> words {start, end, word, p}


@dataclass(frozen=True)
class Text:
    """A published text: ``lines`` in order, ``stanza`` of each (None when the source marks none)."""

    lines: tuple[str, ...]
    stanzas: tuple[int | None, ...]
    source: str
    title: str = ""
    artist: str = ""
    album: str = ""


def language_of_text(text: str) -> str | None:
    """The language a text's script already tells: more than half its letters are Arabic or Devanagari."""
    letters = [c for c in text if c.isalpha()]
    for code, script in _SCRIPTS.items():
        if letters and sum(bool(script.match(c)) for c in letters) * 2 > len(letters):
            return code
    return None


def text_of(record: dict, source: str) -> Text | None:
    """A ``lyrics_ref`` record as lines and stanzas; blank lines end a stanza."""
    plain = lyrics_ref.plain_lines(record.get("plainLyrics"))
    synced = lyrics_ref.parse_lrc(record.get("syncedLyrics"))
    rows = plain if any(not r["text"] for r in plain[1:-1]) or not synced else synced
    lines, stanzas, block, gap = [], [], 0, False
    for row in rows:
        if not tokenize(row["text"]):
            gap = bool(lines)
            continue
        block, gap = block + gap, False
        lines.append(row["text"].strip())
        stanzas.append(block)
    if not lines:
        return None
    if block == 0:
        stanzas = [None] * len(lines)
    return Text(tuple(lines), tuple(stanzas), source, record.get("trackName") or "", record.get("artistName") or "",
                record.get("albumName") or "")


def labelled_text(body: str, source: str) -> tuple[list[Text], list[labelled.Block]]:
    """A text with part labels as the reader's text (one stanza a block) and its blocks; ([], []) without labels."""
    blocks = labelled.parse(body)
    lines = tuple(line for block in blocks for line in block.lines)
    if len({block.name for block in blocks}) < 2 or not lines:
        return [], []
    stanzas = tuple(n for n, block in enumerate(blocks) for _ in block.lines)
    return [Text(lines, stanzas, source)], blocks


def lookup(title: str, artist: str, duration_s: float, heard: str = "") -> list[Text]:
    """Published texts that could be this recording's, best first (``find``). The length only ranks them: a remix is
    longer or shorter than the song whose words it sings, and the recording decides afterwards."""
    if not (title.strip() or artist.strip()):
        return []
    out: list[Text] = []
    for record in find.rank(find.search(title, artist), title, artist, duration_s, heard):
        text = text_of(record, "lrclib.net")
        if text and all(text.lines != t.lines for t in out):
            out.append(text)
    return out[:TRY_TEXTS]


def accepted(sung: Sequence[SungLine], text: Text) -> float:
    """Share of the text's lines that both models agree on, or 0 when the text does not pass the gate."""
    sure = {s.line for s in sung if s.certainty == "sure"}
    share = len(sure) / len(text.lines)
    return share if len(sure) >= GATE_LINES and share >= GATE_SHARE else 0.0


def choose(texts: Sequence[Text], voice: np.ndarray, hear: Hear,
           transcribe: Transcribe | None = None) -> tuple[Text | None, list[SungLine], float, int]:
    """The text whose lines are best confirmed, with its sung lines; how many were refused. With one model only (no
    model of the language's own) nothing can be confirmed: the transcribed words then say whether it is this song, and
    every line stays unsure."""
    best: tuple[Text | None, list[SungLine], float] = (None, [], 0.0)
    refused, words = 0, None
    for text in texts:
        witnesses = hear(voice, "\n".join(text.lines))
        sung = place(text.lines, witnesses)
        if len(witnesses) > 1:
            share = accepted(sung, text)
        else:
            words = (transcribe(voice) if transcribe else []) if words is None else words
            gate = lyrics_ref.text_gate([{"text": x} for x in text.lines], words)
            share = gate["dice"] * GATE_SHARE if gate["checked"] and gate["ok"] else 0.0      # never "sure" of a song
        refused += share == 0.0
        if share > best[2]:
            best = (text, sung, share)
    return (*best, refused)


def _words(sung: SungLine, text: str) -> list[dict]:
    written = text.split()
    return [{"w": written[w], "start_s": a, "end_s": b} for w, a, b in sung.words]


def heard_lines(words: Sequence[dict]) -> tuple[list[Line], list[dict]]:
    """Words with no text behind them, cut into lines at pauses; nothing here is better than unsure."""
    from .asr_lines import pseudo_lines_pause      # deferred: pulls the repetition code

    lines, rows = [], []
    for row in pseudo_lines_pause(list(words)) if words else []:
        key = " ".join(tokenize(row["text"]))
        if not key:
            continue
        start, end = float(row["onset"]), float(row["end"])
        lines.append(Line(key, start, end, "unsure"))
        rows.append({"text": row["text"], "start_s": round(start, 2), "end_s": round(end, 2), "certainty": "unsure",
                     "from": "heard", "words": [{"w": w["word"], "start_s": round(float(w["start"]), 2),
                                                 "end_s": round(float(w["end"]), 2)}
                                                for w in words if start - 0.01 <= float(w["start"]) < end]})
    return lines, rows


def untexted(words: Sequence[dict], sung: Sequence[SungLine]) -> tuple[list[Line], list[dict]]:
    """Heard words that no line of the text accounts for (added rap, talk, a film scene), as heard-only lines."""
    spans = [(s.start_s - NEAR_LINE_S, s.end_s + NEAR_LINE_S) for s in sung]
    outside = [w for w in words if not any(a <= float(w["start"]) <= b for a, b in spans)]
    lines, rows = heard_lines(outside)
    keep = [i for i, r in enumerate(rows) if len(r["words"]) >= UNTEXTED_WORDS]
    return [lines[i] for i in keep], [rows[i] for i in keep]


def heard_parts(parts: Sequence[Part], lines: Sequence[Line], music: Music) -> list[naming.Heard]:
    """Each part as ``naming`` weighs it."""
    out = []
    for p in parts:
        a, b = p.start_bar, max(p.end_bar, p.start_bar + 1)
        level, voice = music.level_db[a:b] or (-60.0,), music.voice[a:b] or (0.0,)
        out.append(naming.Heard(tuple(lines[i].key for i in p.lines), p.start_bar, p.end_bar,
                                float(np.median(level)), float(np.mean(voice))))
    return out


def named(parts: list[Part], lines: Sequence[Line], music: Music) -> list[Part]:
    """Names by the chance of each; "sure" only at ``naming.SURE`` with confirmed words, or with no words at all."""
    if not parts or not music.level_db:
        return parts
    out = []
    # how the words come back helps outside Arabic only (on Arabic singing it named a little worse)
    returns = naming.by_return() and language_of_text(" ".join(line.key for line in lines)) != "ar"
    chances = naming.chances(heard_parts(parts, lines, music), returns=returns)
    weighed = breaks.weigh(parts, chances) if breaks.enabled() else chances
    for part, row, before in zip(parts, weighed, chances):
        chance = float(row.max())
        label = naming.KINDS[int(row.argmax())]
        sure = chance >= naming.SURE and (not part.lines or part.certainty == "sure") and np.allclose(row, before)
        grade = "sure" if sure else "likely" if chance >= naming.LIKELY else "unsure"
        out.append(replace(part, label=_NAMES.get(label, label), certainty=grade,
                           why=(*part.why, f"named with chance {chance:.2f}")))
    return out


def capped(part: Part, rows: Sequence[dict]) -> Part:
    """A section is not "sure" where naming it is not: prechorus and bridge rest on thin rules, and on Arabic singing
    the names were right for a third of the sections in the first test, "sure" or not (27 Dec 2026)."""
    arabic = language_of_text(" ".join(rows[i]["text"] for i in part.lines)) == "ar"
    if part.certainty == "sure" and (arabic or part.label in ("prechorus", "bridge")):
        why = "names on Arabic singing are not proven" if arabic else f"a {part.label} is named by a thin rule"
        return replace(part, certainty="likely", why=(*part.why, why))
    return part


def _section(part: Part, number: int, grid: Grid, rows: Sequence[dict]) -> dict:
    label = "chorus" if part.label == "postchorus" else part.label          # booth.sections has no postchorus
    return {"label": label, "number": number, "start_bar": part.start_bar, "end_bar": part.end_bar,
            "start_s": round(grid.at(part.start_bar), 2), "end_s": round(grid.at(part.end_bar), 2),
            "first_word_s": None if part.first_word_s is None else round(part.first_word_s, 2),
            "certainty": part.certainty, "level": {"sure": "high", "likely": "medium", "unsure": "low"}[part.certainty],
            "why": list(part.why), "lines": [rows[i] for i in part.lines]}


def analyse(voice: np.ndarray, grid: Grid, bar_levels_db: Sequence[Sequence[float]], texts: Sequence[Text],
            hear: Hear, transcribe: Transcribe | None = None, finding: Finding | None = None,
            borders: Borders | None = None, namer: dj_names.Namer | None = None,
            published: Sequence[labelled.Block] = ()) -> dict:
    """The record of one recording. ``voice``: the voice part, mono float32 at ``RATE``. ``finding``: what the browsing
    agent reported; its part names are used where the sung words open the same way. ``published``: the labelled blocks
    of the published text, when it has labels: they name the parts wherever their lines are sung."""
    warnings: list[str] = []
    heard: list[dict] | None = None

    def words_once(audio: np.ndarray) -> list[dict]:
        nonlocal heard
        heard = transcribe(audio) if heard is None else heard
        return heard

    text, sung, share, refused = choose(texts, voice, hear, words_once if transcribe else None)
    if refused:
        warnings.append(f"{refused} published text(s) refused: not the words of this recording")
    if text:
        rows = [{"text": text.lines[s.line], "start_s": round(s.start_s, 2), "end_s": round(s.end_s, 2),
                 "certainty": s.certainty, "from": "reference", "stanza": text.stanzas[s.line],
                 "words": _words(s, text.lines[s.line])} for s in sung]
        lines = [Line(" ".join(tokenize(r["text"])), s.start_s, s.end_s, s.certainty, text.stanzas[s.line])
                 for r, s in zip(rows, sung)]
        moved = offset.moved_by(voice, RATE, [r["start_s"] for r in rows if r["certainty"] != "unsure"])
        if moved is not None:
            warnings.append(f"the line times seem to be off by {moved:+.1f} s against the voice: check them")
        if transcribe:
            more, more_rows = untexted(words_once(voice), sung)
            merged = sorted(zip([*lines, *more], [*rows, *more_rows]), key=lambda x: x[0].start_s)
            lines, rows = [x for x, _ in merged], [r for _, r in merged]
        song = {"title": text.title, "artist": text.artist, "album": text.album, "edition": None,
                "certainty": "sure" if share >= SONG_SURE_SHARE else "likely", "sources": [text.source]}
    else:
        song = None
        if transcribe is None:
            warnings.append("no text and no transcriber: no words")
        lines, rows = heard_lines(words_once(voice) if transcribe else [])
        if not lines:
            warnings.append("no singing found")
    phase, clear = phrase_phase(bar_levels_db)
    if clear < PHASE_CLEAR:
        warnings.append("phrase bars not clear in this recording: sections start where the singing does")
    parts = sections(lines, grid, phase if clear >= PHASE_CLEAR else None)
    if borders and lines:
        try:
            music = borders([{"start": w["start_s"], "end": w["end_s"], "word": w["w"]} for r in rows for w in r["words"]])
            spoken = on_borders(lines, grid, music.borders, phase if clear >= PHASE_CLEAR else None)
            if breaks.enabled():
                spoken = breaks.split(spoken, lines, grid, music)
            parts = named(spoken, lines, music)
            if namer and text and parts and language_of_text(" ".join(r["text"] for r in rows)) != "ar":
                parts, his = namer(spoken, parts, lines, grid, heard_parts(parts, lines, music))
                if not his:
                    warnings.append("the DJ did not name the parts: the classifier's names stand")
        except Exception as exc:          # the words' own borders and names stand
            log.warning("music borders failed (%s)", type(exc).__name__)
            warnings.append("borders from the music not read: they fall where the words do")
    if published:
        parts = labelled.apply(parts, lines, published, grid)
    if finding:
        parts = rename(parts, lines, [(kind, " ".join(tokenize(opening))) for kind, opening in finding.parts])
        if song:
            song["sources"] += list(finding.sources)
            song["edition"] = finding.edition or None
    count: dict[str, int] = {}
    out = []
    for part in parts:
        part = capped(part, rows)
        count[part.label] = count.get(part.label, 0) + 1
        out.append(_section(part, count[part.label], grid, rows))
    record = {"version": VERSION, "audio_s": round(len(voice) / RATE, 2), "song": song,
            "certainty": certainty([r["certainty"] for r in rows if r["from"] == "reference" or not text]), "sections": out, "warnings": warnings}
    if namer and namer.cost:
        record["dj"] = namer.cost                                   # what naming this song cost
    return record


# ---------------------------------------------------------------- files and models
def bar_levels(audio: np.ndarray, scale: float, rate: int, grid: Grid) -> list[float]:
    """Level of every bar in dB, from a song folder's ``(frames, channels)`` array."""
    out = []
    for bar in range(grid.bars):
        piece = np.asarray(audio[max(0, int(grid.at(bar) * rate)):max(0, int(grid.at(bar + 1) * rate))], np.float64)
        out.append(float(10 * np.log10(np.mean((piece * scale) ** 2) + 1e-12)) if len(piece) else -120.0)
    return out


def folder_borders(folder: Path, rate: int = 44100) -> Borders | None:
    """The music's borders for a song folder; None when switched off or a part is missing."""
    names = ("mix", "vocals", "drums", "bass", "other")
    if not from_music() or not all((folder / f"{n}.npy").is_file() for n in names):
        return None
    _, grid, _ = load_folder(folder, rate)
    scale = float(json.loads((folder / "song.json").read_text(encoding="utf-8")).get("scale", 1.0))
    audio = {n: np.asarray(np.load(folder / f"{n}.npy", mmap_mode="r"), np.float32).mean(axis=1) * scale for n in names}
    return finder(audio.pop("mix"), rate, audio, [max(0.0, grid.at(k)) for k in range(grid.bars + 1)])


def load_folder(folder: Path, rate: int = 44100) -> tuple[np.ndarray, Grid, list[list[float]]]:
    """``(voice at RATE, grid, bar levels of drums, bass and harmony)``."""
    import librosa      # deferred: slow to import

    info = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    scale = float(info.get("scale", 1.0))
    grid = Grid(int(info["beat0"]) / rate, float(info["bpm"]), int(info["bars"]))
    vocals = np.load(folder / "vocals.npy", mmap_mode="r")
    voice = librosa.resample(np.asarray(vocals, np.float32).mean(axis=1) * scale, orig_sr=rate, target_sr=RATE)
    levels = [bar_levels(np.load(folder / f"{part}.npy", mmap_mode="r"), scale, rate, grid)
              for part in ("drums", "bass", "other")]
    return voice.astype(np.float32), grid, levels


def models(language_of: Callable[[np.ndarray], str], w2v_root: Path | None = None) -> Hear:
    """The product's witnesses: the all-language model, and the language's own (downloaded on first use). Each is
    loaded, heard and freed before the next: held together with the transcriber they took 6.5 GB of a 15 GB server."""
    from .acoustic import Omnilingual, Wav2Vec2, fetch_language, spell

    def listen(load: Callable, voice: np.ndarray, text: str) -> Witness:
        model = load()
        emissions = model.emissions(voice, set(spell(text, model.vocabulary)) | {" "})
        return Witness(silence_gate(emissions, voice), model.vocabulary)

    def hear(voice: np.ndarray, text: str) -> list[Witness]:
        language = language_of(voice)
        try:
            folder = fetch_language(language, w2v_root)
        except Exception as exc:       # no network or a wrong hash: one witness, so nothing will be called sure
            log.warning("second model not available (%s)", type(exc).__name__)
            folder = None
        found = []
        for load in [Omnilingual] + ([lambda: Wav2Vec2(folder)] if folder else []):
            found.append(listen(load, voice, text))
            release()
        return found

    return hear


def release() -> None:
    """Freed memory back to the system (glibc keeps it otherwise, and the next model is loaded on top)."""
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):          # another C library: nothing to do
        pass


def write(folder: Path, record: dict) -> Path:
    path = folder / FILE
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def _ask(title: str, artist: str, duration_s: float, name: str, heard: str = "") -> list[Text]:
    try:
        return lookup(title, artist, duration_s, heard)
    except Exception as exc:       # offline: go on with what is heard
        log.warning("%s: lookup failed (%s)", name, type(exc).__name__)
        return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.structure.folder", description=__doc__.split("\n")[0])
    ap.add_argument("folders", type=Path, nargs="+")
    ap.add_argument("--title", default="")
    ap.add_argument("--artist", default="")
    ap.add_argument("--recording", type=Path, help="read title and artist from this file's tags")
    ap.add_argument("--lyrics", type=Path, help="use this text (plain or LRC), nothing is looked up")
    ap.add_argument("--w2v", type=Path, help="keep the second models here (default: beside the other weights)")
    ap.add_argument("--language", help="two-letter code; else heard from the voice")
    ap.add_argument("--no-transcribe", action="store_true")
    a = ap.parse_args(argv)
    if len(a.folders) > 1 and (a.title or a.artist or a.recording or a.lyrics):
        ap.error("--title, --artist, --recording and --lyrics belong to one folder")
    from ..lyrics import detect_language, load_model, transcribe

    heard_language: dict[int, str] = {}
    whisper: list = []

    def language_of(voice: np.ndarray) -> str:
        if a.language:
            return a.language
        key = hash(voice.tobytes())
        if key not in heard_language:
            whisper.append(whisper[0] if whisper else load_model("large-v3-turbo"))
            heard_language[key] = detect_language(whisper[0], voice)
        return heard_language[key]

    def words_of(voice: np.ndarray) -> list[dict]:
        import tempfile

        import soundfile as sf

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice.wav"
            sf.write(path, voice, RATE)
            return transcribe(str(path), language=a.language)["words"]

    hear = models(language_of, a.w2v)
    tags = lyrics_ref.ffprobe_tags(a.recording) if a.recording else {}
    for folder in a.folders:
        voice, grid, levels = load_folder(folder)
        duration = len(voice) / RATE
        title, artist = a.title or tags.get("title", ""), a.artist or tags.get("artist", "")
        if not title and a.recording:
            title, named = find.from_file_name(a.recording)
            artist = artist or named
        published: list[labelled.Block] = []
        if a.lyrics:
            body = a.lyrics.read_text(encoding="utf-8")
            texts, published = labelled_text(body, "given with the song")
            if not published:
                record = {"syncedLyrics": body} if lyrics_ref.parse_lrc(body) else {"plainLyrics": body}
                texts = [t for t in [text_of(record, "given with the song")] if t]
        else:
            texts = _ask(title, artist, duration, folder.name)
        finding = lyrics_agent.browse(lyrics_agent.Clues(title, artist, duration), lyrics_agent.configured())
        words = None if a.no_transcribe else words_of
        music, namer = folder_borders(folder), dj_names.of_folder(folder)
        record = analyse(voice, grid, levels, texts, hear, words, finding, music, namer, published)
        if record["song"] is None and not a.lyrics and finding and finding.title and (
                finding.title.casefold(), finding.artist.casefold()) != (title.casefold(), artist.casefold()):
            again = _ask(finding.title, finding.artist, duration, folder.name)    # the gate judges this one too
            if again:
                record = analyse(voice, grid, levels, again, hear, words, finding, music, namer)
        if record["song"] is None and not a.lyrics and words:
            heard = words(voice)                       # no title led to it: the words heard pick among the hits
            again = _ask(title, artist, duration, folder.name, " ".join(str(w["word"]) for w in heard))
            if again:
                record = analyse(voice, grid, levels, again, hear, lambda _: heard, finding, music, namer)
        write(folder, record)
        print(f"{folder.name}: {record['certainty']}, " + " ".join(
            f"{s['label']} {s['start_bar']}-{s['end_bar']}" for s in record["sections"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
