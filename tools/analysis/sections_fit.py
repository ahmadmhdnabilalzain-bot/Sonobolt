"""Fit and check the section finder's weights on labelled songs, leaving one song out at a time.

    python -m tools.analysis.sections_fit --truth A_DIR B_DIR --songs AUDIO_DIR [--booth DECK] [--no-stems] \
        [--words DIR] [--cache DIR] [--answers OUT.csv] [--weights OUT.json]

Each ``--truth`` folder is one labelling (``sections.csv``, ``songs.csv``; see ``sections_score``); only its dev songs
are used. ``--songs`` holds ``<id>.wav``. Every figure printed comes from weights, settings and naming thresholds that
were chosen without the song they are scored on: the settings and thresholds by a second leave-one-out inside the
others. ``--weights`` then fits once on all songs; those figures are not what it prints.
"""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import numpy as np

from djai.lean.analysis import section_features as features
from djai.lean.analysis import section_model as model
from djai.lean.analysis import section_witnesses as witnesses

from . import sections_score as score

THRESHOLDS = (-2.0, -1.5, -1.0, -0.5, 0.0)
COSTS = (0.25, 0.75, 1.5)
SAMES = (0.0, 0.15, 0.4)
TAUS = tuple(np.round(np.arange(0.35, 0.96, 0.05), 2))
LINE_PENALTY, PART_PENALTY = 10.0, 3.0
AIM = 0.82                    # precision asked of a naming threshold on the training songs (the mark is 0.80)
MIN_SONGS = 3                 # ... shown on parts from at least this many of them


def load_song(key, args, truths) -> dict:
    path = next((p for p in sorted(args.songs.glob("*.wav")) if score.norm_id(p.stem) == key), None)
    if path is None:
        raise SystemExit(f"no audio for song {key} in {args.songs}")
    booth = args.booth / path.stem if args.booth else None
    feat, bars, per_bar, seconds = features.measure_file(path, booth=booth,
                                                          stems=not args.no_stems, cache=args.cache)
    words = None
    for path in ([args.words / f"{path.stem}.json"] if args.words else []) + ([booth / "words.json"] if booth else []):
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            words = data["words"] if isinstance(data, dict) else data
            break
    seen = witnesses.look(feat, bars, words, per_bar)
    seen["together"] = model.togetherness(seen["sim"])
    n = seen["n"]
    truth = [t[key] for t in truths if key in t]
    line = np.zeros(n + 1)
    parts = []
    for song in truth:
        marks = {int(np.argmin(np.abs(bars - s))): label for s, _, label in song[1:]}
        marks = {k: v for k, v in marks.items() if 0 < k < n}
        line[list(marks)] += 1.0 / len(truth)
        bounds = [0, *sorted(marks), n]
        names = [song[0][2]] + [marks[k] for k in sorted(marks)]
        parts.append((witnesses.part_features(seen, bounds), [model.KINDS.index(v) for v in names],
                      [(b - a) for a, b in zip(bounds, bounds[1:])]))
    return {"key": key, "bars": bars, "seconds": seconds, "seen": seen, "truth": truth, "line": line, "parts": parts}


def fit_lines(songs: list[dict]) -> dict:
    x = np.concatenate([s["seen"]["x"][1:-1] for s in songs])
    y = np.concatenate([s["line"][1:-1] for s in songs])
    w, b = model.fit_logistic(x, y, LINE_PENALTY)
    return {"boundary": w, "boundary_bias": b}


def fit_names(songs: list[dict]) -> dict:
    x = np.concatenate([p[0] for s in songs for p in s["parts"]])
    y = np.concatenate([p[1] for s in songs for p in s["parts"]])
    size = np.concatenate([np.clip(np.sqrt(np.array(p[2]) / 8.0), 0.5, 2.0) for s in songs for p in s["parts"]])
    w, b = model.fit_softmax(x, y, size, len(model.KINDS), PART_PENALTY)
    return {"part": w, "part_bias": b}


def answer(song: dict, bounds: list[int], labels: list[str]) -> score.Song:
    found = [(float(song["bars"][a]) if a else 0.0, label) for a, label in zip(bounds, labels)]
    return score.fit(found, song["truth"][0][-1][1])


def hit(song: dict, bounds: list[int]) -> float:
    got = answer(song, bounds, ["not_sure"] * (len(bounds) - 1))
    return float(np.mean([score.hit_rate(t, got, 0.5) + 0.3 * score.hit_rate(t, got, 3.0) for t in song["truth"]]))


def choose(songs: list[dict]) -> tuple[dict, list]:
    """Settings and naming thresholds from a leave-one-out inside ``songs``; also each song's inner bounds and odds."""
    lines = [fit_lines([s for s in songs if s is not out]) for out in songs]
    logits = [model.boundary_logit(s["seen"], w) for s, w in zip(songs, lines)]

    def total(setting):
        thr, cost, same = setting
        return sum(hit(s, model.choose_bounds(z - thr, s["seen"]["together"], cost, same))
                   for s, z in zip(songs, logits))

    thr, cost, same = max(itertools.product(THRESHOLDS, COSTS, SAMES), key=total)
    bounds = [model.choose_bounds(z - thr, s["seen"]["together"], cost, same) for s, z in zip(songs, logits)]
    names = [fit_names([s for s in songs if s is not out]) for out in songs]

    odds = [model.part_odds(s["seen"], b, w) for s, b, w in zip(songs, bounds, names)]
    taus = {}
    for i, kind in enumerate(model.KINDS):
        for tau in TAUS:
            right = said = 0.0
            used = set()
            for s, b, o in zip(songs, bounds, odds):
                labels = [kind if int(np.argmax(r)) == i and r[i] >= tau else "not_sure" for r in o]
                if kind not in labels:
                    continue
                used.add(s["key"])
                got = answer(s, b, labels)
                for t in s["truth"]:
                    counts = score.kind_counts(t, got)
                    right += counts["right"][kind]
                    said += counts["said"][kind]
            if len(used) >= MIN_SONGS and said and right / said >= AIM:
                taus[kind] = float(tau)
                break
    return {"threshold": thr, "cost": cost, "same": same, "name_at": taus}, list(zip(bounds, odds))


def table(results: list[list[tuple]]) -> str:
    """One summary per labelling from ``[[(truth, answer)]]``."""
    out = []
    for name, pairs in zip("ABCDEFGH", results):
        s = score.summary([score.score_song(t, a) for t, a in pairs], [score.kind_counts(t, a) for t, a in pairs])
        out.append(f"labelling {name} ({s['songs']} songs): HR.5F {s['hr05']} (trim {s['hr05_trim']}), HR3F {s['hr3']}, "
                   f"PWF {s['pwf']}, Sf {s['sf']}, not sure {s['not_sure_share']}")
        out += [f"    {k:13} precision {v['precision']}  recall {v['recall']}" for k, v in s["kinds"].items()]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--truth", type=Path, nargs="+", required=True)
    ap.add_argument("--songs", type=Path, required=True)
    ap.add_argument("--booth", type=Path)
    ap.add_argument("--no-stems", action="store_true")
    ap.add_argument("--words", type=Path)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--answers", type=Path, help="write the left-out answers here")
    ap.add_argument("--weights", type=Path, help="fit once on all songs and write the weights here")
    args = ap.parse_args(argv)
    truths = []
    for folder in args.truth:
        songs = score.truth_songs(score.load_sections(folder / "sections.csv"))
        halves = {r["track_id"]: (r["half"] or "dev") for _, r in
                  score._rows(folder / "songs.csv", ("track_id", "language", "half"))}
        truths.append({k: v for k, v in songs.items() if halves.get(k, "dev").strip() == "dev"})
    keys = sorted(set().union(*truths))
    songs = [load_song(k, args, truths) for k in keys]

    results: list[list[tuple]] = [[] for _ in truths]
    rows = ["track_id,start_s,label"]
    bare: list[list[tuple]] = [[] for _ in truths]
    for held in songs:
        rest = [s for s in songs if s is not held]
        settings, _ = choose(rest)
        weights = {**fit_lines(rest), **fit_names(rest), **settings}
        got = answer(held, *model.decide(held["seen"], weights)[:2])
        bounds = model.bounds_for(held["seen"], weights)
        odds = model.part_odds(held["seen"], bounds, weights)
        guess = answer(held, bounds, [model.KINDS[int(np.argmax(r))] for r in odds])
        for i, truth in enumerate(truths):
            if held["key"] in truth:
                results[i].append((truth[held["key"]], got))
                bare[i].append((truth[held["key"]], guess))
        rows += [f"{held['key']},{s:.2f},{label}" for s, _, label in got]
        rows.append(f"{held['key']},{got[-1][1]:.2f},end")
    print("LEAVE ONE SONG OUT")
    print(table(results))
    print("\nLEAVE ONE SONG OUT, every part given its likeliest kind (not what the finder says)")
    print(table(bare))
    if args.answers:
        args.answers.write_text("\n".join(rows) + "\n", encoding="utf-8")
    if args.weights:
        settings, _ = choose(songs)
        weights = {**fit_lines(songs), **fit_names(songs), **settings}
        plain = {k: np.round(v, 4).tolist() if isinstance(v, np.ndarray) else v for k, v in weights.items()}
        args.weights.write_text(json.dumps(plain), encoding="utf-8")
        print("\nfitted on all songs:", {k: plain[k] for k in ("threshold", "cost", "same", "name_at")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
