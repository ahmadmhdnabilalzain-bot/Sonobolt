"""The producer from the command line (DJAI-683).

    python -m djai.lean.producer plan FOLDER --out OUT [--style any]          # writes what he would read; asks nobody
    python -m djai.lean.producer make FOLDER --out OUT [--style any] [--turns 4] [--hear] [--cap-usd X]

``FOLDER`` is the song's booth folder. ``OUT`` holds lyric text and audio, so it may not lie inside the checkout. Run the same
``make`` again to go on with a run that was stopped.

The model is the one named in ``DJAI_PRODUCER_MODEL`` (no name is built in, and no other model may answer). The door is
``DJAI_PRODUCER_VIA``: ``client`` (default; the signed-in ``claude`` command, no tool, no file, no web) or ``api`` (the key in
``ANTHROPIC_API_KEY``, read only from the environment). ``DJAI_PRODUCER_USD_PER_M="in,out"`` is its list price, used for the
api door's count and for estimates; without it the price of the DJ's model is assumed.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from ..structure.dj_doors import USD_PER_M
from . import agent, brief, packs

MODEL, VIA, PRICES, KEY = "DJAI_PRODUCER_MODEL", "DJAI_PRODUCER_VIA", "DJAI_PRODUCER_USD_PER_M", "ANTHROPIC_API_KEY"
TASK = "Make a total remix of this song with more energy than the original. It must be recognised at once."
BETTER = "Both are a remix of the same bars. Which is the better record: the singer clearer, more drive, nothing clashing?"
CAP_USD = 10.0                                     # unless --cap-usd says otherwise: no run spends without a limit
MAX_TOKENS, TIMEOUT_S = 64_000, 1800
CACHE_WRITE, CACHE_READ = 2.0, 0.1                 # of the input price: writing a one-hour cache, reading it
CALL_COUNTS = (3, 5, 8)                            # calls one remix may take: few, as expected, many
PLANNING_CALLS = 2                                 # of them before his first score is in: a rehearsal, then the score
LEVELS = {"low": (4.0, 8_000), "usual": (3.5, 20_000), "high": (3.0, 40_000)}    # assumed: characters a token, tokens written a call
SCORE_AND_FOUND = 6_000                            # tokens, assumed: his last score and what was found, in a revising question


class ApiDoor:
    """``ask(system, question)`` over the API; the system part is cached, the answer streamed (it is long)."""

    def __init__(self, model: str, key: str, prices: tuple[float, float], make=None):
        self.model, self.spent = model, []
        self._key, self._prices, self._make = key, prices, make

    def __call__(self, before: str, question: str) -> str:
        make = self._make
        if make is None:
            import anthropic      # deferred: only this door needs it

            make = anthropic.Anthropic
        client = make(api_key=self._key, timeout=TIMEOUT_S)
        cached = [{"type": "text", "text": before, "cache_control": {"type": "ephemeral", "ttl": "1h"}}]
        with client.messages.stream(model=self.model, max_tokens=MAX_TOKENS, system=cached, thinking={"type": "adaptive"},
                                    output_config={"effort": "high"}, messages=[{"role": "user", "content": question}]) as stream:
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


class ClientDoor:
    """``ask(system, question)`` over the signed-in command, the DJ's closed book."""

    def __init__(self, model: str):
        self.model, self.spent = model, []

    def __call__(self, before: str, question: str) -> str:
        from ..booth.dj import closed_book      # deferred: the booth is heavy

        def used(said: dict) -> None:
            u = said.get("usage") or {}
            self.spent.append({"tokens_in": sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                                        "cache_read_input_tokens")),
                               "tokens_out": u.get("output_tokens") or 0, "usd": said.get("total_cost_usd") or 0.0})

        return closed_book(self.model, used=used)(before, question)


def door(model: str, prices: tuple[float, float]) -> ClientDoor | ApiDoor:
    """The way in the environment asks for; ``ValueError`` says why it cannot be used."""
    via = os.environ.get(VIA, "client").strip().lower()
    if via == "client":
        return ClientDoor(model)
    if via != "api":
        raise ValueError(f"{VIA} is client or api, not {via!r}")
    if not (key := os.environ.get(KEY, "").strip()):
        raise ValueError(f"{VIA} is api and {KEY} is not set")
    return ApiDoor(model, key, prices)


def estimate(cached: int, planning: int, revising: int, prices: tuple[float, float]) -> list[dict]:
    """The thinking of one remix in dollars for ``CALL_COUNTS`` calls, ``LEVELS`` apiece, from sizes in tokens at 3.5
    characters each: the cached part, a question before the first score, a later one. ``saved``: what the cache saves."""
    rows = []
    for calls in CALL_COUNTS:
        first = min(PLANNING_CALLS, calls)
        cache = CACHE_WRITE + CACHE_READ * (calls - 1)        # the cached part: written once, then read
        row = {"calls": calls, "saved": round(cached * (calls - cache) * prices[0] / 1e6, 2)}
        for level, (per_token, written) in LEVELS.items():
            sent = (cached * cache + planning * first + revising * (calls - first)) * 3.5 / per_token
            row[level] = round((sent * prices[0] + calls * written * prices[1]) / 1e6, 2)
        rows.append(row)
    return rows


def money(rows: list[dict], prices: tuple[float, float]) -> str:
    said = "; ".join(f"{name}: {per_token:g} characters a token, {written:,} tokens written a call" for name, (per_token, written) in LEVELS.items())
    return "\n".join([
        "THE THINKING OF ONE REMIX, in dollars (an estimate; the ears are not in it)",
        *(f"  {r['calls']} calls: low {r['low']:.2f}, usual {r['usual']:.2f}, high {r['high']:.2f}; caching saves {r['saved']:.2f}" for r in rows),
        f"  assumed, ${prices[0]:g} in and ${prices[1]:g} out a million tokens, a one-hour cache (writing it twice the price, reading it a tenth), "
        f"{said}.", "  Sizes are estimated from characters, not counted by the model. What is written, thinking included, is the largest "
        "term and is not measured: a real remix will say."])


def _ears(out: Path, cap_usd: float):
    """The ears ready to use: ``hear(rendered, score, material)``, ``.meet``, ``.compare`` and ``.spent``."""
    from .. import listen_api      # deferred: only the ears need it

    if not os.environ.get(listen_api.NAME_ENV, "").strip():
        raise ValueError(f"--hear: set {listen_api.NAME_ENV} to the listening adapter; without it nothing is sent to be heard")
    hearing = brief.optional("hearing")
    if not hearing:
        raise ValueError("--hear: the ears (producer/hearing.py) are not in this checkout yet")
    ears = hearing.from_environment(out, cap_usd)
    spent: list = []

    def counted(call):
        had = ears.usd
        try:
            return call()
        finally:
            if ears.usd > had:
                spent.append({"usd": round(ears.usd - had, 6)})

    def hear(rendered, score, material):
        return counted(lambda: hearing.hear(rendered, score, material, ears))

    hear.spent = spent
    hear.meet = lambda material: counted(lambda: hearing.meet(material, ears))
    hear.compare = lambda a, b: counted(lambda: hearing.compare(a, b, BETTER, ears).text)
    return hear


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


def _plan(args, prices) -> str:
    """Writes what he would read and says how large it is; nobody is asked."""
    material = agent.load(args.folder)
    found = brief.blocks(args.task, material, style=args.style, protocol=agent.protocol())
    body, question = brief.text(found), agent._question([], args.turns, args.style)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "brief.txt").write_text(body, encoding="utf-8")
    (args.out / "question.txt").write_text(question, encoding="utf-8")
    cached, planning = brief.tokens(body), brief.tokens(question)
    revising = brief.tokens(brief.knowledge_text(revising=True)) + SCORE_AND_FOUND
    out = ["THE BRIEF, block by block (characters, estimated tokens)",
           *(f"  {name:<20} {chars:>8,} {n:>8,}" for name, chars, n in brief.sizes(found)),
           f"  {'cached part':<20} {len(body):>8,} {cached:>8,}" + ("   TOO LARGE" if cached > brief.MOST_TOKENS else ""),
           f"  {'first question':<20} {len(question):>8,} {planning:>8,}",
           f"  {'the whole first call':<20} {len(body) + len(question):>8,} {cached + planning:>8,}",
           money(estimate(cached, planning, revising, prices), prices), f"Written to {args.out}; nobody was asked."]
    return "\n".join(out)


def _say_what_is_missing() -> None:
    """A sound whose recordings are not here is left out of the studio without a word from the registry: say it up front."""
    every = packs.packs()
    if away := [name for name, pack in every.items() if not all(pack.here(file) for file in pack.files)]:
        sys.stderr.write(f"producer: {len(away)} of {len(every)} packs of recorded sounds are not on this machine ({', '.join(away)}), "
                         "so their sounds are left out. Fetch the usual ones with: python -m djai.lean.producer.packs fetch "
                         "(every one: ... fetch all)\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="what", required=True)
    for name in ("make", "plan"):
        p = sub.add_parser(name)
        p.add_argument("folder", type=Path, help="the song's booth folder")
        p.add_argument("--out", type=Path, required=True, help="outside the checkout")
        p.add_argument("--style", default="any", help="any, or one the studio has")
        p.add_argument("--turns", type=int, default=agent.TURNS, help="scores he may hand in")
        p.add_argument("--task", default=TASK, help="what he is asked to do")
        if name == "make":
            p.add_argument("--hear", action="store_true", help="the listening model hears every score (costs money)")
            p.add_argument("--cap-usd", type=float, default=CAP_USD, help=f"stop before spending more (default {CAP_USD:g})")
    args = ap.parse_args(argv)
    try:
        _outside_the_checkout(args.out)
        prices = _prices()
        _say_what_is_missing()
        if args.what == "plan":
            print(_plan(args, prices))
            return 0
        if not (model := os.environ.get(MODEL, "").strip()):
            raise ValueError(f"name the producer's model in {MODEL}: no model is built in and none is taken in its place")
        ask = door(model, prices)
        hear = _ears(args.out, args.cap_usd) if args.hear else None
    except ValueError as exc:
        print(f"producer: {exc}", file=sys.stderr)
        return 2
    try:
        made = agent.make(args.task, args.folder, args.out, ask, hear, style=args.style, turns=args.turns, cap_usd=args.cap_usd,
                          model=model, usd_per_m=prices)
    except Exception as exc:  # noqa: BLE001 - everything done is on disk; say why it stopped and how to go on
        print(f"producer: the run stopped: {type(exc).__name__}: {exc}\nEverything so far is in {args.out}; "
              "the same command goes on from there.", file=sys.stderr)
        return 1
    print(f"{'done' if made['done'] else 'not done'}: {made['stopped']}. {len(made['turns'])} turn(s), ${made['usd']:.2f} spent. "
          + (f"The best score is turn {made['best']}: {args.out / 'best_score.json'}" if made["best"] else "No score was played."))
    return 0 if made["best"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
