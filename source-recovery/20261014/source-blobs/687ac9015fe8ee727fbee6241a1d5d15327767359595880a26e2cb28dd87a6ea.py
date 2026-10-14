"""Identity-neutral rational arithmetic; observed cycles are not qualified bars."""
from fractions import Fraction
from .tempo_clock import _ramp


def _frames(values):
    if (type(values) is not list or not 2 <= len(values) <= 4097
            or any(type(v) is not int or not 0 <= v <= 1200*192000 for v in values)
            or any(a >= b for a,b in zip(values, values[1:]))):
        raise ValueError('Complete strictly increasing integer frame coordinates required.')
    return values


def _ratio(value):
    if (type(value) is not list or len(value) != 2
            or any(type(v) is not int or v <= 0 for v in value)):
        raise ValueError('An exact positive rational ratio is required.')
    result = Fraction(*value)
    if not Fraction(19,20) <= result <= Fraction(21,20):
        raise ValueError('Adjacent ratio exceeds the existing narrow set-clock bound.')
    return result


def ramp_frames(source_frames, start_ratio, end_ratio, *, output_start=None, output_end=None):
    """Reuse the original midpoint integral without TEST profiles or meter claims."""
    frames = _frames(source_frames)
    if (output_start is None) == (output_end is None):
        raise ValueError('Exactly one original output anchor is required.')
    anchor = output_start if output_start is not None else output_end
    if type(anchor) is not int or not 0 <= anchor <= 1200*192000:
        raise ValueError('Exact nonnegative integer output anchor required.')
    result = _ramp(frames, _ratio(start_ratio), _ratio(end_ratio),
                   output_start=output_start, output_end=output_end)
    _frames(result)
    return result


def observed_cycle_prefixes(boundaries, *, start_frame, end_frame):
    """Return exact four-through-eight observed prefixes, retaining unknown units.

    These are useful diagnostic coordinate plans. This function cannot establish
    the physical meaning of the boundary observations or authorize a renderer.
    """
    values = _frames(boundaries)
    if (len(values) != 9 or type(start_frame) is not int or type(end_frame) is not int
            or values[0] != start_frame or values[-1] != end_frame):
        raise ValueError('Exactly nine original endpoints/eight observed cycles required.')
    return {str(count): {'source_start_frame': start_frame, 'source_end_frame': values[count],
        'source_frames': values[count]-start_frame, 'observed_cycle_count': count,
        'observed_cycle_frames': values[:count+1],
        'asset_boundary_frames': [v-start_frame for v in values[:count+1]],
        'physical_bars_qualified': False, 'beat_unit': None, 'meter': None,
        'render_authorized': False} for count in range(4,9)}
