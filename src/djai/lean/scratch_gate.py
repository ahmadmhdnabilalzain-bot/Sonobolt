"""The scratch gate: per planned scratch transition, render it, judge it, and on FAIL fall back to the same transition
without the scratch, recording why in the mix's reasons. Not wired into the customer pipeline: scratches are off by
default (DJAI-237/243) and nothing in the planner or renderer imports this module yet.

The engine hands the gate two callables so the gate stays independent of how a transition is rendered:

  ``render_scratch()``  -> ``ScratchRender`` (the clip with the scratch, the scratch layer, the dry scratch and the
                           judge's context)
  ``render_plain()``    -> the same transition without any scratch (whatever the engine's normal transition is)

The judge runs in strict mode: a blocking rule that needs context the engine has (vocal activity, B's key, the mix
history, the source declaration, the dry stem) and did not get counts as a failure, so a missing input can never let a
scratch through. A render that raises is a failure too. Rules: ``docs/scratch/RULEBOOK.md``.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from .ears import scratch_judge as J

log = logging.getLogger(__name__)


@dataclass
class ScratchRender:
    mix: np.ndarray                    # (n, 2) the transition with the scratch
    scratch: np.ndarray                # (n, 2) the scratch layer as rendered into ``mix`` (dry + sends + impacts)
    context: J.Context
    scratch_dry: np.ndarray | None = None
    label: str = ""
    a_heard: np.ndarray | None = None  # song A alone as it plays (a scratch drop's "A is out", R30)


@dataclass
class GateResult:
    audio: np.ndarray                  # what the mix gets: the scratch render on PASS, the plain transition on FAIL
    used_scratch: bool
    verdict: str                       # PASS or FAIL (the judge's), or "ERROR" when the scratch render raised
    score: float | None
    reason: str                        # one line for the mix's reasons
    judgement: dict | None = None      # the judge's full output (every rule with its measured values)
    history_entry: str = ""            # what to append to the mix history: the technique on PASS, "" on fallback
    details: dict = field(default_factory=dict)


def gate_transition(render_scratch: Callable[[], ScratchRender], render_plain: Callable[[], np.ndarray], *,
                    reasons: list | None = None, transition_label: str = "", strict: bool = True) -> GateResult:
    """Render the planned scratch, judge it, keep it only on PASS. ``reasons`` (the mix's list of reasons) gets one
    entry either way."""
    tag = transition_label or "transition"
    try:
        r = render_scratch()
    except Exception as e:                       # noqa: BLE001 - any render failure falls back, with its message
        log.warning("scratch render failed for %s: %s", tag, e)
        reason = f"{tag}: scratch dropped, the scratch render failed ({type(e).__name__}: {e}); plain transition used"
        res = GateResult(render_plain(), False, "ERROR", None, reason)
        _note(reasons, res, tag)
        return res
    j = J.judge(r.mix, r.scratch, r.context, scratch_dry=r.scratch_dry, a_heard=r.a_heard, strict=strict)
    if j["verdict"] == "PASS":
        unchecked = ", ".join(j["not_checked"]) or "none"
        reason = (f"{tag}: scratch kept ({r.label or r.context.technique}), judge PASS, score {j['score']} "
                  f"(a tally, not a probability); not checked: {unchecked}")
        res = GateResult(r.mix, True, "PASS", j["score"], reason, j, r.context.technique or "scratch")
    else:
        why = "; ".join(j["reasons"][:4]) or "verdict FAIL"
        reason = f"{tag}: scratch dropped, judge FAIL ({why}); plain transition used"
        res = GateResult(render_plain(), False, "FAIL", j["score"], reason, j)
    _note(reasons, res, tag)
    return res


def _note(reasons: list | None, res: GateResult, tag: str) -> None:
    if reasons is not None:
        reasons.append(dict(transition=tag, kind="scratch_gate", used_scratch=res.used_scratch, verdict=res.verdict,
                            score=res.score, reason=res.reason,
                            failed=(res.judgement or {}).get("failed_blocking", []),
                            not_checked=(res.judgement or {}).get("not_checked", [])))
