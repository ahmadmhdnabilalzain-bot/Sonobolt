"""Bounded exact timestamp parsing and all-eight reference-access barrier.

Pure stdlib. Real reference values are read only by the guarded assessment phase;
software controls use explicit artificial tokens and records.
"""
from fractions import Fraction
import math
import re

IDS = ('02', '03', '04', '05', '06', '15', '16', '23')
CONFIGURATION = {'model': 'final0', 'device': 'cpu', 'float16': False,
                 'torch_threads': 4, 'decoder': 'dbn', 'fps': 50}
TOLERANCE = Fraction(7, 100)
TOKEN = re.compile(r'([0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?[0-9]+))?\Z', re.ASCII)


class UnsupportedReference(ValueError):
    """Malformed publisher reference; never repaired or omitted silently."""


def exact_seconds(token):
    if not isinstance(token, str) or not 0 < len(token) <= 64:
        raise UnsupportedReference('Timestamp token exceeds declared representation bound')
    match = TOKEN.fullmatch(token)
    if match is None:
        raise UnsupportedReference('Timestamp must use finite nonnegative ASCII decimal grammar')
    exponent_token = match.group(2) or '0'
    # Lexical bound precedes int/Fraction and any exponentiation. Leading zeroes
    # do not grant an unbounded integer conversion; the complete token is <=64.
    digits = exponent_token.lstrip('+-').lstrip('0') or '0'
    if len(digits) > 3 or int(digits) > 512:
        raise UnsupportedReference('Absolute explicit exponent exceeds512')
    exponent = int(exponent_token)
    whole, dot, tail = match.group(1).partition('.')
    coefficient = int((whole or '0') + tail)
    scale = len(tail) - exponent
    return (Fraction(coefficient, 10 ** scale) if scale >= 0
            else Fraction(coefficient * 10 ** -scale, 1))


def capacity_duration(clock):
    frames, rate = clock.get('frames'), clock.get('sample_rate_hz')
    channels = clock.get('channels')
    if (type(frames) is not int or type(rate) is not int or type(channels) is not int
            or not 0 < rate <= 384000 or not 0 < channels <= 32
            or not 0 < frames <= rate * 1200):
        raise ValueError('Independent bounded native capacity required')
    return Fraction(frames, rate)


def parse_reference(raw, clock):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= 65536:
        raise UnsupportedReference('Reference byte bound exceeded or empty')
    try:
        text = raw.decode('utf-8-sig', errors='strict')
    except UnicodeError as error:
        raise UnsupportedReference('Strict UTF8 required') from error
    # Permit CRLF/LF and a single final newline, never blank rows or whitespace
    # repair. Embedded BOM, headers, comments and columns fail the grammar.
    normalized = text.replace('\r\n', '\n')
    if '\r' in normalized or any(c in normalized for c in ('\v', '\f', '\x85', '\u2028', '\u2029')):
        raise UnsupportedReference('Only LF or CRLF physical line endings are admitted')
    lines = normalized.split('\n')
    if lines[-1] == '':
        lines.pop()
    if not 0 < len(lines) <= 10000:
        raise UnsupportedReference('Reference row bound exceeded or empty')
    values, maximum = [], capacity_duration(clock)
    for token in lines:
        value = exact_seconds(token)
        if value > maximum or (values and value <= values[-1]):
            raise UnsupportedReference('Reference outside capacity or not strictly chronological')
        values.append(value)
    return tuple(values)


def prediction_times(values, clock):
    if not isinstance(values, list) or len(values) > 60001:
        raise ValueError('Bounded source-projected prediction list required')
    maximum, result = capacity_duration(clock), []
    for value in values:
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError('Finite original prediction required')
        exact = Fraction(str(value))
        if exact < 0 or exact > maximum or (result and exact <= result[-1]):
            raise ValueError('Prediction changed source capacity or chronology')
        result.append(exact)
    return tuple(result)


def match_timestamp_agreement(reference, predicted):
    """Maximum-cardinality chronological one-to-one fixed70ms matching.

    Earliest feasible endpoints, no fitted offset, tempo alias or nearest-label
    tuning. Residuals describe this deterministic matching, not an optimal
    residual objective. Empty predictions remain a complete zero-recall result.
    """
    i = j = 0
    residuals = []
    while i < len(reference) and j < len(predicted):
        delta = predicted[j] - reference[i]
        if delta < -TOLERANCE:
            j += 1
        elif delta > TOLERANCE:
            i += 1
        else:
            residuals.append(abs(delta)); i += 1; j += 1
    tp, nr, np = len(residuals), len(reference), len(predicted)
    return {'target': 'publisher_timestamp_agreement', 'tolerance_seconds': '7/100',
            'matching': 'chronological_earliest_feasible_one_to_one',
            'true_positive': tp, 'reference_count': nr, 'prediction_count': np,
            'precision': tp / np if np else 0.0,
            'recall': tp / nr if nr else 0.0,
            'f1': 2 * tp / (nr + np) if nr + np else 0.0,
            'matched_mean_absolute_residual_seconds':
                float(sum(residuals) / tp) if tp else None}


def validate_all_eight(capacities, predictions, selected):
    """Validate ALL outcomes before caller is allowed to open even the first CSV."""
    if ([c.get('id') for c in capacities] != list(IDS)
            or [c.get('id') for c in predictions] != list(IDS)
            or [c.get('id') for c in selected] != list(IDS)):
        raise ValueError('All eight original IDs required in fixed order')
    for capacity, prediction, descriptor in zip(capacities, predictions, selected):
        source = capacity.get('source_reference')
        member = descriptor['original_audio_member']
        if (capacity.get('status') != 'capacity_complete'
                or not isinstance(source, dict)
                or (source.get('bytes'), source.get('sha256')) != (member['bytes'], member['sha256'])
                or prediction.get('source_reference') != source
                or prediction.get('native_clock') != capacity.get('native_clock')
                or prediction.get('status') != 'prediction_complete'
                or prediction.get('configuration') != CONFIGURATION
                or not isinstance(prediction.get('model_reference'), dict)
                or prediction.get('model_reference', {}).get('bytes') != 81058141
                or prediction.get('model_reference', {}).get('sha256') != '8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'
                or prediction.get('provider_qualification') != 'unknown'
                or prediction.get('new_forward_passes') != 1):
            raise ValueError('Original capacity/source/configuration/prediction authority changed')
        capacity_duration(capacity['native_clock'])
        prediction_times(prediction['beats_seconds'], capacity['native_clock'])
        for role in ('logits_reference', 'prediction_reference'):
            value = prediction.get(role)
            if (not isinstance(value, dict) or set(value) != {'path', 'bytes', 'sha256'}
                    or type(value['bytes']) is not int or not 0 < value['bytes'] <= 16 * 1024**2
                    or not isinstance(value['path'], str) or not value['path'].startswith('/workspaces/djai-engine/.runtime/')
                    or not re.fullmatch('[0-9a-f]{64}', value.get('sha256', ''))):
                raise ValueError('Sealed original artifact reference required')
    return True
