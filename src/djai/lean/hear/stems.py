"""Stems view: does a separated stem sound clean, the way a listener hears a stem? (DJAI-307)

An SDR number against true stems means nothing to the owner unless something listens. This judges each separated
stem (vocals, drums, bass, melody) for three things he hears, with the mixture and, when available, the true stem as
references:

* **Audible bleed**: other instruments inside the stem (hi-hats or melody in the vocal, the vocal in the drums ...).
  Two readings: the measured leak of ``ears.stemcheck_full`` (coherence with the other stems, re the stem's level,
  with the time of the worst stretch), and a learned one: the Cnn14 AudioSet tagger, window by window, on the stem
  and on the mixture. Where the tagger still hears a foreign family (drums in a vocal stem) at a good part of the
  strength it hears it in the full mix, the bleed is taken as audible, and those windows are the worst seconds.
* **Artefacts**: musical noise (spotty quiet parts, ``stemcheck.musical_noise``, against the mixture's own), lost
  top end (a dull or lisping vocal: share above 6 kHz against the true stem, or bandwidth without one), and the old
  judge's drum findings (chopped tails, pre-echo, gating).
* **Usable on its own**: Audiobox Aesthetics production quality of the stem played alone (against the true stem's
  when given).

Every threshold is a first guess, checked only on injected faults (docs/hear/PERCEPTION.md "Stems view"): nothing
here was compared with the owner's ear. Heuristic, not a probability. Audio stays on this machine.
"""
from __future__ import annotations

import numpy as np

from ..ears import stemcheck as old
from ..ears import stemcheck_full as full
from ..ears.common import SR as ANALYSIS_RATE
from . import classes
from . import perceive as pc
from .audio import RATE, HearError, load_clip
from .words import clock, join_words, r

STEMS = ("vocals", "drums", "bass", "melody")
TARGET = {"vocals": ("vocals",), "drums": ("drums",), "bass": ("bass",),
          "melody": ("keys", "guitar", "synth", "strings", "brass_wind")}
FOREIGN = {"vocals": ("drums", "bass", "guitar", "keys", "synth", "strings", "brass_wind"),
           "drums": ("vocals", "guitar", "keys", "synth", "strings", "brass_wind"),
           "bass": ("vocals", "drums"), "melody": ("vocals", "drums")}
WIN_S, HOP_S = 5.0, 2.5
ACTIVE_DB = -35.0                # a stem window is judged when it is within 35 dB of the mixture window
BLEED_SCORE = 0.2                # the tagger hears the foreign family at least this strongly in the stem ...
BLEED_RATIO = 0.4                # ... and at least 40 % as strongly as in the full mixture
# Measured 16 Nov on BS-Roformer stems of three of his songs with injected faults (docs/hear/PERCEPTION.md): Cnn14's
# family scores stay under about 0.2 even when the "vocal stem" is the whole mixture, and drums injected into a vocal
# at -12 dB moved them by 0.01 to 0.03. So the learned bleed reading is reported but does not vote; the verdict
# rests on the measured leak, the artefact readings and Audiobox. ``LEARNED_BLEED_VOTES`` turns the vote back on
# (tests use it with a stand-in tagger).
LEARNED_BLEED_VOTES = False
LIMITS = {"bleed_share": (0.10, 0.25), "musical_noise_excess_db": (1.5, 3.0), "hf_loss_db": (3.0, 8.0),
          "pq_drop": (0.7, 1.5), "pq_alone": (5.5, 4.5), "finding": (0.2, 0.5)}

METHODS = {
    "learned_bleed": {
        "method": "DESCRIPTIVE ONLY (does not vote, see LEARNED_BLEED_VOTES): " f"Cnn14 family scores on {WIN_S:.0f} s windows every {HOP_S} s of the stem and of the mixture; a "
                  f"window bleeds audibly when a foreign family scores >= {BLEED_SCORE} in the stem and >= "
                  f"{BLEED_RATIO:.0%} of its mixture score; share of active windows that bleed",
        "limits": "the tagger is not a separation judge: quiet bleed under a loud stem is missed, and a family can be "
                  "tagged from the stem's own sound (a synth-like vocal effect reads as synth); thresholds are first "
                  "guesses checked only on injected faults"},
    "measured_leak": {
        "method": "ears.stemcheck_full.check_full (coherence of each stem with the others, 30 Hz-16 kHz, L/R/side, "
                  "validated pairs only) and the old judge's drum, vocal-floor, gating and musical-noise findings",
        "limits": "see ears.stemcheck_full.LIMITS; needs drums and vocals stems at least"},
    "artefacts": {
        "method": "musical noise: stemcheck spottiness of the stem minus the mixture's; top end: share of power "
                  "above 6 kHz against the true stem (or bandwidth without one)",
        "limits": "an MP3 mixture is spotty too (hence the difference); without a true stem a dull vocal is only "
                  "caught when its bandwidth collapses"},
    "usable_alone": {
        "method": "Audiobox Aesthetics production quality of the stem alone, up to 6 windows of 10 s, against the "
                  "true stem's when given",
        "limits": "Audiobox was trained on whole recordings, not stems; a clean acapella can score lower than a mix"},
}
VERDICT_WORDS = {
    "clean": "sounds clean enough to use on its own (by these readings; not checked by ear)",
    "bass_unjudged": "no fault in the readings that apply; bleed into or out of a bass stem is not judged",
    "under_music": "usable under other music, not on its own",
    "not_usable": "not usable: audible bleed or artefacts",
}
_FINDING_STEM = {"vocals_ridge_in_drums": "drums", "drums_sung_vs_unsung": "drums", "drums_sustained_partials": "drums",
                 "chopped_hits": "drums", "pre_echo": "drums", "melody_hit": "melody", "vocal_floor": "vocals",
                 "musical_noise": "vocals"}


def _stem_of_finding(f: dict) -> str | None:
    code = f["code"]
    if "_in_" in code and code not in _FINDING_STEM:
        return code.split("_in_")[1]
    if code in _FINDING_STEM:
        return _FINDING_STEM[code]
    for k in STEMS:
        if f.get("title", "").lower().startswith(k):
            return k
    return None


def _families(scores: np.ndarray, labels: list[str]) -> dict[str, np.ndarray]:
    members = classes.family_members(labels)
    return {fam: (scores[:, idx].max(axis=1) if idx else np.zeros(len(scores))) for fam, idx in members.items()}


def _rms_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12))


def learned_bleed(stem, mix, kind: str, model=None, truth=None) -> dict:
    """Window-by-window foreign-family scores of the stem against the mixture (and the true stem when given)."""
    spans = []
    t = 0.0
    while t + 1.0 <= stem.duration:
        spans.append((t, min(stem.duration, t + WIN_S)))
        t += HOP_S
    labels = classes.label_names(model)
    fs = _families(classes.tag_spans(stem, spans, model), labels)
    fm = _families(classes.tag_spans(mix, spans, model), labels)
    ft = _families(classes.tag_spans(truth, spans, model), labels) if truth is not None else None
    rows = []
    for i, (a, b) in enumerate(spans):
        sa, sb = int(a * RATE), int(b * RATE)
        active = _rms_db(stem.mono[sa:sb]) >= max(_rms_db(mix.mono[sa:sb]) + ACTIVE_DB, -70.0)
        fam = max(FOREIGN[kind], key=lambda f: fs[f][i])
        s, m = float(fs[fam][i]), float(fm[fam][i])
        row = {"start_s": a, "end_s": b, "active": bool(active), "family": fam, "stem_score": s, "mix_score": m,
               "target_score": float(max(fs[f][i] for f in TARGET[kind])),
               "audible": bool(active and s >= BLEED_SCORE and s >= BLEED_RATIO * max(m, 1e-3))}
        if ft is not None:
            row["truth_score"] = float(ft[fam][i])
            row["audible"] = row["audible"] and s >= row["truth_score"] + 0.1     # the true stem has it too: not bleed
        rows.append(row)
    act = [x for x in rows if x["active"]]
    share = float(np.mean([x["audible"] for x in act])) if act else 0.0
    worst = sorted([x for x in act if x["audible"]], key=lambda x: -(x["stem_score"] / max(x["mix_score"], 0.05)))[:3]
    return {"windows": len(rows), "active_windows": len(act), "bleed_share": share,
            "worst": [{"start_s": r(x["start_s"], 1), "end_s": r(x["end_s"], 1), "family": x["family"],
                       "stem_score": r(x["stem_score"], 3), "mix_score": r(x["mix_score"], 3)} for x in worst],
            "foreign_score_mean": r(float(np.mean([x["stem_score"] for x in act])) if act else None, 3)}


def _hf_share_db(x: np.ndarray) -> float:
    spec = np.abs(np.fft.rfft(x.astype(np.float64) * np.hanning(len(x)))) ** 2 if len(x) < 2 ** 20 else None
    if spec is None:                      # long input: Welch
        from scipy.signal import welch
        f, p = welch(x, RATE, nperseg=8192)
    else:
        f, p = np.fft.rfftfreq(len(x), 1 / RATE), spec
    share = 10 * np.log10((p[f >= 6000].sum() + 1e-20) / (p[f >= 30].sum() + 1e-20))
    return float(max(share, -60.0))          # below -60 dB there is no top end left to lose


def _aes_pq(clip, aes) -> float | None:
    if aes is None:
        return None
    vals = [aes(clip.part(a, b).at(pc.AES_RATE))["PQ"] for a, b in pc.window_spans(clip.duration, 6)]
    return float(np.mean(vals)) if vals else None


def _grade(value, lim, higher_is_worse=True):
    """0 below warn, 1 at warn, 2 at fail (for 'pq_alone' lower is worse)."""
    if value is None:
        return 0
    warn, fail = lim
    if higher_is_worse:
        return 2 if value >= fail else 1 if value >= warn else 0
    return 2 if value <= fail else 1 if value <= warn else 0


def judge_stems(mix, stems: dict, *, truth: dict | None = None, rate: int | None = None, start: float | None = None,
                end: float | None = None, names: bool = False, aes_model=None, tagger_model=None) -> dict:
    """Per stem: verdict words, scores, reasons and worst seconds. ``stems`` maps vocals/drums/bass/melody (other
    names are summed into melody) to a path or audio; ``truth`` the same for true stems. ``aes_model`` and
    ``tagger_model`` (a callable mono32k -> 527 scores with ``labels``) replace the installed models, for tests."""
    if not stems:
        raise HearError("No stems given.")
    mixc = load_clip(mix, rate, start=start, end=end, names=names, label="mixture")
    st = {}
    for k, v in stems.items():
        key = k if k in ("vocals", "drums", "bass") else "melody"
        c = load_clip(v, rate, start=start, end=end, label=key)
        if key in st:
            m = min(len(st[key]), len(c.stereo))
            st[key] = st[key][:m] + c.stereo[:m]
        else:
            st[key] = c.stereo
    n = min(len(mixc.stereo), *(len(v) for v in st.values()))
    mixc = load_clip(mixc.stereo[:n], RATE, label="mixture")
    sc = {k: load_clip(v[:n], RATE, label=k) for k, v in st.items()}
    tc = None
    if truth:
        tc = {}
        for k, v in truth.items():
            key = k if k in ("vocals", "drums", "bass") else "melody"
            c = load_clip(v, rate, start=start, end=end, label=key)
            arr = c.stereo[:n]
            tc[key] = arr if key not in tc else tc[key] + arr
        tc = {k: load_clip(np.pad(v, ((0, n - len(v)), (0, 0))), RATE, label=k) for k, v in tc.items()}

    avail = pc.availability(aes_model, tagger_model)
    unavailable = [{"field": f"learned:{k}", "why": why} for k, (ok, why) in avail.items() if not ok]
    aes = pc.get_aesthetics(aes_model) if avail["aesthetics"][0] else None
    tag_model = tagger_model
    cnn_ok = avail["cnn14"][0]

    measured = None
    if "drums" in sc and "vocals" in sc:
        rep = full.check_full(mixc.stereo, {k: v.stereo for k, v in sc.items()}, RATE,
                              truth={k: v.stereo for k, v in tc.items()} if tc and "drums" in tc and "vocals" in tc
                              else None)
        measured = rep
    else:
        unavailable.append({"field": "measured_leak", "why": "the measured leak needs at least drums and vocals stems"})

    mix_mn = old.musical_noise(old.resample(mixc.mono, RATE, ANALYSIS_RATE))["spottiness_db"]
    out = {}
    for k, c in sc.items():
        reasons, worst, grades, scores = [], [], [], {}
        # learned bleed
        if cnn_ok:
            lb = learned_bleed(c, mixc, k, tag_model, tc.get(k) if tc else None)
            scores["bleed_share"] = r(lb["bleed_share"], 3)
            scores["learned_bleed"] = lb
            if LEARNED_BLEED_VOTES:
                g = _grade(lb["bleed_share"], LIMITS["bleed_share"])
                grades.append(g)
                if g:
                    fams = sorted({w["family"] for w in lb["worst"]})
                    reasons.append(f"the tagger hears {join_words(fams)} in {lb['bleed_share']:.0%} of the {k} stem's "
                                   "active windows, nearly as clearly as in the full mix")
                worst += [{"start_s": w["start_s"], "end_s": w["end_s"],
                           "what": f"{w['family']} audible in the {k} stem (tag {w['stem_score']:.2f}, mix "
                                   f"{w['mix_score']:.2f})"} for w in lb["worst"]]
        # measured findings for this stem
        if measured:
            fds = [f for f in measured["findings"] if _stem_of_finding(f) == k]
            top = max((f["effective_severity"] for f in fds), default=0.0)
            scores["measured_worst_severity"] = r(top, 3)
            g = _grade(top, LIMITS["finding"])
            grades.append(g)
            for f in sorted(fds, key=lambda f: -f["effective_severity"])[:3]:
                if f["effective_severity"] >= LIMITS["finding"][0]:
                    reasons.append(f["note"].rstrip("."))
                if f.get("time_s") is not None:
                    worst.append({"start_s": r(f["time_s"], 1), "end_s": None, "what": f["title"]})
            scores["measured_leak_db"] = {p: v.get("scored_db") for p, v in measured["leak"].items()
                                          if p.endswith(f"_in_{k}")}
        # artefacts
        if k in ("vocals", "melody"):
            mn = old.musical_noise(old.resample(c.mono, RATE, ANALYSIS_RATE))["spottiness_db"]
            if mn is not None and mix_mn is not None:
                ex = mn - mix_mn
                scores["musical_noise_excess_db"] = r(ex, 2)
                g = _grade(ex, LIMITS["musical_noise_excess_db"])
                grades.append(g)
                if g:
                    reasons.append(f"spotty, watery quiet parts (musical noise {ex:+.1f} dB over the mixture's)")
        hf = _hf_share_db(c.mono)
        scores["top_end_share_db"] = r(hf, 1)
        if tc and k in tc:
            loss = _hf_share_db(tc[k].mono) - hf
            scores["hf_loss_db"] = r(loss, 2)
            g = _grade(loss, LIMITS["hf_loss_db"])
            grades.append(g)
            if g:
                reasons.append(f"dull: {loss:.1f} dB less top end (above 6 kHz) than the true stem")
        # usable alone
        pq = _aes_pq(c, aes)
        if pq is not None:
            scores["production_quality"] = r(pq, 2)
            if tc and k in tc:
                pq_t = _aes_pq(tc[k], aes)
                scores["production_quality_truth"] = r(pq_t, 2)
                drop = pq_t - pq
                g = _grade(drop, LIMITS["pq_drop"])
                if g:
                    reasons.append(f"learned production quality {drop:.1f} below the true stem's ({pq:.1f} vs {pq_t:.1f})")
            else:
                g = _grade(pq, LIMITS["pq_alone"], higher_is_worse=False)
                if g:
                    reasons.append(f"learned production quality alone only {pq:.1f} of 10")
            grades.append(g)
        worst_g = max(grades, default=0)
        verdict = "not_usable" if worst_g >= 2 else "under_music" if worst_g == 1 else "clean"
        if not grades:
            verdict = "cannot_judge"
        if k == "bass" and verdict == "clean":
            verdict = "bass_unjudged"           # ears.stemcheck_full reports bass pairs but never scores them
        shift = float(start or 0.0)             # times in the caller's clock, not the crop's
        worst = [{**w, "start_s": None if w["start_s"] is None else r(w["start_s"] + shift, 1),
                  "end_s": None if w.get("end_s") is None else r(w["end_s"] + shift, 1)} for w in worst]
        entry = {"verdict": verdict, "verdict_words": VERDICT_WORDS.get(verdict, "nothing could be read"),
                 "reasons": reasons, "worst_seconds": sorted(worst, key=lambda w: w["start_s"] or 0.0)[:5],
                 "scores": scores}
        if measured and measured.get("truth") and k in measured["truth"]:
            t = measured["truth"][k]
            entry["truth"] = {"sdr_db": t.get("sdr_db"), "bleedless": t.get("bleedless"),
                              "fullness": t.get("fullness"), "interference_db": t.get("interference_db")}
        out[k] = entry
    res = {"kind": "stems", "source": {"name": mixc.name, "duration_s": r(mixc.duration, 2)},
           "label": "HEURISTIC: readings and first-guess thresholds checked on injected faults only; not the "
                    "owner's ear and not probabilities",
           "stems": out, "set": {"score_full": measured["score_full"], "verdict": measured["verdict"]} if measured
           else None, "unavailable": unavailable, "methods": METHODS, "limits_used": LIMITS}
    res["summary"] = summary(res)
    return res


def summary(res: dict) -> str:
    parts = []
    for k, e in res["stems"].items():
        s = f"{k.capitalize()}: {e['verdict_words']}"
        if e["reasons"]:
            s += " (" + "; ".join(e["reasons"][:2]) + ")"
        ws = [w for w in e["worst_seconds"] if w["start_s"] is not None]
        if ws and e["verdict"] != "clean":
            s += f"; listen at {clock(ws[0]['start_s'])}"
        parts.append(s + ".")
    if res["unavailable"]:
        parts.append("Not available: " + join_words(sorted({u["field"] for u in res["unavailable"]})) + ".")
    parts.append("Heuristic readings, not the owner's ear.")
    return " ".join(parts)
