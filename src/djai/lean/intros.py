"""``python -m djai.lean.cli intros SONGS... --work WORK/tracks --out OUT``

Per song: ``cli.build_deck(last=True, outro=False, style="chorus")`` = an 8-bar intro (the
song's own native passage when it has a usable one, else the generated bed) followed by the
whole ORIGINAL song, one uniform gain to ``CEILING_DBTP`` (no compression, no limiting; the
same rule as ``cli.prepare_all``), a 320 kbps MP3 ``<stem>_with_intro.mp3`` and a report row.
``intros_report.json`` / ``intros_report.md`` hold every song, refusals included.

The numbers are engineering checks of the engine's own measurements, not a listening test.
The pure helpers (``intro_row``, ``render_markdown``) take plain dicts, so they are unit-testable
without audio.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE
from .audio_io import encode_mp3, save_wav, true_peak_dbtp, write_json
from .confirmed import load_confirmed
from .intro_flags import FLAGS, refused_flags, scenario_flags, tail_silence_s

log = logging.getLogger("djai.lean.intros")

CEILING_DBTP = -3.0          # the one uniform gain target (as cli.prepare_all)
START_FADE_MS = 6.0          # raised-cosine fade-in on the exported file only: the intro bed and a native passage start
                             # mid-waveform (first sample up to -0.4), which would click at the first frame (DJAI-322)
QUALITY_KEYS = ("intro_join_db", "beat_ok", "irregular_beats", "downbeat_at_cue_ms", "vocal_after_intro_s",
                "bed_vocal_bleed_db", "grid_regular")
HEADER = ("Intros report: engineering checks of the engine's own measurements, not a listening test. "
          "Nothing here says the intros sound good; thresholds are uncalibrated heuristics.")
LEGEND = [
    "**kind**: native = the song's own instrumental passage (plus loop-phase fill bars when it is shorter than 8 bars); "
    "generated = the engine's drums+bass bed.",
    "**passage / fill / loop**: bars of the song's own passage, bars filled by looping it, loop length in bars.",
    "**kicks found / added**: intro bars (0-7) that already had a kick / got the song's own kick layer.",
    "**seam**: fill -> passage join, jump excess dB / 4 kHz click dB / loop similarity (audible = refused).",
    "**pickup**: a word or syllable in the last half bar before the entry, kept as it is.",
    "**join dB**: intro level against the first bars of the song; **beat ok / downbeat ms**: beat tracker re-check at the cue.",
    "**first vocal in source (s)**: where the first vocal (the cue) sits in the ORIGINAL recording; "
    "**vocal enters in file at (s)**: where it enters in the output file (after the 8-bar intro).",
    "**gain**: the single master gain that brought the true peak to the ceiling.",
    "**skipped**: why a native intro was not used (the generated intro then runs on the analysis cue).",
]


def _round(v):
    return round(v, 2) if isinstance(v, float) else v


def fade_in(pcm: np.ndarray, rate: int, ms: float = START_FADE_MS) -> np.ndarray:
    """A copy of ``pcm`` whose first ``ms`` milliseconds rise from silence on a raised-cosine curve. Only the start of
    the exported file is touched; the input array is not modified."""
    n = min(len(pcm), max(1, int(round(rate * ms / 1000.0))))
    out = np.array(pcm, dtype=np.float32, copy=True)
    ramp = (0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n)).astype(np.float32)
    out[:n] *= ramp[:, None] if out.ndim == 2 else ramp
    return out


def native_summary(n: dict) -> dict:
    """The native-intro numbers worth a report line (a copy of ``deck.info['native_intro']``)."""
    seam = n.get("seam") or {}
    pk = n.get("pickup") or {}
    return {"start_bar": n.get("start_bar"), "end_bar": n.get("end_bar"), "start_s": n.get("start_s"),
            "end_s": n.get("end_s"), "passage_bars": n.get("passage_bars"), "fill_bars": n.get("fill_bars"),
            "loop_bars": n.get("loop_bars"), "loop_source": n.get("loop_source"),
            "kick_bars_found": n.get("kick_bars_found"), "kick_bars_added": n.get("kick_bars_added"),
            "kick_reference_bar": n.get("kick_reference_bar"), "kick_loop_bars": n.get("kick_loop_bars"),
            "dropped_s": n.get("dropped_s"),
            "seam": ({k: seam.get(k) for k in ("mode", "seam_bar", "seam_jump_excess_db", "seam_click_db",
                                               "loop_copy_similarity", "audible")} if seam else None),
            "pickup_ms": pk.get("ms"), "effective_cue": (n.get("cue") or {}).get("effective_cue"),
            "analysis_cue": (n.get("cue") or {}).get("analysis_cue")}


def intro_row(song: str, info: dict, *, bpm: float, intro_s: float | None, total_s: float, gain_db: float,
              warnings: list[str] | None = None) -> dict:
    """One report row from ``deck.info`` (pure). ``intro_s``: the output position of the vocal entry
    (end of the 8-bar intro); ``first_vocal_source_s``: the first vocal's time in the source recording."""
    q = info.get("quality") or {}
    kind = info.get("intro_kind")
    row = {"song": song, "status": "ok", "bpm": round(float(bpm), 2), "intro_kind": kind,
           "vocal_enters_at_s": None if intro_s is None else round(intro_s, 3), "total_s": round(total_s, 2),
           "cue_bar": info.get("cue_bar"), "first_vocal_source_s": _round(info.get("first_vocal_s")),
           "master_gain_db": round(gain_db, 2),
           "quality": {k: _round(q[k]) for k in QUALITY_KEYS if k in q}}
    if kind == "native":
        row["native"] = native_summary(info.get("native_intro") or {})
    else:
        row["native_intro_skipped"] = info.get("native_intro_skipped")
        if info.get("native_intro_cue"):
            row["native_intro_cue"] = info["native_intro_cue"]
    rz = info.get("intro_riser")
    row["riser"] = ({k: rz.get(k) for k in ("kind", "riser_peak_rel_db", "peak_rel_db", "song_peak_db", "end_frame",
                                            "pickup_masked", "lowered_for_pickup")} if rz else None)
    row["warnings"] = list(warnings or [])
    return row


_PATH = re.compile(r"(?:[A-Za-z]:)?[\\/](?:[^\s'\"\\/:]+[\\/])+([^\s'\"\\/:]+)")


def safe_reason(exc: BaseException) -> str:
    """Exception type + a message with absolute paths cut to file names; a failed ffmpeg run reports only
    that it failed (its command line is never copied into a report)."""
    if isinstance(exc, subprocess.CalledProcessError):
        return f"{type(exc).__name__}: ffmpeg failed (exit {exc.returncode})"
    msg = _PATH.sub(r"\1", " ".join(str(exc).split()))
    return f"{type(exc).__name__}: {msg[:200]}"


def refused_row(song: str, exc: BaseException | str) -> dict:
    reason = exc if isinstance(exc, str) else safe_reason(exc)
    return with_flags({"song": song, "status": "refused", "reason": reason}, refused_flags(reason))


def with_flags(row: dict, flags: list[dict]) -> dict:
    """``row`` plus ``flags`` (names), ``flag_details`` (the full records) and ``proposed_first_vocal_s`` when a flag has one."""
    row["flags"] = [f["flag"] for f in flags]
    row["flag_details"] = flags
    prop = next((f["proposed_first_vocal_s"] for f in flags if f.get("proposed_first_vocal_s") is not None), None)
    if prop is not None:
        row["proposed_first_vocal_s"] = prop
    return row


def summarize(rows: list[dict]) -> dict:
    """The batch summary: ``{songs, ok, refused, by_flag: {flag: [song names]}}`` (pure)."""
    by_flag: dict[str, list[str]] = {}
    for r in rows:
        for f in r.get("flags") or []:
            by_flag.setdefault(f, []).append(r["song"])
    return {"songs": len(rows), "ok": sum(r["status"] == "ok" for r in rows),
            "refused": sum(r["status"] != "ok" for r in rows), "by_flag": by_flag}


def _details(row: dict) -> list[dict]:
    """The flag records of a row; rows from an older report have names only: the catalogue fills in the rest."""
    if row.get("flag_details"):
        return row["flag_details"]
    return [{"flag": f, "rule": FLAGS.get(f, {}).get("rule"), "why": "",
             "severity": FLAGS.get(f, {}).get("severity", "info")} for f in row.get("flags") or []]


def scenarios_markdown(rows: list[dict]) -> list[str]:
    """'Scenarios in this batch' table and the list of songs that need a person or the confirming agent (pure)."""
    s = summarize(rows)
    lines = ["", "## Scenarios in this batch", "",
             f"{s['songs']} songs: {s['ok']} ok, {s['refused']} refused. Flags are evidence or proposals, not verdicts.",
             "", "| flag | count | songs | meaning | rule |", "|---|---|---|---|---|"]
    for flag, names in sorted(s["by_flag"].items(), key=lambda kv: (-len(kv[1]), kv[0])):
        spec = FLAGS.get(flag, {})
        lines.append(f"| {flag} | {len(names)} | {_cell(', '.join(names))} | {_cell(spec.get('meaning', ''))} | "
                     f"{_cell(spec.get('rule') or '-')} |")
    lines += ["", "## Needs a person or the confirming agent", ""]
    need = []
    for r in rows:
        checks = [f for f in _details(r) if f.get("severity") == "check"]
        if checks:
            prop = r.get("proposed_first_vocal_s")
            need.append(f"- {_cell(r['song'])}: " + ", ".join(f["flag"] for f in checks)
                        + (f"; proposed first vocal {prop} s (not applied)" if prop is not None else ""))
    lines += need or ["- none"]
    return lines


def _cell(v) -> str:
    """A table cell: never breaks the table (pipes escaped, newlines flattened)."""
    return "" if v is None else " ".join(str(v).split()).replace("|", "\\|")


def render_markdown(rows: list[dict], *, native: bool, riser: bool) -> str:
    """The plain-English report (pure): header, one line per song, legend."""
    lines = [f"# {HEADER}", "",
             f"Settings: native intro {'on' if native else 'off'}, riser {'on' if riser else 'off'}, "
             f"ceiling {CEILING_DBTP:g} dBTP.", "",
             "| song | status | kind | BPM | vocal enters in file at (s) | total s | first vocal in source (s) | passage | fill | loop | kicks found / added | "
             "seam | pickup ms | join dB | beat ok | downbeat ms | gain dB | skipped / reason | warnings |",
             "|" + "---|" * 19]
    for r in rows:
        if r["status"] != "ok":
            lines.append(f"| {_cell(r['song'])} | REFUSED |" + " |" * 15 + f" {_cell(r.get('reason', ''))} | |")
            continue
        n, q = r.get("native") or {}, r.get("quality") or {}
        seam = n.get("seam") or {}
        seam_txt = (f"{seam.get('mode')} {seam.get('seam_jump_excess_db')} / {seam.get('seam_click_db')} / "
                    f"{seam.get('loop_copy_similarity')}") if seam else ""
        kicks = f"{n.get('kick_bars_found')} / {n.get('kick_bars_added')}" if n else ""
        lines.append("| " + " | ".join(_cell(v) for v in (
            r["song"], "ok", r["intro_kind"], r["bpm"], r["vocal_enters_at_s"], r["total_s"], r["first_vocal_source_s"],
            n.get("passage_bars"), n.get("fill_bars"), n.get("loop_bars"), kicks, seam_txt, n.get("pickup_ms"),
            q.get("intro_join_db"), "yes" if q.get("beat_ok") else ("NO" if "beat_ok" in q else ""),
            q.get("downbeat_at_cue_ms"), r["master_gain_db"], r.get("native_intro_skipped"),
            "; ".join(r.get("warnings") or []) or "-")) + " |")
        rz = r.get("riser")
        if rz:
            lines.append(f"|  | riser | {rz.get('kind')} | {rz.get('riser_peak_rel_db')} dB re song peak |" + " |" * 15)
    lines += scenarios_markdown(rows)
    lines += ["", "## Legend", ""] + [f"- {t}" for t in LEGEND]
    return "\n".join(lines) + "\n"


def _previous_rows(out: Path) -> dict[str, dict]:
    """Rows with status ok of the previous ``intros_report.json`` in ``out``, by song name (empty when unreadable)."""
    try:
        data = json.loads((out / "intros_report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {r["song"]: r for r in data if isinstance(r, dict) and "song" in r and r.get("status") == "ok"}


def console_summary(summary: dict) -> str:
    """A few lines for the console: counts per flag."""
    lines = [f"intros: {summary['songs']} songs, {summary['ok']} ok, {summary['refused']} refused"]
    lines += [f"  {f}: {len(names)}" for f, names in sorted(summary["by_flag"].items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    return "\n".join(lines)


def _has_confirmed(work: Path) -> bool:
    try:
        return load_confirmed(work) is not None
    except ValueError:
        return True          # a malformed file is an error elsewhere; here it only means "someone confirmed something"


def run_intros(songs: list[Path], work: Path, out: Path, *, native: bool = True, riser: bool = False,
               keep_wav: bool = False, rate: int = SAMPLE_RATE, ceiling: float = CEILING_DBTP,
               resume: bool = False) -> list[dict]:
    """Build, gain, encode and report every song; one failure never stops the others.

    ``resume``: a song whose ``<stem>_with_intro.mp3`` AND a previous report row with status ok already exist in
    ``out`` is skipped and its old row is merged into the new report. This trusts the previous row: it does not
    re-check the audio, and it does not notice that the song, its ``confirmed.json`` or the code changed since."""
    from . import cli          # deferred: cli imports this module for its subcommand

    out.mkdir(parents=True, exist_ok=True)
    previous = _previous_rows(out) if resume else {}
    rows = []
    seen: dict[str, str] = {}
    for s in songs:
        if s.stem in seen:                # the outputs are named after the stem: a second one would overwrite the first
            rows.append(refused_row(s.name, f"duplicate file stem '{s.stem}' (same output name as {seen[s.stem]}): "
                                            "rename it or run it separately"))
            continue
        seen[s.stem] = s.name
        wav, mp3 = out / f"{s.stem}_with_intro.wav", out / f"{s.stem}_with_intro.mp3"
        if s.name in previous and mp3.exists():
            rows.append(previous[s.name])
            log.info("%s: kept from the previous report (--resume)", s.name)
            continue
        try:
            deck, rec = cli.build_deck(s, work / s.stem, last=True, outro=False, style="chorus",
                                       native_intro=native, intro_riser=riser)
            try:
                pcm = fade_in(deck.mix, rate)
                save_wav(wav, pcm, rate)
                gain = ceiling - true_peak_dbtp(wav)             # one uniform gain, as cli.prepare_all
                save_wav(wav, pcm * np.float32(10 ** (gain / 20)), rate)
                bf = deck.bar_frames
                q = deck.info.get("quality") or {}
                row = intro_row(s.name, deck.info, bpm=deck.bpm, intro_s=bf[8] / rate if len(bf) > 8 else None,
                                total_s=len(deck.mix) / rate, gain_db=gain,
                                warnings=cli.edit_warnings({k: q[k] for k in ("bed_vocal_bleed_db", "grid_regular")
                                                            if k in q}))
                info = {**deck.info, "tail_silence_s": tail_silence_s(deck.mix, rate)}
                with_flags(row, scenario_flags(info, rec or None, has_confirmed=_has_confirmed(work / s.stem)))
                encode_mp3(wav, mp3)
            except BaseException:
                mp3.unlink(missing_ok=True)                      # no partial MP3 left behind
                raise
            finally:
                if not keep_wav:
                    wav.unlink(missing_ok=True)                  # no 80 MB WAV left behind
        except Exception as exc:          # every refusal stays in the report
            log.exception("%s: intro failed", s.name)
            row = refused_row(s.name, exc)
        rows.append(row)
        log.info("%s", json.dumps(row, ensure_ascii=False, default=str))
    summary = summarize(rows)
    write_json(out / "intros_report.json", [*rows, {"summary": summary}])
    (out / "intros_report.md").write_text(render_markdown(rows, native=native, riser=riser), encoding="utf-8")
    log.info("%s", console_summary(summary))
    return rows
