"""The ears' verdict on a mix: the internal record kept in job.json, and the summary the client may see."""
from __future__ import annotations

from .settings import Settings
from .util import fmt_time

LYRIC_CRITICS = ("phrase", "phrase_start")     # their notes quote sung words and lines

# what each critic listens for, in words a client understands
QUALITY_TOPICS = {
    "beats": "the beats of two songs drift slightly apart during a blend",
    "phrase": "a cut lands a little off the beat or clips a word",
    "clash": "two songs' vocals or basslines overlap for a moment",
    "levels": "the volume changes noticeably between songs",
    "fx": "a transition effect is louder or quieter than ideal",
    "intro": "an intro does not sound fully clean",
    "transition": "a transition does not flow musically from one song to the next",
    "learned": "the overall sound could be cleaner",
}
QUALITY_METHOD = ("Checked automatically by our listening software; the rating is an estimate, "
                  "not a human listening test.")
TOP_FINDINGS = 5


def review_from_critique(rep: dict, now: float) -> dict:
    """Internal record of one ``ears.critique`` report (kept in job.json, not served),
    without the notes that quote lyrics (those stay in ``work/critic``)."""
    fd = [{**f, "note": f.get("title")} if f.get("critic") in LYRIC_CRITICS else f
          for f in rep.get("findings") or []]
    keys = ("critic", "code", "time_s", "timestamp", "severity", "title", "note")
    failed = sorted(k for k in (rep.get("errors") or {}) if not k.endswith("_trace"))
    return {"status": "incomplete" if failed else "checked", "checked_at": now,          # a crashed critic heard nothing
            "score": rep.get("score"), "verdict": rep.get("verdict"), "score_limits": rep.get("score_limits"),
            "blocking": int(rep.get("blocking") or 0),
            "worst_severity": rep.get("worst_severity"), "counts": rep.get("counts") or {},
            "findings_total": len(fd), "top_findings": [{k: f.get(k) for k in keys} for f in fd[:TOP_FINDINGS]],
            "critic_errors": failed,
            "elapsed_s": rep.get("elapsed_s")}


def _rating_label(score: float) -> str:
    return ("Excellent" if score >= 9 else "Very good" if score >= 8 else "Good" if score >= 6
            else "Fair" if score >= 4 else "Below our usual standard")


def quality_summary(review: dict | None, settings: Settings | None = None) -> dict:
    """Client-facing quality summary of ``job["review"]``: no critic names, codes,
    severities or verdict words."""
    review = review or {}
    st = review.get("status")
    res = review.get("resolution") or {}
    if review.get("held") and not res:
        why = ("Our automatic listening check flagged parts of this mix" if st == "checked"
               else "Our automatic listening check could not finish on this mix")
        return {"status": "in_review", "headline": "Quality review",
                "summary": f"{why}, so a member of our team is reviewing it before it is delivered. "
                           "This page updates when it is ready.", "notes": []}
    if res.get("approved"):
        return {"status": "approved", "headline": "Checked by our team",
                "summary": "A member of our team listened to this mix and approved it.", "notes": [],
                "method": "Human review after an automatic listening check."}
    if st != "checked":
        return {"status": "not_checked", "headline": "Not checked",
                "summary": "This mix was not checked by our automatic listening software.", "notes": []}
    score = float(review.get("score") or 0.0)
    verdict = review.get("verdict")
    notes, seen = [], set()
    if verdict != "pass":
        for f in review.get("top_findings") or []:
            topic = QUALITY_TOPICS.get(f.get("critic"))
            if not topic or f.get("critic") in seen:
                continue
            seen.add(f.get("critic"))
            when = f"Around {fmt_time(f['time_s'])}" if f.get("time_s") is not None else "Across the mix"
            notes.append(f"{when}: {topic}.")
            if len(notes) == 3:
                break
    summary = {"pass": "Our automatic listening check found no noticeable problems in the blends.",
               "revise": "Our automatic listening check found moments in this mix that a careful "
                         "listener may hear."}.get(
        verdict, "Our automatic listening check rated this mix below our usual standard.")
    return {"status": "checked", "headline": _rating_label(score), "rating": round(score, 1), "out_of": 10,
            "summary": summary, "notes": notes, "method": QUALITY_METHOD}
