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

from . import SAMPLE_RATE, audio_io, fades, intro_fx, intro_loop, intro_pick, intro_qa, intro_scratch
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


def _choose(mix, stems, rate, plan, sections, att_g, bar_s, base, first_attack, beat, stretched, family=None) -> dict:
    """The picker's decision with its four signals, the guardrails applied: no snare roll unless the loop's snare has a crest
    factor over 4.0 (else the HPF sweep), no bass drop-out on a stretched loop (the bass is not stretched). Also carries
    the ``hook`` (vocal span for the echo throw) and the ``snare`` slice, which the report leaves out."""
    sig = intro_pick.signals(mix, stems["vocals"], stems["bass"], stems["other"], rate, entry_s=att_g, bar_s=bar_s,
                             sections=sections, flags=[f for f in plan.get("flags", [])], family=family)
    p = intro_pick.pick(sig)
    p = {**p, "signals": sig, "effects": list(p["effects"]), "guardrails": []}
    snare = intro_fx.snare_slice(base, rate, beat, first_attack)
    if "snare_roll" in p["effects"] and (snare is None or snare[1] <= intro_fx.CREST_MIN):
        p["effects"] = [e for e in p["effects"] if e != "snare_roll"] + ["hp_sweep"]
        p["guardrails"].append(f"snare crest {None if snare is None else round(snare[1], 2)} <= {intro_fx.CREST_MIN:g}: "
                               "HPF sweep instead of the roll")
    if "bass_dropout" in p["effects"] and stretched:
        p["effects"].remove("bass_dropout")
        p["guardrails"].append("loop is stretched: no bass drop-out")
    sl = None
    if "scratch" in p["effects"]:
        src = stems["vocals"] if sig["scratch"]["source"] == "vocals" else stems["other"]
        sl = intro_scratch.cut_slice(src, rate, int(round(att_g * rate)), int(round(bar_s / 4 * rate)))
        if sl is None:
            p["effects"].remove("scratch")
            p["guardrails"].append("no transient to slice at B_first: no scratch")
    hook = None
    if sections and sections.get("chorus1_s") is not None:
        v0 = sections.get("verse_s") or 0.0
        h = intro_fx.find_hook(stems["vocals"], rate, int(round(bar_s / 4 * rate)),
                               (int(v0 * rate), int(sections["chorus1_s"] * rate)))
        hook = h
    return {**p, "hook": hook, "snare": None if snare is None else snare[0], "slice": sl}


def render_edit(mix: np.ndarray, stems: dict[str, np.ndarray], rate: int, plan: dict, *, level: str = "club",
                family: str | None = None, bass_layer: bool | None = None, seed: int = 0,
                sections: dict | None = None) -> dict:
    """One edit for a ``plan_anchor`` result with ``status == "ok"`` and a loop. ``level``: the Transition Energy to try
    first; it falls back Hype -> Club -> Clean on a QA failure. ``bass_layer``: ``None`` = the family default.
    ``sections``: ``{"chorus1_s", "verse_s"}`` in source seconds (from the analysis record; None = unknown, the rules that
    need chorus 1 do not fire). ``status`` is ``ok`` (``audio``, ``edit``, ``qa`` set), or ``refused`` with ``reason``."""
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
    gain = np.float32(10 ** (lv["gain_db"] / 20))
    base = rl["loop"] * gain
    mute_start = entry - beat - int(round(intro_loop.MUTE_GUARD_S * rate))
    bar_s = period / 4 / rate
    out["pick"] = chosen = _choose(mix, stems, rate, plan, sections, att_g, target, base, rl["preroll"], beat,
                                   st["stretched"], family)
    hook, snare, sl = chosen.pop("hook"), chosen.pop("snare"), chosen.pop("slice")
    out["attempts"] = []
    for lvl in LADDER[LADDER.index(level):]:
        effects = intro_pick.effects_for(lvl, chosen, hook=hook is not None)
        y, fl = intro_fx.shape_loop(base, rate, entry, beat, mute_start, effects)
        if "bass_dropout" in effects:
            bl = intro_loop.render_loop(bass, rate, st["start_s"], st["period_s"], reps)["loop"] * gain
            y = intro_fx.bass_dropout(y, bl, rate, entry, beat, mute_start)
        if "scratch" in effects:
            y = intro_scratch.thin_drums(y, rate, entry, beat, mute_start)
        y = intro_loop.apply_mute(y, rate, entry, beat)
        layers = []
        if "scratch" in effects:
            layers.append(intro_scratch.scratch_layer(sl, y, rate, entry, beat))
        if "riser" in effects:
            layers.append(intro_fx.riser_layer(y, rate, entry, beat, seed))
        if "snare_roll" in effects:
            layers.append(intro_fx.snare_roll_layer(snare, rate, entry, beat))
        if "suck_back" in effects:
            quiet = intro_pick.level_db(vocals[g:g + beat]) < intro_fx.FLOOR_DBFS
            layers.append(intro_fx.suck_back_layer((other if quiet else vocals)[g:g + beat], rate, entry, beat))
        if "vocal_echo" in effects:
            layers.append(intro_fx.echo_layer(vocals[hook[0]:hook[1]], rate, entry, beat, 240.0 / bar_s))
        y = intro_fx.post_fx(y, layers, rate, entry)
        audio, p = _assemble(y, mix, vocals, rate, entry, g, plan, snap)
        # a pickup of the source mix is heard from its start, coherent with the song through the entry (the loop is
        # muted there), so the splice to judge is where it comes in; the hit after it carries the source's own edge
        hand = entry / rate - p if p and plan["b_groove_bar"] == 0 else entry / rate
        edit = intro_qa.Edit(audio, rate, 240.0 / bar_s, _edit_beats(grid, bg, att_g, entry, period, reps, rate),
                             entry / rate, rl["seams_s"] + [hand], mix[g:], None,
                             [] if p is None else [(entry / rate - p, entry / rate)])
        qa = intro_qa.validate(edit)
        out["attempts"].append({"level": lvl, "effects": effects, "flags": fl, "passed": qa.passed,
                                "failed": qa.failed})
        if qa.passed:
            out.update(status="ok", reason=None, audio=audio, edit=edit, qa=qa, level_used=lvl)
            return out
    out["reason"] = "qa_failed: " + ", ".join(qa.failed)
    out["qa"] = qa
    return out


def sections_from_record(rec: dict) -> dict | None:
    """``{"chorus1_s", "verse_s"}`` in seconds from an analysis record (``analyze.py``): the start of its first chorus
    occurrence and of the first vocal bar, through the record's bar times. None when the record has no chorus."""
    occ = (rec.get("chorus") or {}).get("occurrences") or []
    bars = rec.get("grid", {}).get("bars") or []
    if not occ or occ[0]["start_bar"] >= len(bars):
        return None
    cue = rec.get("first_vocal_bar")
    return {"chorus1_s": float(bars[occ[0]["start_bar"]]),
            "verse_s": float(bars[cue]) if cue is not None and cue < len(bars) else 0.0}


def _run_analysis(song: Path, work: Path) -> dict:
    """The existing analysis entry point (``analyze.analyze``: stems, ASR, chorus search; cached as ``work/analysis.json``)."""
    from .analyze import analyze         # deferred: it pulls the whole analysis stack
    return analyze(song, work)


def find_sections(song: Path, stems_dir: Path, out_dir: Path, analysis: str | Path | None) -> tuple[dict | None, str | None]:
    """The chorus position for the picker: the ``--analysis`` file, else the song's cached record (``stems_dir/analysis.json``
    or the one a former run cached in ``out_dir``), else a fresh ``analyze.analyze`` cached in ``out_dir``. Returns
    ``(sections, None)`` or ``(None, "no_sections: <why>")``: the report then says ``pick_degraded`` and the rules that need
    chorus 1 do not fire."""
    cached = out_dir / f"{song.stem}_analysis"
    for path in ([Path(analysis)] if analysis else [stems_dir / "analysis.json", cached / "analysis.json"]):
        if path.exists():
            sec = sections_from_record(json.loads(path.read_text()))
            return (sec, None) if sec else (None, f"no_sections: {path.name} holds no chorus")
    if analysis:
        return None, f"no_sections: {analysis} not found"
    try:
        sec = sections_from_record(_run_analysis(song, cached))
    except Exception as exc:
        return None, f"no_sections: analysis failed ({type(exc).__name__}: {exc})"
    return (sec, None) if sec else (None, "no_sections: the analysis found no chorus")


def build_song(song: str | Path, stems_dir: str | Path, out_dir: str | Path, *, level: str = "club",
               family: str | None = None, margin: float | None = None, bass_layer: bool | None = None,
               analysis: str | Path | None = None) -> dict:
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
            _build(song, files, out_dir, rep, level, family, margin, bass_layer, analysis)
        except Exception as exc:        # never a crash, never a silent edit: a refusal that says what failed
            rep.update(status="refused", reason=f"error: {type(exc).__name__}: {exc}")
    (out_dir / f"{song.stem}_qa.json").write_text(json.dumps(rep, indent=1, default=_plain))
    return rep


def _build(song: Path, files: dict[str, Path], out_dir: Path, rep: dict, level: str, family: str | None,
           margin: float | None, bass_layer: bool | None, analysis: str | Path | None) -> None:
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
    sections, why = find_sections(song, files["drums"].parent, out_dir, analysis)
    if why:
        rep["pick_degraded"] = why
    r = render_edit(mix, stems, SAMPLE_RATE, plan, level=level, family=family, bass_layer=bass_layer,
                    seed=zlib.crc32(song.stem.encode()),
                    sections=sections)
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
