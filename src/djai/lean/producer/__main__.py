"""The producer from the command line (DJAI-683).

    python -m djai.lean.producer plan FOLDER --out OUT [--style any]          # writes what he would read; asks nobody
    python -m djai.lean.producer play FOLDER SCORE.json --out OUT [--bars A B]   # a score somebody wrote: rendered and measured
    python -m djai.lean.producer check SCORE.json [FILE] --song FOLDER [--json X]  # gate and checks together; exit 1 with a fault
    python -m djai.lean.producer make FOLDER --out OUT [--style any] [--turns 4] [--hear] [--cap-usd 5] [--ears-cap-usd 1.5]

``FOLDER`` is the song's booth folder. ``OUT`` holds lyric text and audio, so it may not lie inside the checkout. Run the same
``make`` again to go on with a run that was stopped.

**Money.** ``--cap-usd`` is one total for the run, thinking and listening together; ``--ears-cap-usd`` is the part of it the
ears may use. Before each call its worst cost is set against what is left, and its output is limited to fit (the API door's
``max_tokens``; the client door's ``CLAUDE_CODE_MAX_OUTPUT_TOKENS``, not yet tried with a paid call). The ears' own ledger
reserves each request's worst before it is sent. It holds as long as the input is at most one token to 3 characters and
the prices are the model's.

The model is the one named in ``DJAI_PRODUCER_MODEL`` (no name is built in, and no other model may answer). The door is
``DJAI_PRODUCER_VIA``: ``client`` (default; the signed-in ``claude`` command, no tool, no file, no web) or ``api`` (the key in
``ANTHROPIC_API_KEY``, read only from the environment). ``DJAI_PRODUCER_USD_PER_M="in,out"`` is its list price, used for the
api door's count and for estimates; without it the price of the DJ's model is assumed.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

from ..structure.dj_doors import USD_PER_M
from . import agent, brief, packs, sound_registry

MODEL, VIA, PRICES, KEY = "DJAI_PRODUCER_MODEL", "DJAI_PRODUCER_VIA", "DJAI_PRODUCER_USD_PER_M", "ANTHROPIC_API_KEY"
TASK = "Make a total remix of this song with more energy than the original. It must be recognised at once."
CAP_USD, EARS_CAP_USD = 5.0, 1.50                  # a run's one total, and the part of it the ears may use
MAX_TOKENS, MIN_TOKENS, TIMEOUT_S = 32_000, 12_000, 1800    # a call may write (a usual one: about 20,000); under the least, none is made
SURPRISE = brief.CHARS_A_TOKEN / 1.7               # the input may hold this much more tokens than ``brief.tokens`` says
CACHE_WRITE, CACHE_READ = 2.0, 0.1                 # of the input price: writing a one-hour cache, reading it
CALL_COUNTS = (3, 5, 8)                            # calls one remix may take: few, as expected, many
PLANNING_CALLS = 2                                 # of them before his first score is in: the plan of the song, then the score
LEVELS = {"low": (2.2, 8_000), "usual": (2.0, 20_000), "high": (1.8, MAX_TOKENS)}    # assumed: characters a token, tokens written a call
SCORE_AND_FOUND = 6_000                            # tokens, assumed: his last score and what was found, in a revising question


class _Door:
    """What both doors share: each call's output is limited so that its worst cost fits what is left."""

    def __init__(self, model: str, prices: tuple[float, float]):
        self.model, self.spent, self.max_tokens, self._prices = model, [], MAX_TOKENS, prices

    def afford(self, before: str, question: str, left: float) -> bool:
        """Sets the output limit of the next call by what is left; False when that is too little to write a score."""
        parts = getattr(question, "parts", (question,))          # the history is written to the cache, the last part is not
        written = brief.tokens(before) + sum(map(brief.tokens, parts[:-1]))
        worst_in = (written * CACHE_WRITE + brief.tokens(parts[-1])) * SURPRISE * self._prices[0] / 1e6
        self.max_tokens = min(MAX_TOKENS, int((left - worst_in) * 1e6 / self._prices[1]))
        return self.max_tokens >= MIN_TOKENS


class ApiDoor(_Door):
    """``ask(system, question)`` over the API; the system part is cached, the answer streamed (it is long)."""

    NOTE = f"door to the model: the API door: the key in {KEY}, and nothing of anybody's account goes with the song"

    def __init__(self, model: str, key: str, prices: tuple[float, float], make=None):
        super().__init__(model, prices)
        self._key, self._make = key, make

    def __call__(self, before: str, question: str) -> str:
        make = self._make
        if make is None:
            import anthropic      # deferred: only this door needs it

            make = anthropic.Anthropic
        client = make(api_key=self._key, timeout=TIMEOUT_S)
        cached = [{"type": "text", "text": before, "cache_control": {"type": "ephemeral", "ttl": "1h"}}]
        asked = question
        if len(parts := getattr(question, "parts", ())) > 1:        # a second mark at the end of the history, which only grows
            asked = [{"type": "text", "text": part} for part in parts]
            asked[-2]["cache_control"] = {"type": "ephemeral", "ttl": "1h"}
        with client.messages.stream(model=self.model, max_tokens=self.max_tokens, system=cached, thinking={"type": "adaptive"},
                                    output_config={"effort": "high"}, messages=[{"role": "user", "content": asked}]) as stream:
            said = stream.get_final_message()
        u = said.usage
        wrote, read = getattr(u, "cache_creation_input_tokens", 0) or 0, getattr(u, "cache_read_input_tokens", 0) or 0
        usd = ((u.input_tokens + CACHE_WRITE * wrote + CACHE_READ * read) * self._prices[0] + u.output_tokens * self._prices[1]) / 1e6
        self.spent.append({"tokens_in": u.input_tokens + wrote + read, "tokens_cached": read, "tokens_out": u.output_tokens,
                           "usd": round(usd, 4)})                                       # paid for even when refused
        if said.model != self.model or said.stop_reason != "end_turn":
            raise RuntimeError(f"no usable answer: stop reason {said.stop_reason}, answered by "
                               + ("the pinned model" if said.model == self.model else "another model"))
        return "".join(block.text for block in said.content if block.type == "text")


class ClientDoor(_Door):
    """``ask(system, question)`` over the signed-in command, the DJ's closed book."""

    NOTE = (f"door to the model: the client door: for our own runs only (the signed-in command sends its account's own lines with "
            f"every call); a customer's song goes through the API door, {VIA}=api")

    def __call__(self, before: str, question: str) -> str:
        from ..booth.dj import closed_book      # deferred: the booth is heavy

        def used(said: dict) -> None:
            u = said.get("usage") or {}
            self.spent.append({"tokens_in": sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                                        "cache_read_input_tokens")),
                               "tokens_cached": u.get("cache_read_input_tokens") or 0, "tokens_out": u.get("output_tokens") or 0,
                               "usd": said.get("total_cost_usd") or 0.0})

        limit = "CLAUDE_CODE_MAX_OUTPUT_TOKENS"           # the command takes its output limit from here
        had = os.environ.get(limit)
        os.environ[limit] = str(self.max_tokens)
        try:
            return closed_book(self.model, used=used)(before, question)
        finally:
            if had is None:
                del os.environ[limit]
            else:
                os.environ[limit] = had


def door(model: str, prices: tuple[float, float]) -> ClientDoor | ApiDoor:
    """The way in the environment asks for; ``ValueError`` says why it cannot be used."""
    via = os.environ.get(VIA, "client").strip().lower()
    if via == "client":
        return ClientDoor(model, prices)
    if via != "api":
        raise ValueError(f"{VIA} is client or api, not {via!r}")
    if not (key := os.environ.get(KEY, "").strip()):
        raise ValueError(f"{VIA} is api and {KEY} is not set")
    return ApiDoor(model, key, prices)


def estimate(cached: int, planning: int, revising: int, prices: tuple[float, float], asked: float = 1.0) -> list[dict]:
    """The thinking of one remix in dollars for ``CALL_COUNTS`` calls, ``LEVELS`` apiece, from sizes in tokens at
    ``brief.CHARS_A_TOKEN`` characters each: the cached part, a question before the first score, a later one. ``saved``: what the cache saves.
    ``asked``: what a token of a question costs, of the input price (the client door writes each one to its cache)."""
    rows = []
    for calls in CALL_COUNTS:
        first = min(PLANNING_CALLS, calls)
        cache = CACHE_WRITE + CACHE_READ * (calls - 1)        # the cached part: written once, then read
        row = {"calls": calls, "saved": round(cached * (calls - cache) * prices[0] / 1e6, 2)}
        for level, (per_token, written) in LEVELS.items():
            sent = (cached * cache + asked * (planning * first + revising * (calls - first))) * brief.CHARS_A_TOKEN / per_token
            row[level] = round((sent * prices[0] + calls * written * prices[1]) / 1e6, 2)
        rows.append(row)
    return rows


# where the two prices come from, said with every estimate: the built-in pair was read off the maker's page (it carries no date
# of its own); cache reads stand there at a twentieth of the input price, so a tenth here errs on the dear side
SOURCED = ("the list price on https://platform.claude.com/docs/en/about-claude/pricing, read 1 January 2027 (there, cache reads "
           "cost a twentieth of the input price, not the tenth counted here: the estimate is a few cents high)")


def money(rows: list[dict], prices: tuple[float, float]) -> str:
    said = "; ".join(f"{name}: {per_token:g} characters a token, {written:,} tokens written a call" for name, (per_token, written) in LEVELS.items())
    return "\n".join([
        "THE THINKING OF ONE REMIX, in dollars (an estimate; the ears are not in it)",
        *(f"  {r['calls']} calls: low {r['low']:.2f}, usual {r['usual']:.2f}, high {r['high']:.2f}; caching saves {r['saved']:.2f}" for r in rows),
        f"  assumed, ${prices[0]:g} in and ${prices[1]:g} out a million tokens, a one-hour cache (writing it twice the price, reading it a tenth), "
        f"{said}.", "  Sizes are estimated from characters, not counted by the model. What is written, thinking included, is the largest "
        "term and is not measured: a real remix will say.",
        f"  The two prices: {'those given in ' + PRICES if os.environ.get(PRICES, '').strip() else SOURCED}.",
        *(f"TOTAL THINKING for one remix: about ${r['usual']:.2f} (5 calls; ${r['low']:.2f} to ${r['high']:.2f}). Listening is extra."
          for r in rows if r["calls"] == 5)])


def _ears(out: Path, ears_cap: float):
    """The ears ready to use, for the song before the plan: ``.meet``, ``.know``, ``.spent`` and ``.allow(left)``. Nothing of
    them judges a remix: the listening model failed its exam as a judge."""
    from .. import listen_api      # deferred: only the ears need it

    if not os.environ.get(listen_api.NAME_ENV, "").strip():
        raise ValueError(f"--hear: set {listen_api.NAME_ENV} to the listening adapter; without it nothing is sent to be heard")
    hearing = brief.optional("hearing")
    if not hearing:
        raise ValueError("--hear: the ears (producer/hearing.py) are not in this checkout yet")
    ears = hearing.from_environment(out, ears_cap)
    spent: list = []

    def booked() -> float:
        book = out / agent.EARS_LEDGER
        return float(json.loads(book.read_text(encoding="utf-8"))["run_usd"]) if book.is_file() else ears.usd

    def counted(call):
        had = booked()
        try:
            return call()
        finally:
            if booked() > had:
                spent.append({"usd": round(booked() - had, 6)})

    def allow(left: float) -> None:
        ears.cap_usd = min(ears_cap, booked() + left)             # the ledger refuses what would pass this

    bound = SimpleNamespace(spent=spent, allow=allow, meet=lambda material: counted(lambda: hearing.meet(material, ears)))
    if taste := brief.optional("taste"):
        bound.know = lambda material: counted(lambda: taste.know(material, ears))
    return bound


def _prices() -> tuple[float, float]:
    given = os.environ.get(PRICES, "").strip()
    if not given:
        return USD_PER_M["input"], USD_PER_M["output"]
    a, b = (float(x) for x in given.split(","))
    return a, b


def _outside_the_checkout(out: Path) -> None:
    root = Path(__file__).resolve().parents[4]
    if (root / ".git").exists() and out.resolve().is_relative_to(root):
        raise ValueError(f"--out {out} lies inside the checkout, which is public: it would hold lyrics and audio")


# what a booth folder holds for the producer: its sheet, the sung words, and the parts of the song
SONG_FILES = ("song.json", "words.json", "mix.npy", "drums.npy", "bass.npy", "vocals.npy", "other.npy", "instrumental.npy",
              "beat_bass.npy")
BUILD = "python -m djai.lean.booth.deck RECORDING STEMS OUT NO"


def _studio_missing(folder: Path | None, style: str) -> list[str]:
    """The synthesizer and the recordings the style needs that are not on this machine, with what brings them."""
    out = []
    if why := agent.surge_missing():
        out.append(why)
    names = [style]
    if style == "any":
        if not folder or not (styles := brief.optional("styles")):           # which styles it needs is read from the song
            return out
        try:
            names = [name for name, _, _ in styles.fits(agent.load(folder))][:brief.FULL_STYLES]
        except Exception as exc:  # noqa: BLE001 - a folder that cannot be read is the thing missing
            return [*out, f"the song folder {folder} cannot be read ({type(exc).__name__}: {exc}): build it again with {BUILD}"]
    examples, credits, known = brief.optional("examples"), brief.optional("credits"), sound_registry.sounds()
    wanted = {n for n in known if n.startswith(tuple(f"kit.{name}_" for name in names))}
    for name in names:
        if examples and name in examples.names():
            wanted |= {t.get("sound") for t in examples.example(name).get("tracks", [])}
    away = sorted(n for n in wanted if n in known and not known[n].ready())
    if needed := sorted({pack.name for n in away for pack, _ in (credits.sources(n) or [] if credits else [])}):
        out.append(f"recordings the style ({', '.join(names)}) needs are not on this machine ({', '.join(away[:4])}): "
                   f"python -m djai.lean.producer.packs fetch {' '.join(needed)}")
    return out


def _words_missing(folder: Path) -> list[str]:
    """A sung song with neither words nor a language: the instrument chooser cannot know whose music it is."""
    from ..booth import notes, sections      # deferred: the booth is heavy

    for there in (lambda: sections.words_of(folder), lambda: notes.read(folder).get("language")):
        try:
            if there():
                return []
        except (OSError, ValueError, KeyError, TypeError):      # words or notes that cannot be read are none
            pass
    try:
        material = agent.load(folder)
    except Exception:  # noqa: BLE001 - a folder that cannot be read is said by the studio's line, or stops the run before paying
        return []
    sung = getattr(material, "phrases", None) and not getattr(material, "words", None)
    return [f"the song has singing, but neither its words nor its language were read: build the folder again with its words "
            f"({BUILD}, without --no-sections), or say the language: python -m djai.lean.booth.notes {folder} set "
            f"language=NAME"] if sung else []


def missing(folder: Path, out: Path, style: str, hear: bool) -> list[str]:
    """The start gate: every must-have that is not there, one line each with what cures it. Nothing paid is made before it."""
    lines = []
    try:
        _outside_the_checkout(out)
    except ValueError as exc:
        lines.append(f"{exc}: give a folder outside it")
    whole = folder.is_dir()
    if not whole:
        lines.append(f"no song folder at {folder}: build one with {BUILD}")
    elif gone := sorted(n for n in SONG_FILES if not (folder / n).is_file()):
        whole = False
        lines.append(f"the song folder {folder} lacks {', '.join(gone)}: build it again with {BUILD} (without --no-sections)")
    if not os.environ.get(MODEL, "").strip():
        lines.append(f"no thinking model is named (none is built in): set {MODEL}")
    via = os.environ.get(VIA, "client").strip().lower()
    if via not in ("client", "api"):
        lines.append(f"{VIA} is client or api, not {via!r}: set one of the two")
    elif via == "api" and not os.environ.get(KEY, "").strip():
        lines.append(f"{VIA} is api and there is no key: set {KEY}, or {VIA}=client")
    elif via == "client" and not shutil.which("claude"):
        lines.append(f"the client door needs the claude command, which is not here: install it and sign in, or set {VIA}=api "
                     f"and {KEY}")
    if hear:
        from .. import listen_api      # deferred: only the ears need it

        if not os.environ.get(listen_api.NAME_ENV, "").strip():
            lines.append(f"--hear: no listening adapter is named: set {listen_api.NAME_ENV}, or leave --hear out")
        elif not brief.optional("hearing"):
            lines.append("--hear: the ears (producer/hearing.py) are not in this checkout: leave --hear out")
    return [*lines, *(_words_missing(folder) if whole else []), *_studio_missing(folder if whole else None, style)]


def _plan(args, prices) -> str:
    """Writes what he would read and says how large it is; nobody is asked."""
    material = agent.load(args.folder)
    found = brief.blocks(args.task, material, style=args.style, protocol=agent.protocol(order=True), order=True)
    body, question = brief.text(found), agent._question([], args.turns, args.style, order=True)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "brief.txt").write_text(body, encoding="utf-8")
    (args.out / "question.txt").write_text(question, encoding="utf-8")
    cached, planning = brief.tokens(body), brief.tokens(question)
    revising = brief.tokens(brief.knowledge_text(revising=True)) + SCORE_AND_FOUND
    asked = CACHE_WRITE if os.environ.get(VIA, "client").strip().lower() == "client" else 1.0
    out = ["THE BRIEF, block by block (characters, estimated tokens)",
           *(f"  {name:<20} {chars:>8,} {n:>8,}" for name, chars, n in brief.sizes(found)),
           f"  {'cached part':<20} {len(body):>8,} {cached:>8,}" + ("   TOO LARGE" if cached > brief.MOST_TOKENS else ""),
           f"  {'first question':<20} {len(question):>8,} {planning:>8,}",
           f"  {'the whole first call':<20} {len(body) + len(question):>8,} {cached + planning:>8,}",
           money(estimate(cached, planning, revising, prices, asked), prices),
           *(["  Through the client door each question is also written to the cache and never read again: counted at that price."]
             if asked > 1 else []), f"Written to {args.out}; nobody was asked."]
    return "\n".join(out)


def _say_what_is_missing() -> None:
    """A sound whose recordings are not here is left out of the studio without a word from the registry: say it up front."""
    every = packs.packs()
    if away := [name for name, pack in every.items() if not all(pack.here(file) for file in pack.files)]:
        sys.stderr.write(f"producer: {len(away)} of {len(every)} packs of recorded sounds are not on this machine ({', '.join(away)}), "
                         "so their sounds are left out. Fetch the usual ones with: python -m djai.lean.producer.packs fetch "
                         "(every one: ... fetch all)\n")


def _check(args) -> int:
    """Gate and checks of one score (``checks.report``, the call the agent uses): printed, and 1 with a fault."""
    from . import checks      # deferred, as in ``agent.studio``

    try:
        material = agent.load(args.song)
        score = agent.written_out(json.loads(args.score.read_text(encoding="utf-8")), material)
        lines, faults = checks.report(score, material, args.file)
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"producer: {exc}\n")
        return 2
    sys.stdout.write(checks.said(lines) + "\n")
    if args.json:
        args.json.write_text(json.dumps({"faults": faults, "lines": [asdict(x) for x in lines]}, indent=1), encoding="utf-8")
    return 1 if faults else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="what", required=True)
    p = sub.add_parser("play")
    p.add_argument("folder", type=Path, help="the song's booth folder")
    p.add_argument("score", type=Path, help="the score, JSON")
    p.add_argument("--out", type=Path, required=True, help="outside the checkout")
    p.add_argument("--bars", type=int, nargs=2, metavar=("A", "B"), help="only remix bars A up to B")
    p = sub.add_parser("check")
    p.add_argument("score", type=Path, help="the score, JSON")
    p.add_argument("file", type=Path, nargs="?", help="its finished audio; left out: the score's own render")
    p.add_argument("--song", type=Path, required=True, help="the song's booth folder")
    p.add_argument("--json", type=Path, help="the lines and the fault count, written here")
    for name in ("make", "plan"):
        p = sub.add_parser(name)
        p.add_argument("folder", type=Path, help="the song's booth folder")
        p.add_argument("--out", type=Path, required=True, help="outside the checkout")
        p.add_argument("--style", default="any", help="any, or one the studio has")
        p.add_argument("--turns", type=int, default=agent.TURNS, help="scores he may hand in")
        p.add_argument("--task", default=TASK, help="what he is asked to do")
        if name == "make":
            p.add_argument("--hear", action="store_true", help="the listening model hears the song before the plan (costs money)")
            p.add_argument("--rights", default="", help="step 1: whose permission the remix rests on; not asked when given")
            p.add_argument("--source", default="", help="step 4: where the source files come from; not asked when given")
            p.add_argument("--cap-usd", type=float, default=CAP_USD, help=f"the most the whole run may cost (default {CAP_USD:g})")
            p.add_argument("--ears-cap-usd", type=float, default=EARS_CAP_USD,
                           help=f"how much of it the ears may use (default {EARS_CAP_USD:g})")
    p = sub.add_parser("stage")                     # one heavy stage of a make, in a process of its own (``agent._spawn``)
    p.add_argument("request", type=Path)
    p.add_argument("response", type=Path)
    if ready := brief.optional("ready"):            # the ears' check before a paid run (``ready FOLDER --out OUT``)
        ready.parser(sub)
    args = ap.parse_args(argv)
    if args.what == "ready":
        return ready.run(args)
    if args.what == "check":
        return _check(args)
    if args.what == "stage":
        agent.run_stage(args.request, args.response)
        return 0
    try:
        if args.what == "make" and (gone := ready.stops(args) if ready else missing(args.folder, args.out, args.style, args.hear)):
            sys.stderr.write("".join(f"producer: missing: {line}\n" for line in gone) + "producer: nothing was asked or paid.\n")
            return 2
        _outside_the_checkout(args.out)
        _say_what_is_missing()
        if args.what == "play":
            played, said = agent.play_score(args.folder, json.loads(args.score.read_text(encoding="utf-8")), args.out,
                                            tuple(args.bars) if args.bars else None)
            print(said)
            return 0 if played else 1
        prices = _prices()
        if args.what == "plan":
            print(_plan(args, prices))
            return 0
        if not (model := os.environ.get(MODEL, "").strip()):
            raise ValueError(f"name the producer's model in {MODEL}: no model is built in and none is taken in its place")
        ask = door(model, prices)
        hear = _ears(args.out, min(args.ears_cap_usd, args.cap_usd)) if args.hear else None
    except ValueError as exc:
        print(f"producer: {exc}", file=sys.stderr)
        return 2
    if note := getattr(ask, "NOTE", ""):
        print(note, flush=True)
    try:
        made = agent.make(args.task, args.folder, args.out, ask, hear, style=args.style, turns=args.turns, cap_usd=args.cap_usd,
                          model=model, usd_per_m=prices, told={1: args.rights, 4: args.source}, apart=True)
    except Exception as exc:  # noqa: BLE001 - everything done is on disk; say why it stopped and how to go on
        print(f"producer: the run stopped: {type(exc).__name__}: {exc}\nEverything so far is in {args.out}; "
              "the same command goes on from there.", file=sys.stderr)
        return 1
    print(f"{'done' if made['done'] else 'not done'}: {made['stopped']}. {len(made['turns'])} turn(s), ${made['usd']:.2f} spent. "
          + (f"The best score is turn {made['best']}: {args.out / 'best_score.json'}" if made["best"] else "No score was played."))
    if got := made.get("delivery"):
        print(f"delivery: {got.get('folder')}" if got.get("ok") else f"delivery not made: {'; '.join(map(str, got.get('why') or []))}")
        if str(got.get("extended") or "").startswith("failed"):
            print(f"The long version could not be made: {got['extended'][8:]} The remix is delivered and complete; tell him the long "
                  "version will not come.")
    if left := made.get("left_out"):
        print("left out so that it passes: " + "; ".join(f"{x['track']}, bars {x['from']:g} to {x['to']:g} ({x['why']})" for x in left))
    if cure := made.get("cured"):
        print(f"the quiet lead was cured: {cure}")
    if said := made.get("customer"):
        print(f"for the customer: {said}")
    if made.get("ask"):
        print("left to a person:\n" + "\n".join(f"- step {n}: {words}" for n, words in made["ask"]))
    if taste := made.get("taste"):
        print(f"taste: {taste['verdict']} ({taste['why']})")
    return 0 if made["best"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
