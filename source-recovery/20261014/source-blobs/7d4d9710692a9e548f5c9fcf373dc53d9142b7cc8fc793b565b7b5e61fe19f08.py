"""Conditional reference measurements; no learned label or quality activation."""
import math

POLICY = 'constructed-natural-reference-metrics-v1'
GRAM_THRESHOLD = 1e-6


def _ratio(numerator, denominator):
    if denominator <= 0:
        return {'status': 'unknown_zero_reference_energy', 'ratio': None, 'db': None}
    value = numerator / denominator
    if not math.isfinite(value) or value < 0:
        raise ValueError('Nonfinite/negative reference error ratio.')
    return {'status': 'measured', 'ratio': value,
            'db': 10 * math.log10(value) if value else None,
            'exact_zero': value == 0}


def measure_window(accompaniment, vocals, mixture, output):
    import numpy as np
    values = [np.asarray(v, dtype=np.float64) for v in (accompaniment, vocals, mixture, output)]
    if (not values[0].size or any(v.shape != values[0].shape for v in values)
            or any(not np.isfinite(v).all() for v in values)):
        raise ValueError('Equal nonempty finite original sample geometry is required.')
    a, v, x, y = values
    aa, vv, av = (float(np.sum(z, dtype=np.float64)) for z in (a*a, v*v, a*v))
    error = float(np.sum((y-a)**2, dtype=np.float64))
    noop = float(np.sum((x-a)**2, dtype=np.float64))
    rounding = float(np.sum((x-(a+v))**2, dtype=np.float64))
    if any(not math.isfinite(z) or z < 0 for z in (aa, vv, error, noop, rounding)):
        raise ValueError('Reference energy accumulation is not finite.')
    primary = _ratio(error, aa)
    baseline = _ratio(noop, aa)
    result = {'sample_values': int(a.size), 'accompaniment_energy': aa,
              'vocal_energy': vv, 'accompaniment_vocal_dot': av,
              'mixture_quantization_error_energy': rounding,
              'accompaniment_error': primary, 'no_op_error': baseline,
              'zero_output_error': _ratio(aa, aa),
              'beats_noop_and_zero': None,
              'vocal_absence_certified': False, 'quality_activated': False}
    if primary['ratio'] is not None:
        result['beats_noop_and_zero'] = primary['ratio'] < min(baseline['ratio'], 1.0)
    if aa == 0 or vv == 0:
        result['projection'] = {'status': 'unknown_silent_reference', 'alpha_A': None, 'alpha_V': None}
        return result
    determinant = aa*vv-av*av
    relative_det = determinant/(aa*vv)
    if not math.isfinite(relative_det):
        raise ValueError('Nonfinite reference Gram conditioning.')
    correlation = av/math.sqrt(aa*vv)
    if relative_det <= GRAM_THRESHOLD:
        result['projection'] = {'status': 'unknown_correlated_references',
            'relative_determinant': relative_det, 'cross_correlation': correlation,
            'alpha_A': None, 'alpha_V': None}
        return result
    ay, vy = (float(np.sum(z, dtype=np.float64)) for z in (a*y, v*y))
    alpha_a = (vv*ay-av*vy)/determinant
    alpha_v = (aa*vy-av*ay)/determinant
    residual = float(np.sum((y-alpha_a*a-alpha_v*v)**2, dtype=np.float64))
    # A separate no-op projection includes the actual float32 summation residual.
    ax, vx = (float(np.sum(z, dtype=np.float64)) for z in (a*x, v*x))
    noop_v = (aa*vx-av*ax)/determinant
    if any(not math.isfinite(z) for z in (alpha_a, alpha_v, residual, noop_v)) or residual < 0:
        raise ValueError('Nonfinite reference projection.')
    result['projection'] = {'status': 'identifiable_zero_lag_components',
        'relative_determinant': relative_det, 'cross_correlation': correlation,
        'alpha_A': alpha_a, 'alpha_V': alpha_v,
        'accompaniment_gain_error': alpha_a-1,
        'vocal_component_energy_ratio': alpha_v**2,
        'no_op_alpha_V': noop_v,
        'improves_identifiable_vocal_component': abs(alpha_v) < abs(noop_v),
        'unexplained_residual_energy': residual,
        'unexplained_residual_ratio': _ratio(residual, aa+vv),
        'scope': 'Only identifiable zero-lag linear component; nonlinear leakage can remain in residual.'}
    return result


def self_check():
    """Finite arithmetic controls inside root's guarded run, never a music test."""
    import numpy as np
    a = np.array([1., -1., 0., 0.])
    v = np.array([0., 0., 1., -1.])
    x = a+v
    for y, expected, gains in ((a, 0., (1., 0.)), (x, 1., (1., 1.)),
                               (np.zeros(4), 1., (0., 0.)), (-a, 4., (-1., 0.))):
        row = measure_window(a, v, x, y)
        if row['accompaniment_error']['ratio'] != expected:
            raise ValueError('Gain-sensitive error arithmetic control failed.')
        if (row['projection']['alpha_A'], row['projection']['alpha_V']) != gains:
            raise ValueError('Independent reference projection control failed.')
        if (y is x or expected in (1., 4.)) and row['beats_noop_and_zero'] is not False:
            raise ValueError('No-op/mute/inverted output received false improvement.')
    for other in (a, a+1e-5*v):
        if measure_window(a, other, a+other, a)['projection']['status'] != 'unknown_correlated_references':
            raise ValueError('Collinear/near-collinear references acquired false identifiability.')
    for left, right in ((np.zeros(4), v), (a, np.zeros(4))):
        if measure_window(left, right, left+right, left)['projection']['status'] != 'unknown_silent_reference':
            raise ValueError('Silent reference acquired false identifiability.')
    a32, v32 = (np.array(z, dtype=np.float32) for z in ([.1, -.1, .1, -.1], [.3, .3, -.3, -.3]))
    q = measure_window(a32, v32, np.asarray(a32+v32, dtype=np.float32), a32)
    if (q['accompaniment_error']['ratio'] != 0
            or q['projection']['status'] != 'identifiable_zero_lag_components'
            or not q['mixture_quantization_error_energy'] > 0):
        raise ValueError('Finite float32 reference control failed.')
    return {'status': 'arithmetic_controls_passed', 'scope': 'No music-quality conclusion.'}


def measure_full(accompaniment, vocals, mixture, output, *, sample_rate_hz):
    if sample_rate_hz != 44100 or accompaniment.shape != (352800, 2):
        raise ValueError('Only the frozen8-second 44.1k stereo derived reference is admitted.')
    full = measure_window(accompaniment, vocals, mixture, output)
    windows = []
    for i in range(8):
        start, end = i*44100, (i+1)*44100
        windows.append({'start_frame': start, 'end_frame': end,
            'measurement': measure_window(accompaniment[start:end], vocals[start:end],
                                          mixture[start:end], output[start:end])})
    measured = sorted(w['measurement']['accompaniment_error']['ratio'] for w in windows
                      if w['measurement']['accompaniment_error']['ratio'] is not None)
    n = len(measured)
    median = (measured[(n-1)//2]+measured[n//2])/2 if n else None
    return {'policy': POLICY, 'scope': 'Two independently recorded natural sources; one constructed mixture; conditional dataset roles.',
        'full_window': full, 'windows': windows, 'window_count': 8,
        'scorable_accompaniment_windows': n,
        'identifiable_projection_windows': sum(w['measurement']['projection']['status'] ==
            'identifiable_zero_lag_components' for w in windows),
        'median_accompaniment_error': median, 'worst_accompaniment_error': measured[-1] if n else None,
        'independent_recordings': 2, 'quality_activated': False, 'vocal_absence_certified': False}
