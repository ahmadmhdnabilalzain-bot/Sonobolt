"""The listening test itself: ask about each file once, mark against the pass mark in ``README.md``.

    DJAI_LISTENER=qwen PYTHONPATH=src python -m tools.dj_ear.listen --set DIR --booth DIR/booth.json --cap-usd 2 --out A.json

Sends nothing unless the listener is switched on and ``--cap-usd`` is given. Not to be run before the owner agrees
(DJAI-562).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import soundfile as sf

from djai.lean import listen_api
from djai.lean.listen_api import qwen

from .planted import FAULTS, LEAD_S

WORDS = {"off_beat": "from some bar on, everything lands late against the beat before it",
         "wrong_bar": "the main part comes in half a bar or a bar late against the phrase",
         "key_clash": "a second chord a semitone away sounds over the real one",
         "double_bass": "two bass lines sound at once", "cut_word": "a spoken phrase is cut off before it finishes"}
PROMPT = """You hear one short track: a few bars of intro, then the same groove with a voice. It is in 4/4 at {bpm} BPM;
bar 1 starts at {lead:.2f} s and each bar lasts {bar:.3f} s. It has either no fault or exactly one of these:
{faults}
Many tracks have no fault. Answer with JSON only:
{{"fault":"one of {names}, or clean","bar":bar number where it starts or 0,"heard":"what you hear, briefly"}}"""


def prompt_for(row: dict) -> str:
    return PROMPT.format(bpm=row["bpm"], lead=LEAD_S, bar=240 / row["bpm"], names=", ".join(FAULTS),
                         faults="\n".join(f"- {name}: {WORDS[name]}" for name in FAULTS))


def read(text: str) -> dict:
    """``{"fault", "bar"}``; an answer that cannot be read is ``fault`` None, which counts as wrong either way."""
    try:
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        fault = str(data["fault"]).strip().lower()
        return {"fault": fault if fault in (*FAULTS, "clean") else None, "bar": int(data.get("bar") or 0)}
    except (AttributeError, ValueError, KeyError, TypeError):
        return {"fault": None, "bar": 0}


def mark(rows: list[dict], answers: dict[str, dict]) -> dict:
    """The pass mark, fixed 27 December 2026. A file without an answer counts against the listener."""
    faulty, clean = [r for r in rows if r["fault"]], [r for r in rows if not r["fault"]]
    named = [r for r in faulty if answers.get(r["name"], {}).get("fault") == r["fault"]]
    placed = sum(abs(answers[r["name"]]["bar"] - r["fault_bar"]) <= 1 for r in named)
    alarms = sum(answers.get(r["name"], {}).get("fault") != "clean" for r in clean)
    kinds = {k: [sum(r in named for r in faulty if r["fault"] == k), sum(r["fault"] == k for r in faulty)]
             for k in sorted({r["fault"] for r in faulty})}
    passed = bool(faulty) and len(named) >= 0.7 * len(faulty) and alarms <= 0.1 * len(clean) and placed >= 0.7 * len(named)
    return {"faulty": len(faulty), "named": len(named), "bar_right": placed, "clean": len(clean),
            "false_alarms": alarms, "by_fault": kinds, "passed": passed}


def main() -> None:
    parser = argparse.ArgumentParser(prog="dj_ear.listen")
    for name in ("set", "booth", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--cap-usd", type=float, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error(f"{args.out} exists: each file is heard once")
    truth = json.loads((args.set / "truth.json").read_text())
    left = set(json.loads(args.booth.read_text())["left"])
    rows = [r for r in truth if not r["fault"] or r["name"] in left]
    listener, budget, answers = qwen.Qwen(), listen_api.Budget(args.cap_usd), {}
    stopped = None
    for row in rows:                                     # the names are already in random order
        audio, rate = sf.read(args.set / f"{row['name']}.wav", dtype="float32")
        try:
            heard = listen_api.listen(listener, audio.mean(axis=1), rate, prompt_for(row), budget)
        except listen_api.ListenerOff as exc:
            stopped = str(exc)
            break
        except listen_api.ListenerFailed as exc:
            answers[row["name"]] = {"fault": None, "bar": 0, "failed": str(exc)}
        else:
            answers[row["name"]] = read(heard.text) | {"text": heard.text[:500], "cost_usd": heard.cost_usd}
        args.out.write_text(json.dumps({"answers": answers, "spent_usd": budget.spent_usd}, indent=1))
    if stopped:
        raise SystemExit(f"stopped after {len(answers)} files: {stopped}")
    result = mark(rows, answers)
    args.out.write_text(json.dumps({"answers": answers, "spent_usd": budget.spent_usd, "result": result}, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
