"""Score analysis records against the owner's labels and write one measurement note.

    python -m tools.analysis.run_eval --tracks DIR --labels DIR --records DIR --out NOTE.md [--json RESULTS.json]

--tracks   folder of the songs (only file names are read, to list which songs exist; no audio is opened)
--labels   folder with tracks.csv, sections.csv, explicit.csv, beats.csv, lyrics/ (see tools/analysis/labels.py)
--records  folder with one analysis_record/1 file per song (<id>.json or <id>/analysis_record.json)
Runs on CPU in seconds and costs nothing. Run from the repository root.
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

from . import metrics as M
from .labels import Labels, load_labels, norm_id
from .records import find_tracks, load_record, predictions

BAR1_WINDOW = 0.07
SECTION_WINDOWS = (0.5, 3.0)


def evaluate(labels: Labels, records: dict, track_names: dict | None = None) -> dict:
    """records: {norm id: parsed record or None}. Returns plain dicts/lists (JSON-safe)."""
    preds = {k: predictions(v) for k, v in records.items() if v is not None}
    names = {k: (labels.tracks.get(k) or {}).get("id", k) for k in labels.ids()}
    res: dict = {"songs": {"labelled": [names[k] for k in labels.ids()],
                           "no_record": [names[k] for k in labels.ids() if k not in preds],
                           "no_audio": [names[k] for k in labels.ids() if track_names is not None and k not in track_names]},
                 "n_records": len(preds)}

    # BPM and bar 1
    bpm_rows, bar_rows = [], []
    for k, t in labels.tracks.items():
        p = preds.get(k)
        if t["bpm"] is not None:
            est = p["bpm"] if p else None
            if est:
                s4, s1 = M.tempo_score(t["bpm"], est), M.tempo_score(t["bpm"], est, 0.01)
                bpm_rows.append({"id": t["id"], "ref": t["bpm"], "est": est, "relation": s4["relation"],
                                 "acc1": s4["acc1"], "acc2": s4["acc2"], "acc1_1pct": s1["acc1"],
                                 "error_pct": s4["error_pct"]})
            else:
                bpm_rows.append({"id": t["id"], "ref": t["bpm"], "est": None})
        if t["bar1_s"] is not None:
            if p and p["downbeats"]:
                c = M.bar1_check(t["bar1_s"], p["downbeats"], p["beats"] or [], BAR1_WINDOW)
                bar_rows.append({"id": t["id"], "ref_s": t["bar1_s"], **c})
            else:
                bar_rows.append({"id": t["id"], "ref_s": t["bar1_s"], "status": None, "error_ms": None})
    scored = [r for r in bpm_rows if r["est"]]
    res["bpm"] = {"rows": bpm_rows, "n": len(scored), "n_labelled": len(bpm_rows),
                  "acc1": M.mean(r["acc1"] for r in scored), "acc2": M.mean(r["acc2"] for r in scored),
                  "acc1_1pct": M.mean(r["acc1_1pct"] for r in scored),
                  "relations": _count(r["relation"] for r in scored)}
    sb = [r for r in bar_rows if r["status"]]
    res["bar1"] = {"rows": bar_rows, "n": len(sb), "n_labelled": len(bar_rows),
                   "hit": M.mean(r["status"] == "hit" for r in sb),
                   "status": _count(r["status"] for r in sb),
                   "median_abs_error_ms": _median([abs(r["error_ms"]) for r in sb if r["error_ms"] is not None])}

    # beat and downbeat F-measure (needs full hand-marked beat lists)
    beat_rows = []
    for k, b in labels.beats.items():
        p = preds.get(k)
        if not p or not p["beats"]:
            continue
        row = {"id": names[k], "beat": M.beat_f_measure(b["beat"], p["beats"])}
        if b["downbeat"] and p["downbeats"]:
            row["downbeat"] = M.beat_f_measure(b["downbeat"], p["downbeats"])
        beat_rows.append(row)
    res["beats"] = {"rows": beat_rows, "n": len(beat_rows),
                    "f_mean": M.mean(r["beat"]["f"] for r in beat_rows),
                    "downbeat_n": sum("downbeat" in r for r in beat_rows),
                    "downbeat_f_mean": M.mean(r["downbeat"]["f"] for r in beat_rows if "downbeat" in r)}

    # grid stability and drift: every record whose mode is static (no labels needed)
    grid_rows, skipped_dynamic, skipped_other = [], 0, 0
    for k, p in preds.items():
        if not p["beats"] or len(p["beats"]) < 4:
            skipped_other += 1
        elif p["mode"] != "static":
            skipped_dynamic += 1
        else:
            grid_rows.append({"id": names.get(k, k), **M.static_grid_stability(p["beats"], p["bpm"])})
    res["grid"] = {"rows": grid_rows, "n": len(grid_rows), "skipped_dynamic": skipped_dynamic, "skipped_no_grid": skipped_other,
                   "fit_rms_ms_median": _median([r["fit_rms_ms"] for r in grid_rows]),
                   "fit_max_ms_max": max((r["fit_max_ms"] for r in grid_rows), default=None),
                   "abs_drift_ms_median": _median([abs(r["drift_ms"]) for r in grid_rows if r["drift_ms"] is not None])}

    # key
    key_rows = []
    for k, t in labels.tracks.items():
        if not t["key"]:
            continue
        p = preds.get(k)
        est = (p["key_camelot"] or p["key_traditional"]) if p else None
        if est:
            score, cat = M.mirex_key_score(t["key"], est)
            key_rows.append({"id": t["id"], "ref": t["key"], "est": est, "score": score, "mirex": cat,
                             "camelot": M.camelot_class(t["key"], est)})
        else:
            key_rows.append({"id": t["id"], "ref": t["key"], "est": None})
    ks = [r for r in key_rows if r["est"]]
    res["key"] = {"rows": key_rows, "n": len(ks), "n_labelled": len(key_rows),
                  "mirex_weighted": M.mean(r["score"] for r in ks),
                  "exact": M.mean(r["mirex"] == "exact" for r in ks),
                  "mirex": _count(r["mirex"] for r in ks), "camelot": _count(r["camelot"] for r in ks)}

    # sections
    sec_rows = []
    for k, ref in labels.sections.items():
        p = preds.get(k)
        if not p or not p["sections"]:
            continue
        est = [(s, lab) for s, lab, _ in p["sections"]]
        row = {"id": names[k], "n_ref": len(ref), "n_est": len(est)}
        for w in SECTION_WINDOWS:
            row[f"f_{w}"] = M.boundary_f_measure([s for s, _ in ref], [s for s, _ in est], w)
        if p["duration_s"]:
            row["label_agreement"] = M.label_agreement(ref, est, float(p["duration_s"]))
        row["label_sources"] = sorted({src for _, _, src in p["sections"] if src})
        row["events"] = {lab: M.label_event_prf(ref, est, lab) for lab in sorted({lab for _, lab in ref})}
        sec_rows.append(row)
    ev: dict = {}
    for r in sec_rows:
        for lab, v in r["events"].items():
            ev.setdefault(lab, []).append(v)
    res["sections"] = {"rows": sec_rows, "n": len(sec_rows),
                       "n_labelled": len(labels.sections),
                       **{f"f_{w}": M.sum_counts([r[f"f_{w}"] for r in sec_rows]) if sec_rows else None
                          for w in SECTION_WINDOWS},
                       "label_agreement_mean": M.mean(r["label_agreement"] for r in sec_rows if "label_agreement" in r),
                       "events": {lab: M.sum_counts(v) for lab, v in ev.items()}}

    # genre
    gen_rows = []
    for k, t in labels.tracks.items():
        if not t["genre"]:
            continue
        p = preds.get(k)
        if p and p["genre_ranked"]:
            gen_rows.append({"id": t["id"], "ref": t["genre"], "est": p["genre_ranked"][0],
                             "top1": M.top_k_hit(t["genre"], p["genre_ranked"], 1),
                             "top3": M.top_k_hit(t["genre"], p["genre_ranked"], 3)})
        else:
            gen_rows.append({"id": t["id"], "ref": t["genre"], "est": None})
    gs = [r for r in gen_rows if r["est"]]
    per_family: dict = {}
    for r in gs:
        f = per_family.setdefault(r["ref"], {"n": 0, "top1": 0, "top3": 0})
        f["n"] += 1
        f["top1"] += r["top1"]
        f["top3"] += r["top3"]
    res["genre"] = {"rows": gen_rows, "n": len(gs), "n_labelled": len(gen_rows),
                    "top1": M.mean(r["top1"] for r in gs), "top3": M.mean(r["top3"] for r in gs),
                    "per_family": per_family, "confusion": M.confusion((r["ref"], r["est"]) for r in gs)}

    # explicit words
    ex_rows = []
    for k, ref in labels.explicit.items():
        p = preds.get(k)
        if p is None or p["explicit_spans"] is None:
            continue
        ex_rows.append({"id": names[k], **M.span_hits([(s, e) for s, e, _ in ref], p["explicit_spans"])})
    res["explicit"] = {"rows": ex_rows, "n": len(ex_rows), "n_labelled": len(labels.explicit),
                       "total": M.sum_counts(ex_rows) if ex_rows else None}

    # word error rate of the ASR words against hand-corrected lyrics
    wer_rows = []
    for k, text in labels.lyrics.items():
        p = preds.get(k)
        if p and p["lyrics_text"] is not None and M.tokenize(text):
            wer_rows.append({"id": names[k], **M.word_error_rate(text, p["lyrics_text"])})
    tot_err, tot_ref = sum(r["errors"] for r in wer_rows), sum(r["n_ref"] for r in wer_rows)
    res["wer"] = {"rows": wer_rows, "n": len(wer_rows), "n_labelled": len(labels.lyrics),
                  "wer_pooled": tot_err / tot_ref if tot_ref else None}
    res["label_warnings"] = list(labels.warnings)
    return res


def _count(items) -> dict:
    out: dict = {}
    for i in items:
        out[i] = out.get(i, 0) + 1
    return out


def _median(xs):
    xs = list(xs)
    if not xs:
        return None
    xs.sort()
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


# --------------------------------------------------------------------------- note

def _pct(x, d=0):
    return "n/a" if x is None else f"{100 * x:.{d}f} %"


def _num(x, d=1):
    return "n/a" if x is None else f"{x:.{d}f}"


def _of(hit, n):
    return f"{hit} of {n}" if n else "n/a"


def render_note(res: dict, title: str = "Analysis evaluation", date: str | None = None, extra_method: str = "") -> str:
    date = date or datetime.date.today().isoformat()
    L: list[str] = []
    a = L.append
    s = res["songs"]
    measured = [name for name, key in (("BPM", "bpm"), ("bar 1", "bar1"), ("beat F", "beats"), ("grid", "grid"),
                                       ("key", "key"), ("sections", "sections"), ("genre", "genre"),
                                       ("explicit words", "explicit"), ("WER", "wer")) if res[key]["n"]]
    a(f"# {title}\n")
    a(f"Date: {date}. Written by `tools/analysis/run_eval.py` (PR-11 harness). Free, CPU, no audio opened.\n")
    a("## Method\n")
    a("Each song's `analysis_record/1` is scored against the owner's hand labels. Metrics follow the published definitions "
      "where one exists (mir_eval-style beat F-measure, tempo Acc1/Acc2, MIREX key score, boundary hit rate, Levenshtein "
      "WER); each section below states its limits. A song with a label but no usable prediction (`not_run`, missing record) is "
      "counted as *not available*, not as wrong, and is left out of the mean. Predicted section labels, genre scores and key "
      "margins are **heuristics**, not probabilities. " + extra_method + "\n")
    a("## Songs\n")
    a(f"- Songs with any label: {len(s['labelled'])} ({', '.join(s['labelled']) or 'none'})")
    a(f"- Records read: {res['n_records']}")
    if s["no_record"]:
        a(f"- Labelled but no record: {', '.join(s['no_record'])}")
    if s["no_audio"]:
        a(f"- Labelled but no audio file in the tracks folder: {', '.join(s['no_audio'])}")
    for w in res["label_warnings"]:
        a(f"- Label warning: {w}")
    a("")
    a("## Status\n")
    a("| Stage | State |\n|---|---|")
    a("| Implemented | yes: the harness, loaders and scorers have unit tests on hand-computed toy cases |")
    a(f"| Measured | {('on ' + str(len(s['labelled'])) + ' labelled songs: ' + ', '.join(measured)) if measured else 'nothing: no label matched a record'} |")
    a("| Listened | no. A score is not listening acceptance; the owner's ear outranks every number here |")
    a("")

    b, r = res["bpm"], res["bar1"]
    a("## BPM and bar 1\n")
    if b["n_labelled"]:
        a(f"BPM: Acc1 {_pct(b['acc1'])} (within 4 %), {_pct(b['acc1_1pct'])} within 1 %; Acc2 {_pct(b['acc2'])} (also x2, /2, x3, /3). "
          f"Scored {b['n']} of {b['n_labelled']} labelled. Octave relations: {_fmt_counts(b['relations'])}.")
        a("\n| Song | Owner | Record | Relation | Error |\n|---|---|---|---|---|")
        for x in b["rows"]:
            a(f"| {x['id']} | {_num(x['ref'])} | {_num(x['est'])} | {x.get('relation', 'not available')} | "
              f"{_num(x.get('error_pct'), 1) + ' %' if x.get('error_pct') is not None else 'n/a'} |")
    else:
        a("BPM: no labels.")
    if r["n_labelled"]:
        a(f"\nBar 1: {_of(round(r['hit'] * r['n']) if r['hit'] is not None else 0, r['n'])} songs have a predicted downbeat within 70 ms "
          f"(median |error| {_num(r['median_abs_error_ms'])} ms). Statuses: {_fmt_counts(r['status'])}. Labelled {r['n_labelled']}.")
        a("\n| Song | Owner bar 1 (s) | Status | Error (ms) |\n|---|---|---|---|")
        for x in r["rows"]:
            a(f"| {x['id']} | {_num(x['ref_s'], 3)} | {x['status'] or 'not available'} | {_num(x['error_ms'])} |")
    a(f"\nLimits: {M.LIMITS['bpm']} {M.LIMITS['bar1']}\n")

    g, bt = res["grid"], res["beats"]
    a("## Beat grid\n")
    if bt["n"]:
        a(f"Beat F-measure (±70 ms, beats before 5 s ignored): mean {_num(bt['f_mean'], 3)} over {bt['n']} songs with hand-marked beats"
          + (f"; downbeat F mean {_num(bt['downbeat_f_mean'], 3)} over {bt['downbeat_n']}." if bt["downbeat_n"] else "."))
        a("\n| Song | Beat P | R | F | Downbeat F |\n|---|---|---|---|---|")
        for x in bt["rows"]:
            bb = x["beat"]
            a(f"| {x['id']} | {_num(bb['precision'], 3)} | {_num(bb['recall'], 3)} | {_num(bb['f'], 3)} | "
              f"{_num(x['downbeat']['f'], 3) if 'downbeat' in x else 'n/a'} |")
    else:
        a("Beat F-measure: no hand-marked beats matched a record.")
    a(f"\nStatic-grid stability and drift: {g['n']} static grids scored ({g['skipped_dynamic']} dynamic skipped, "
      f"{g['skipped_no_grid']} without a usable grid). Median fit residual {_num(g['fit_rms_ms_median'])} ms rms, "
      f"worst single beat {_num(g['fit_max_ms_max'])} ms, median |drift| against the reported BPM {_num(g['abs_drift_ms_median'])} ms over the track.")
    if g["rows"]:
        a("\n| Song | Beats | Fit rms (ms) | Fit max (ms) | IBI IQR (ms) | Grid BPM | Gap to reported (%) | Drift (ms) |\n|---|---|---|---|---|---|---|---|")
        for x in g["rows"]:
            a(f"| {x['id']} | {x['n_beats']} | {_num(x['fit_rms_ms'])} | {_num(x['fit_max_ms'])} | {_num(x['ibi_iqr_ms'])} | "
              f"{_num(x['grid_bpm'], 2)} | {_num(x['bpm_gap_pct'], 2)} | {_num(x['drift_ms'])} |")
    a(f"\nLimits: {M.LIMITS['beats']} {M.LIMITS['grid']}\n")

    k = res["key"]
    a("## Key\n")
    if k["n_labelled"]:
        a(f"MIREX weighted score {_num(k['mirex_weighted'], 3)}, exact {_pct(k['exact'])}, over {k['n']} of {k['n_labelled']} labelled. "
          f"MIREX categories: {_fmt_counts(k['mirex'])}. Camelot wheel: {_fmt_counts(k['camelot'])} "
          "(neighbour = ±1 number, same letter, i.e. a fifth either way).")
        a("\n| Song | Owner | Record | MIREX | Score | Wheel |\n|---|---|---|---|---|---|")
        for x in k["rows"]:
            a(f"| {x['id']} | {x['ref']} | {x['est'] or 'not available'} | {x.get('mirex', 'n/a')} | {_num(x.get('score'), 1)} | {x.get('camelot', 'n/a')} |")
    else:
        a("No key labels.")
    a(f"\nLimits: {M.LIMITS['key']}\n")

    sc = res["sections"]
    a("## Sections\n")
    if sc["n"]:
        f05, f3 = sc["f_0.5"], sc["f_3.0"]
        a(f"Boundary F (pooled over {sc['n']} songs): ±0.5 s P {_num(f05['precision'], 2)} R {_num(f05['recall'], 2)} F {_num(f05['f'], 2)}; "
          f"±3 s P {_num(f3['precision'], 2)} R {_num(f3['recall'], 2)} F {_num(f3['f'], 2)}. "
          f"Time-weighted label agreement mean {_pct(sc['label_agreement_mean'])}.")
        if sc["events"]:
            a("\n| Label | Owner starts | Predicted | Hit (±3 s) | Precision | Recall |\n|---|---|---|---|---|---|")
            for lab, v in sorted(sc["events"].items()):
                a(f"| {lab} | {v['n_ref']} | {v['n_est']} | {v['n_hit']} | {_num(v['precision'], 2)} | {_num(v['recall'], 2)} |")
        srcs = sorted({x for row in sc["rows"] for x in row["label_sources"]})
        a(f"\nLabel sources in the records: {', '.join(srcs) or 'not stated'} (heuristic).")
    else:
        a("No sectioned song with labels and a prediction.")
    a(f"\nLimits: {M.LIMITS['sections']}\n")

    ge = res["genre"]
    a("## Genre\n")
    if ge["n_labelled"]:
        a(f"Top-1 {_pct(ge['top1'])} ({_of(round((ge['top1'] or 0) * ge['n']), ge['n'])}), top-3 {_pct(ge['top3'])} "
          f"({_of(round((ge['top3'] or 0) * ge['n']), ge['n'])}) over {ge['n']} of {ge['n_labelled']} labelled.")
        a("\n| Owner family | Songs | Top-1 | Top-3 |\n|---|---|---|---|")
        for fam, v in sorted(ge["per_family"].items()):
            a(f"| {fam} | {v['n']} | {v['top1']} | {v['top3']} |")
        if ge["confusion"]:
            a("\nConfusion (owner → predicted): " + "; ".join(
                f"{ref} → " + ", ".join(f"{p} ×{c}" for p, c in sorted(row.items()))
                for ref, row in sorted(ge["confusion"].items())))
    else:
        a("No genre labels.")
    a(f"\nLimits: {M.LIMITS['genre']}\n")

    ex, w = res["explicit"], res["wer"]
    a("## Explicit words and lyrics\n")
    if ex["n"]:
        t = ex["total"]
        a(f"Explicit spans over {ex['n']} songs: recall {_num(t['recall'], 2)} ({t['n_hit']} of {t['n_ref']} owner-marked), "
          f"precision {_num(t['precision'], 2)} ({t['n_hit']} of {t['n_est']} predicted).")
        a("\n| Song | Owner | Predicted | Hit | Precision | Recall |\n|---|---|---|---|---|---|")
        for x in ex["rows"]:
            a(f"| {x['id']} | {x['n_ref']} | {x['n_est']} | {x['n_hit']} | {_num(x['precision'], 2)} | {_num(x['recall'], 2)} |")
    else:
        a("Explicit spans: no labelled song with a usable record.")
    if w["n"]:
        a(f"\nASR word error rate against hand-corrected lyrics: pooled {_pct(w['wer_pooled'], 1)} over {w['n']} songs.")
        a("\n| Song | WER | Errors | Reference words |\n|---|---|---|---|")
        for x in w["rows"]:
            a(f"| {x['id']} | {_pct(x['wer'], 1)} | {x['errors']} | {x['n_ref']} |")
    a(f"\nLimits: {M.LIMITS['explicit']} {M.LIMITS['wer']}\n")
    a("## What this note does not show\n")
    a("That any feature is accurate on customer music beyond these songs, or acceptable to listen to. Labels come from one "
      "person's ear or a named tool; with few songs a single miss moves a percentage a lot, so read the counts, not only the percentages.")
    return "\n".join(L) + "\n"


def _fmt_counts(d: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in sorted(d.items())) or "none"


# --------------------------------------------------------------------------- cli

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tracks", help="folder of songs (names only)")
    ap.add_argument("--labels", required=True)
    ap.add_argument("--records", required=True)
    ap.add_argument("--out", required=True, help="measurement note to write (.md)")
    ap.add_argument("--json", help="also write the raw results here")
    ap.add_argument("--title", default="Analysis evaluation")
    ap.add_argument("--date", help="YYYY-MM-DD for the note (default today)")
    args = ap.parse_args(argv)

    labels = load_labels(args.labels)
    names = find_tracks(args.tracks) if args.tracks else None
    if not labels.ids():
        print("no labels found in", args.labels, file=sys.stderr)
        return 2
    records = {k: load_record(args.records, k) for k in labels.ids()}
    # also score songs that have a record but no label for grid stability
    for f in Path(args.records).iterdir():
        k = norm_id(f.stem if f.is_file() else f.name)
        if k not in records and (f.suffix == ".json" or f.is_dir()):
            records[k] = load_record(args.records, k)
    res = evaluate(labels, records, names)
    Path(args.out).write_text(render_note(res, args.title, args.date), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
