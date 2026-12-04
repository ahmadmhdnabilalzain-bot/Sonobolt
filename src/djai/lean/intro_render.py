"""Intros v2, PR-2: render one intro edit and gate it with the QA validator (docs/products/INTROS-V2.md rules 7-9, section 9).

``render_edit`` takes the anchor plan (``intro_anchor.plan_anchor``), the mix and the four stems and returns the edit:
the N-bar drum loop (loudness 1.0 LU under the body, last beat muted, Transition Energy FX on top), spliced into
the song at ``B_groove``; the song after the splice is the source, sample for sample. ``intro_qa.validate`` decides:
a failing Hype edit falls back to Club, a failing Club edit to Clean, a failing Clean edit is refused with the failed
checks. ``build_song`` is the file-level path behind ``djai.lean intros build``: it reads the song and its stems, writes the
edit WAV plus the QA report into its own directory, and touches nothing it reads.

Starting values only; nothing here is measured on real songs and nothing has been listened to.
"""
from __future__ import annotations

import json
import zlib
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, audio_io, fades, intro_fx, intro_loop, intro_qa
from .ears.common import to_mono

LADDER = ("hype", "club", "clean")             # Transition Energy fallback order (plan section 9)
STEM_NAMES = ("drums", "vocals", "bass")       # plus "other" or "melody"
LOW_BANDWIDTH_HZ = 16000.0                     # [mine] a source with (almost) nothing above this is band-limited
LOW_BANDWIDTH_DB = -60.0                       # [mine] "almost nothing": energy above it this far under the total
GRID_FIT_BARS = 8                              # bars from the anchor that give the target tempo (rule 7.1)


def _plain(o):
    """JSON for the numpy values the report holds."""
    return o.tolist() if isinstance(o, np.ndarray) else o.item() if isinstance(o, np.generic) else str(o)


def bandwidth_warning(mix: np.ndarray, rate: int) -> str | None:
    """``low_bandwidth`` when the source holds under -60 dB of its energy above 16 kHz (a low-bitrate MP3 or an
    upsampled file). A warning, not a refusal: the QA checks compare the edit with the same source, so the edit is still
    built; a heuristic from the spectrum, not proof of the source's history."""
    from scipy.signal import welch
    f, p = welch(np.asarray(mix, np.float64).mean(axis=1), rate, nperseg=4096)
    hi = p[f >= LOW_BANDWIDTH_HZ].sum() / (p.sum() + 1e-30)
    return "low_bandwidth" if 10 * np.log10(hi + 1e-30) < LOW_BANDWIDTH_DB else None


def _stem_files(stems_dir: Path) -> dict[str, Path] | None:
    found = {n: sorted(stems_dir.glob(f"{n}.*")) for n in (*STEM_NAMES, "other", "melody")}
    other = found["other"] or found["melody"]
    if not all(found[n] for n in STEM_NAMES) or not other:
        return None
    return {**{n: found[n][0] for n in STEM_NAMES}, "other": other[0]}


def _load_stems(files: dict[str, Path], frames: int) -> dict[str, np.ndarray]:
    out = {}
    for n, p in files.items():
        x = audio_io.load(p)
        out[n] = x[:frames] if len(x) >= frames else np.concatenate((x, np.zeros((frames - len(x), 2), np.float32)))
    return out


def _assemble(y: np.ndarray, mix: np.ndarray, vocals: np.ndarray, rate: int, entry: int, g: int, plan: dict,
              snap: bool) -> tuple[np.ndarray, float | None]:
    """The loop ``y`` (ends at ``entry``) spliced into the song, whose first groove attack is source sample ``g``; the
    vocal or mix pickup of the plan overlaid on the last bar. Returns the audio and the pickup length (s)."""
    n = entry + len(mix) - g
    loop_buf = np.zeros((n, 2), np.float32)
    loop_buf[:entry] = y[:entry]
    song = intro_loop.place(mix, n, g - entry)
    lead = fades.SPLICE_LEAD_MS
    if snap:
        lead = intro_loop.snap_lead_ms(intro_loop.lowpass(song, rate), rate, entry / rate, lead)
    out = fades.splice_at(loop_buf, song, rate, entry / rate, lead_ms=lead)
    pickup = plan.get("pickup_s")
    if not pickup:
        return out, None
    p = pickup[1] - pickup[0]
    src = mix if plan["b_groove_bar"] == 0 else vocals          # the source mix, or only the vocal before B_groove
    cf = int(round(fades.SPLICE_MS * 1e-3 * rate))
    end = int(round(entry - lead * 1e-3 * rate))
    start = entry - int(round(p * rate))
    gi = fades.crossfade_gains(cf)[1].astype(np.float32)
    w = np.zeros(n, np.float32)
    w[start:end - cf] = 1.0
    w[start:start + cf] = gi                                    # fades in ...
    w[end - cf:end] = 1.0 - gi                                  # ... and hands over to the song's own fade-in
    return out + intro_loop.place(src, n, g - entry) * w[:, None], p


def _edit_beats(grid: np.ndarray, bg: int, att_g: float, entry: int, period: int, reps: int, rate: int) -> np.ndarray:
    intro = intro_loop.PREROLL_S + np.arange(reps * 16) * (period / 16 / rate)
    song = intro_loop.beats_from_downbeats(entry / rate + (grid[bg:] - att_g))
    return np.concatenate([intro, song])


def render_edit(mix: np.ndarray, stems: dict[str, np.ndarray], rate: int, plan: dict, *, level: str = "club",
                family: str | None = None, bass_layer: bool | None = None, seed: int = 0) -> dict:
    """One edit for a ``plan_anchor`` result with ``status == "ok"`` and a loop. ``level``: the Transition Energy to try
    first; it falls back Hype -> Club -> Clean on a QA failure. ``bass_layer``: ``None`` = the family default.
    ``status`` is ``ok`` (``audio``, ``edit``, ``qa`` set), or ``refused`` with ``reason``."""
    out: dict = {"status": "refused", "reason": None, "flags": list(plan.get("flags", []))}
    drums, vocals, bass, other = (stems[k] for k in ("drums", "vocals", "bass", "other"))
    bg, n_bars = plan["b_groove_bar"], plan["n_bars"]
    grid, hit = intro_loop.downbeat_grid(drums, rate, plan["b0_s"], plan["bar_s"], n_bars)
    pick = intro_loop.pick_loop(intro_loop.score_windows(drums, vocals, other, rate, grid, hit, bg, n_bars))
    out["loop_candidates"] = pick["candidates"]
    if pick["status"] != "ok":
        out["reason"] = pick["reason"]
        return out
    win = pick["window"]
    out["loop_window"] = win.to_json()
    snap = intro_loop.wants_bass(family, vocals, rate, win, bass_layer)
    out["bass_layer"] = snap
    src = drums + intro_loop.BASS_BLEND * bass if snap else drums
    for edge in ("start_s", "end_s"):          # the loop's own attacks, measured on the material that is looped
        t = intro_loop.attack_near(to_mono(src), rate, getattr(win, edge))
        setattr(win, edge, getattr(win, edge) if t is None else t)
    target = float(np.polyfit(np.arange(GRID_FIT_BARS + 1), grid[bg:bg + GRID_FIT_BARS + 1], 1)[0])
    st = intro_loop.stretch_window(src, rate, win.start_s, win.end_s, target)
    out["stretch"] = {k: st[k] for k in ("tempo", "stretched", "engine")}
    if st["status"] != "ok":
        out["reason"] = st["reason"]
        return out
    reps = plan["intro"]["bars"] // intro_loop.BARS_PER_WINDOW
    rl = intro_loop.render_loop(st["src"], rate, st["start_s"], st["period_s"], reps, snap=snap)
    entry, period = rl["entry"], rl["period"]
    beat = period // 16
    att_g = intro_loop.attack_near(to_mono(mix), rate, float(grid[bg]))     # the song's first attack as the validator sees it
    att_g = float(grid[bg]) if att_g is None else att_g
    g = int(round(att_g * rate))
    body = mix[g:int(round(grid[min(bg + intro_loop.BODY_BARS, len(grid) - 1)] * rate))]
    lv = intro_loop.loop_level_gain(rl["loop"][rl["preroll"]:], body, rate, float(np.abs(mix).max()))
    out["level"] = {k: v for k, v in lv.items() if k not in ("status", "reason")}
    if lv["status"] != "ok":
        out["reason"] = lv["reason"]
        return out
    base = rl["loop"] * np.float32(10 ** (lv["gain_db"] / 20))
    mute_start = entry - beat - int(round(intro_loop.MUTE_GUARD_S * rate))
    bar_s = period / 4 / rate
    out["attempts"] = []
    for lvl in LADDER[LADDER.index(level):]:
        fxp = intro_fx.plan_fx(lvl, 240.0 / bar_s, family)
        y, fl = intro_fx.shape_loop(base, rate, entry, beat, mute_start, fxp["effects"])
        y = intro_loop.apply_mute(y, rate, entry, beat)
        layers = [intro_fx.riser_bus(y, rate, entry, 4 * beat, intro_fx.RISER_BARS[fxp["bpm_class"]], seed)] \
            if "riser" in fxp["effects"] else []
        y = intro_fx.post_fx(y, layers, rate, entry, 4 * beat)
        audio, p = _assemble(y, mix, vocals, rate, entry, g, plan, snap)
        # a pickup of the source mix is heard from its start, coherent with the song through the entry (the loop is
        # muted there), so the splice to judge is where it comes in; the hit after it carries the source's own edge
        hand = entry / rate - p if p and plan["b_groove_bar"] == 0 else entry / rate
        edit = intro_qa.Edit(audio, rate, 240.0 / bar_s, _edit_beats(grid, bg, att_g, entry, period, reps, rate),
                             entry / rate, rl["seams_s"] + [hand], mix[g:], None,
                             [] if p is None else [(entry / rate - p, entry / rate)])
        qa = intro_qa.validate(edit)
        out["attempts"].append({"level": lvl, "effects": fxp["effects"], "skipped": fxp["skipped"],
                                "flags": fxp["flags"] + fl, "passed": qa.passed, "failed": qa.failed})
        if qa.passed:
            out.update(status="ok", reason=None, audio=audio, edit=edit, qa=qa, level_used=lvl)
            return out
    out["reason"] = "qa_failed: " + ", ".join(qa.failed)
    out["qa"] = qa
    return out


def build_song(song: str | Path, stems_dir: str | Path, out_dir: str | Path, *, level: str = "club",
               family: str | None = None, margin: float | None = None, bass_layer: bool | None = None) -> dict:
    """``song`` + its stems (``drums|vocals|bass|other.*`` in ``stems_dir``) -> ``<stem>_edit.wav`` and ``<stem>_qa.json``
    (plus ``<stem>_qa.png``) in ``out_dir``. Reads the song, writes only there. A refusal writes the JSON alone."""
    song, stems_dir, out_dir = Path(song), Path(stems_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rep: dict = {"song": song.name, "status": "refused", "reason": None,
                 "claims": "implemented; measured on this song by the QA validator only; listening accepted: none"}
    files = _stem_files(stems_dir)
    if files is None:
        rep["reason"] = "no_stems"
    else:
        try:
            _build(song, files, out_dir, rep, level, family, margin, bass_layer)
        except Exception as exc:        # never a crash, never a silent edit: a refusal that says what failed
            rep.update(status="refused", reason=f"error: {type(exc).__name__}: {exc}")
    (out_dir / f"{song.stem}_qa.json").write_text(json.dumps(rep, indent=1, default=_plain))
    return rep


def _build(song: Path, files: dict[str, Path], out_dir: Path, rep: dict, level: str, family: str | None,
           margin: float | None, bass_layer: bool | None) -> None:
    from . import grid, intro_anchor         # deferred: Beat This and the analysis modules are heavy
    mix = audio_io.load(song)
    warn = bandwidth_warning(mix, SAMPLE_RATE)
    rep["warnings"] = [warn] if warn else []
    stems = _load_stems(files, len(mix))
    beats, downbeats = grid.estimate_beats(str(song))
    plan = intro_anchor.plan_anchor(mix, stems["drums"], stems["vocals"], SAMPLE_RATE, downbeats, family=family,
                                    margin=margin, beats=beats)
    rep["plan"] = {k: v for k, v in plan.items() if k != "qualifying"}
    if plan["status"] != "ok":
        rep["reason"] = plan["reason"]
        return
    r = render_edit(mix, stems, SAMPLE_RATE, plan, level=level, family=family, bass_layer=bass_layer,
                    seed=zlib.crc32(song.stem.encode()))
    rep.update({k: v for k, v in r.items() if k not in ("audio", "edit", "qa")})
    if "qa" in r:
        rep["qa"] = r["qa"].to_json()
    if r["status"] != "ok":
        rep["reason"] = r["reason"]
        return
    try:                                      # the PNG is a diagnostic, not a gate: its failure never refuses the edit
        rep["qa"]["png"] = intro_qa.diagnostic_png(r["edit"], r["qa"], out_dir, song.stem)
    except Exception as exc:
        rep["qa"]["png"] = None
        rep["warnings"].append(f"png_unavailable: {type(exc).__name__}")
    audio_io.save_wav(out_dir / f"{song.stem}_edit.wav", r["audio"], SAMPLE_RATE)      # last: nothing after it can refuse
    rep["status"], rep["reason"] = "ok", None


def format_build(rep: dict) -> str:
    if rep["status"] != "ok":
        return f"{rep['song']}: REFUSED {rep['reason']}" + (f"  WARNING {', '.join(rep['warnings'])}"
                                                           if rep.get("warnings") else "")
    w = rep["loop_window"]
    warn = f"  WARNING {', '.join(rep['warnings'])}" if rep.get("warnings") else ""
    return (f"{rep['song']}: edit written, level {rep['level_used']}, loop bars {w['bar']}-{w['bar'] + 4} "
            f"(total {w['total']}), QA passed; {rep['qa']['png'] or 'no PNG'}{warn}")
