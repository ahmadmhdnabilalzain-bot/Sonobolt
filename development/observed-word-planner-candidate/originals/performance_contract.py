"""Verify declared execution controls at the job and controller boundaries.

This is control agreement, not a musical-quality assessment. Callers retain
request/plan/output hashes, owned-path checks, media checks and their shared
deadline. V2 also repeats the renderer's actual source/geometry validation.
Legacy v1 results need not invent execution fields that they never emitted.
"""
from copy import deepcopy
import json

from .scheduled_render import SCHEMA as BASE_SCHEMA, _validate_plan
from .technique_controls import SCHEMA as AUTOMATION_SCHEMA, POLICY, validate_controls


SUPPORTED_SCHEMAS = (BASE_SCHEMA, AUTOMATION_SCHEMA)


def _canonical(value):
    """Finite canonical comparison keeps Boolean and numeric controls distinct."""
    try:
        return json.dumps(value, sort_keys=True, separators=(',', ':'),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError):
        raise ValueError('Performance execution controls must be finite JSON data.') from None


def _sha256(value):
    return (isinstance(value, str) and len(value) == 64
            and all(character in '0123456789abcdef' for character in value))


def _baseline_controls(plan):
    """Validate v1 control vocabulary without imposing new media/manifest I/O."""
    if 'effect_automation' in plan:
        raise ValueError('V1 performance plans cannot contain effect automation controls.')
    transitions = plan.get('transitions')
    tracks = plan.get('tracks')
    if (not isinstance(tracks, list) or not 2 <= len(tracks) <= 20
            or not isinstance(transitions, list) or len(transitions) != len(tracks)-1
            or any(not isinstance(edge, dict) for edge in transitions)):
        raise ValueError('Invalid baseline performance transition structure.')
    # The shared control validator rejects extra cut fields on bass_exchange.
    # Cut exchange itself belongs to v2, even though the common validator
    # knows how to execute it when the caller selects that schema.
    if any(edge.get('technique') != 'bass_exchange' for edge in transitions):
        raise ValueError('V1 performance plans support only bass exchange controls.')
    normalized, effects = validate_controls(plan, tracks, plan.get('target_frames'))
    if effects:
        raise ValueError('V1 performance plans cannot execute effect returns.')
    return normalized


def verify_performance_execution(plan, rendered):
    """Return None for matching versioned controls; reject missing/mutated ones.

    V2 requires actual source-bound normalized plan validation, exact executed
    transitions, the current effect policy and every normalized return control.
    Only each validated prepared_return_sha256 may be added to a return entry.
    V1 accepts legacy results without those new fields, while still rejecting
    explicit v2 controls and contradictions in any supplied execution fields.
    """
    if not isinstance(plan, dict) or not isinstance(rendered, dict):
        raise ValueError('Performance plan and execution must be objects.')
    schema = plan.get('plan_schema_version')
    if schema not in SUPPORTED_SCHEMAS:
        raise ValueError('Unsupported performance execution schema.')
    if schema == BASE_SCHEMA:
        expected_transitions = _baseline_controls(plan)
        if 'transitions' in rendered and _canonical(rendered['transitions']) != _canonical(expected_transitions):
            raise ValueError('Executed baseline transitions differ from the chosen plan.')
        if 'effect_automation' in rendered and rendered['effect_automation'] != []:
            raise ValueError('V1 execution cannot contain effect returns.')
        if 'effect_execution_policy' in rendered and rendered['effect_execution_policy'] != POLICY:
            raise ValueError('Unsupported baseline effect execution policy.')
        return

    # The renderer owns the canonical geometry/source normalization. Reusing
    # it prevents a second interpretation of source windows and scratch knots.
    _, _, expected_transitions, _, expected_controls = _validate_plan(plan)
    if _canonical(rendered.get('transitions')) != _canonical(expected_transitions):
        raise ValueError('Executed performance transitions differ from the chosen plan.')
    if rendered.get('effect_execution_policy') != POLICY:
        raise ValueError('Missing or unsupported performance effect execution policy.')
    manifest = rendered.get('effect_automation')
    if not isinstance(manifest, list) or len(manifest) != len(expected_controls):
        raise ValueError('Missing or mismatched performance effect execution manifest.')
    for actual, expected in zip(manifest, expected_controls):
        if not isinstance(actual, dict) or set(actual) != set(expected) | {'prepared_return_sha256'}:
            raise ValueError('Missing or unexpected performance effect execution controls.')
        if not _sha256(actual['prepared_return_sha256']):
            raise ValueError('Invalid prepared effect return SHA-256 identity.')
        executed = deepcopy(actual)
        executed.pop('prepared_return_sha256')
        if _canonical(executed) != _canonical(expected):
            raise ValueError('Executed performance effect controls differ from the chosen plan.')
