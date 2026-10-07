"""Reference-count uncertainty; never confidence in an individual model score."""
import math
from scipy.stats import binomtest


def binomial_interval(successes, trials, *, confidence_level=.95):
    """Two-sided exact interval under independent Bernoulli sampling assumptions."""
    if any(type(v) is not int for v in (successes, trials)) or not 0 <= successes <= trials <= 5_000_000:
        raise ValueError('Expected bounded integer success/trial counts.')
    if isinstance(confidence_level, bool) or not isinstance(confidence_level, (int, float)) or not math.isfinite(confidence_level) or not 0 < confidence_level < 1:
        raise ValueError('Confidence level must be finite and strictly between zero and one.')
    interval = None if trials == 0 else binomtest(successes, trials).proportion_ci(confidence_level=confidence_level, method='exact')
    return {'status': 'unavailable' if trials == 0 else 'conditional_sampling_interval',
            'successes': successes, 'trials': trials,
            'estimate': successes / trials if trials else None,
            'lower': float(interval.low) if interval else None,
            'upper': float(interval.high) if interval else None,
            'confidence_level': confidence_level,
            'method': 'Two-sided exact Clopper-Pearson binomial interval, scipy.stats.binomtest.',
            'assumptions': 'Independent Bernoulli observations of a fixed population/decision rule. Selection, label errors and model training overlap are not covered.'}


def confusion_intervals(counts, *, confidence_level=.95):
    """Per-class sensitivity/specificity only; no interval for pooled dependent labels."""
    required = ('tp', 'fp', 'tn', 'fn')
    if not isinstance(counts, dict) or any(type(counts.get(k)) is not int or counts[k] < 0 for k in required):
        raise ValueError('Four nonnegative integer confusion counts required.')
    if sum(counts[k] for k in required) > 5_000_000:
        raise ValueError('Confusion counts exceed bounds.')
    return {'sensitivity': binomial_interval(counts['tp'], counts['tp'] + counts['fn'], confidence_level=confidence_level),
            'specificity': binomial_interval(counts['tn'], counts['tn'] + counts['fp'], confidence_level=confidence_level),
            'scope': 'Marginal per-class intervals. No simultaneous class coverage, macro interval, significance claim, or population precision from enriched samples.'}
