# Evaluation size, independence and release evidence

7 October 2026. This refines the provisional pilot allowance in [DATA-PLAN.md](DATA-PLAN.md). It estimates validation evidence under explicit assumptions; it is not a universal training-data estimate, a completed benchmark or a numeric music-quality threshold.

## Why an inventory is insufficient

A recording can support several capability references, but it supplies no reference merely by being downloaded. A word error requires matched original-script text; an instrument boundary requires activity truth; a second chorus requires functional identity, occurrence and end timing; a DJ preference requires the exact judged stimulus and context. Rights, edition alignment and grouping must be closed before scores are interpreted. Related excerpts and repeated windows remain grouped with their source recordings.

The release manifest must specify the target population, failure definition, operational coverage, abstention treatment, confidence procedure and independent sampling unit before held-out predictions. Model/threshold/technique development uses separate material. A repeated successful synthetic test is not another independent musical example.

## A concrete conditional calculation

For independent, identically distributed binary outcomes and **zero observed failures**, the one-sided upper failure-rate bound is:

`upper = 1 - alpha ** (1/n)`

Thus a zero-failure design for a maximum failure rate `p` needs:

`n = ceil(log(alpha) / log(1-p))`

This is the zero-failure case of the exact binomial inversion; `alpha=0.05` gives a one-sided 95% confidence procedure. NIST explains exact binomial limits and why normal approximations can fail for small counts. The formula and numbers below are our derivation under the stated assumptions. [NIST exact-binomial method](https://itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbino.htm), [NIST confidence intervals](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm).

| Illustrative maximum failure rate | Independent zero-failure units needed | What it does not establish |
|---|---:|---|
| 10% | 29 | Accuracy in an untested language, genre or condition |
| 5% | 59 | Zero future failures or universal reliability |
| 1% | 299 | Artistic superiority or complete understanding |

If even one failure occurs, this zero-failure calculation no longer gives the claimed bound: compute an appropriate exact interval from the actual counts. Do not keep collecting until a favorable result appears without a predeclared sequential design. Excerpts from one singer, several words from one phrase, multiple candidates from one song pair, or multiple ratings from one participant are not independent Bernoulli units. Use recording/performer/participant grouping and a procedure appropriate to that dependence.

These numbers are conditional examples, **not adopted release thresholds**. A 95% procedure does not assign a 95% probability to a particular unknown rate after the result. Broader or simultaneous claims need their own coverage and multiplicity design; do not pool a difficult Arabic-singing group with many easy instrumental controls and hide its failures.

## Collection order tied to observed failures

1. Close exact musical references for the known accompanied-vocal misses and guitar false positives. Preserve source families and distinguish clip labels from interval truth.
2. Obtain original-script Arabic singing/dialect/code-switching references with matched recordings/timing and instrumental/non-lexical controls; speech results remain separate.
3. Obtain ordinal chorus/end and phrase references, including no-chorus/ambiguous forms and varied recording editions; recurrence alone supplies no function truth.
4. Extend fine instrument/activity and timing/tuning references across the declared traditions. Set per-task vocabulary and supported strata before scoring.
5. Obtain independent transition judgments and complete-set scenarios with exact source/render controls, rights and participant groups. Evaluate the automatic judge and revision on held-out groups.
6. Use measured error and coverage to select further adaptation/training. Learning curves, annotation cost, model capacity and domain shifts determine additional data; book count or a universal hour target does not.

The current 240-excerpt/24-full-recording allowance remains a development pilot. For illustration, ten separately claimed strata with a 5% zero-failure criterion would require up to 590 independent units before simultaneous-claim adjustment. Recordings may carry several annotations, but shared units cannot be multiplied into artificial independence. No comprehensive training requirement or full release sample size has been earned yet.
