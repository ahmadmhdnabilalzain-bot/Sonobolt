"""Scores the held-out sections set on the lyrics branch's own answer(): heard words only; with LRCLIB looked up as its
folder command does; and that second one again with the DJ naming the parts (one call a song, never repeated, at most
CAP in all), on the same parts, texts and borders. Parts are kept. Resumes; prints only ids, times and outcomes."""
import json
import logging
import os
import time
from pathlib import Path

import soundfile as sf

from djai.lean.audio_io import load
from djai.lean.splitter_service import model, pipeline
from djai.lean.structure import answer as A
from djai.lean.structure import dj_names
from djai.lean.structure import folder as F

S = Path(os.environ["DJAI_SECTIONS_DIR"])          # the private set; never in the repository
WEIGHTS = Path(os.environ["DJAI_ALIGN_WEIGHTS"])
LEDGER, CAP = S / "dj_calls.txt", 35
NAMES = ("drums", "bass", "other", "vocals")
logging.basicConfig(level=logging.WARNING, format="LOG %(name)s: %(message)s")
titles = json.loads((S / "titles.json").read_text())
truth = {r["id"]: r for r in json.loads((S / "set" / "truth.json").read_text())}
speech, real = A._speech, A.analyse
language, transcribe = speech()


def parts_of(ident, audio):
    kept = S / "parts" / ident
    if (kept / "done").is_file():
        return {n: sf.read(kept / f"{n}.flac", dtype="float32", always_2d=True)[0] for n in NAMES}
    got = pipeline.split_span(model.Separator(), load(audio, A.SAMPLE_RATE), measuring=True)
    four = pipeline.four_files(got)
    parts = {"drums": four["drums"], "bass": four["bass"], "other": four["melody"], "vocals": four["vocals"]}
    kept.mkdir(parents=True, exist_ok=True)
    for name, x in parts.items():
        sf.write(kept / f"{name}.flac", x, A.SAMPLE_RATE, subtype="PCM_24")
    (kept / "done").write_text("")
    return parts


def once(ident, ask):
    """``ask`` that is entered in the ledger before it runs, so that a song is never asked about twice."""
    def asked(before, question):
        done = LEDGER.read_text().split() if LEDGER.is_file() else []
        if ident in done or len(done) >= CAP:
            raise RuntimeError("this song was asked about already, or the cap is reached")
        with LEDGER.open("a") as f:
            f.write(ident + "\n")
        return ask(before, question)
    return asked


for ident in sorted(truth):
    heard_out, look_out, on_out = (S / d / f"{ident}.json" for d in ("ans_heard", "ans_look", "ans_on"))
    if heard_out.is_file() and look_out.is_file() and on_out.is_file():
        continue
    audio, start, cache = S / "set" / "files" / f"{ident}.wav", time.monotonic(), {}
    parts = parts_of(ident, audio)
    print(ident, f"parts {time.monotonic() - start:.0f}s", flush=True)

    def words(voice):
        if "words" not in cache:
            cache["words"] = transcribe(voice)
        return cache["words"]

    A.split_parts = lambda mix: parts
    A._speech = lambda: (language, words)
    for look in (False, True):
        if not look and heard_out.is_file():
            continue

        def analyse(voice, grid, levels, texts, hear, hears, finding=None, borders=None, namer=None, look=look):
            found = []
            if look:
                found = F._ask(titles[ident]["title"], titles[ident]["artist"], len(voice) / A.RATE, ident)
            record = real(voice, grid, levels, found, hear, hears, borders=borders)
            if look and record["song"] is None:
                again = F._ask(titles[ident]["title"], titles[ident]["artist"], len(voice) / A.RATE, ident,
                               " ".join(str(w["word"]) for w in hears(voice)))
                if again:
                    found = again
                    record = real(voice, grid, levels, found, hear, hears, borders=borders)
            if look:
                asked = LEDGER.is_file() and ident in LEDGER.read_text().split()
                named = None
                if not asked:
                    named = dj_names.from_env({n: parts[n].mean(axis=1) for n in ("drums", "bass", "other")},
                                              A.SAMPLE_RATE)
                    named.ask = once(ident, named.ask)
                on = real(voice, grid, levels, found, hear, hears, borders=borders, namer=named) if named else record
                called = LEDGER.is_file() and ident in LEDGER.read_text().split()
                on_out.write_text(json.dumps({**A.shape(on), "called": called, "warnings": on["warnings"],
                                              "lost": asked}, ensure_ascii=False), encoding="utf-8")
                print(ident, f"dj called {called}", "lost" if asked else "",
                      "unnamed" if any("DJ did not name" in w for w in on["warnings"]) else "", flush=True)
            return record

        A.analyse = analyse
        result = A.answer(audio, {}, weights=WEIGHTS)
        text = json.dumps(result, ensure_ascii=False)
        out = look_out if look else heard_out
        if out.is_file():
            print(ident, "off answer reproduced", json.loads(out.read_text())["sections"] == result["sections"], flush=True)
        out.write_text(text, encoding="utf-8")
        print(ident, "looked-up" if look else "heard", f"match {result['match']}", f"{time.monotonic() - start:.0f}s",
              flush=True)
print("ALL", flush=True)
