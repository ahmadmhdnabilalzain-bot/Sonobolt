"""Application-selected calibration, not per-customer annotations or approvals.

The application owns the method catalogue as protected source data. Calibration
records describe independently labelled method trials and a declared domain;
customer observations provide method outputs and applicability features only.
No generic qualified flag, TEST purpose or descriptive consensus is admission.
"""
from copy import deepcopy
import math
from pathlib import Path
from . import intro_contract as C

ROLES = ('native_bar_geometry', 'instrumental_residual_quality',
         'word_and_phrase_cut_quality')
ROLE_MEASUREMENTS = {
    'native_bar_geometry': 'all_selected_pulses_and_nine_endpoints_no_extra_meter_unit_and_phase',
    'instrumental_residual_quality': 'full_selected_accompaniment_residual_voice_and_instrument_damage',
    'word_and_phrase_cut_quality': 'selected_entry_exit_and_duration_word_phrase_conflicts',
}


def load_application_catalogue(reference):
    """Load the fixed protected application file and its original qualification.

    The genuine execution context captures this package file and all declared
    qualification dependencies. Neither request fields nor observer output can
    replace this path. A fresh source-policy release is needed to select a new
    calibration; a pin or status supplied by a customer cannot enable playback.
    """
    expected = Path(__file__).resolve().with_name('natural_methods.json')
    if Path(reference['path']) != expected:
        raise ValueError('Only the protected application method catalogue is admitted.')
    catalogue, proof = C._read(reference)
    original = C._buffer(catalogue); proofs = [proof]
    for method in catalogue.get('methods', []):
        qref = method['calibration']['qualification_reference']
        qualification, qproof = C._read(qref); proofs.append(qproof)
        protocol, pproof = C._read(method['calibration']['protocol_reference']); proofs.append(pproof)
        if (qualification.get('schema') != 'natural-role-method-calibration-qualified-v1'
                or qualification.get('role') != method['role']
                or qualification.get('method_id') != method['method_id']
                or qualification.get('implementation_reference') != method['implementation_reference']
                or qualification.get('model_reference') != method['model_reference']
                or qualification.get('protocol_reference') != method['calibration']['protocol_reference']
                or qualification.get('applicability') != method['applicability']
                or qualification.get('role_parameters',{}) != method.get('role_parameters',{})):
            raise ValueError('Original role qualification does not match the selected method/domain.')
        if (protocol.get('schema') != 'natural-role-method-calibration-protocol-v1'
                or protocol.get('role') != method['role']
                or protocol.get('method_id') != method['method_id']
                or protocol.get('role_measurement') != ROLE_MEASUREMENTS[method['role']]
                or protocol.get('score_bin_edges') != [b['lower_inclusive'] for b in qualification['score_bins']] + [1.]
                or protocol.get('independent_unit') != 'original_recording'):
            raise ValueError('Predeclared role measurement protocol differs.')
        if any(qualification.get(key) != value for key, value in method['calibration'].items()
               if key not in ('qualification_reference', 'protocol_reference')):
            raise ValueError('Application calibration cannot alter an original measured field.')
    validate_catalogue(catalogue)
    if C._buffer(catalogue) != original:
        raise ValueError('Application catalogue semantics changed.')
    C._verify(proofs)
    return catalogue, proofs


def _probability(value, label):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('Invalid ' + label)
    return float(value)


def _reference(value):
    if type(value) is not dict or set(value) != {'path', 'bytes', 'sha256'}:
        raise ValueError('Exact original method/calibration reference required.')
    C._integer(value['bytes'], 'reference bytes', 1)
    C._sha(value['sha256'])
    if type(value['path']) is not str or not value['path']:
        raise ValueError('Original method/calibration path required.')
    return deepcopy(value)


def validate_catalogue(catalogue):
    """Called on the source-owned catalogue retained by the genuine caller.

    Bin trial counts are independent recording-level decisions, not overlapping
    reference windows or model frames. The original qualification must report
    the one-sided error bound used here; this function does not manufacture a
    confidence bound or turn a descriptive agreement into a probability.
    """
    if (catalogue.get('schema') != 'application-natural-method-catalogue-v1'
            or catalogue.get('selected_by') != 'application_source_policy'
            or type(catalogue.get('methods')) is not list):
        raise ValueError('Original application method catalogue required.')
    seen = set()
    for method in catalogue['methods']:
        identity = (method['role'], method['method_id'])
        if identity in seen or method['role'] not in ROLES:
            raise ValueError('Duplicate or unknown application role method.')
        seen.add(identity)
        _reference(method['implementation_reference']); _reference(method['model_reference'])
        qualification = method['calibration']
        _reference(qualification['qualification_reference'])
        _reference(qualification['protocol_reference'])
        if (qualification['status'] != 'independently_qualified_method_calibration'
                or qualification['prediction_before_labels'] is not True
                or qualification['independent_unit'] != 'original_recording'
                or qualification['fitted_on_evaluation_labels'] is not False):
            raise ValueError('Unqualified/fitted/dependent calibration cannot admit a role.')
        _probability(method['maximum_error_probability'], 'application error limit')
        if not method['applicability'] or type(method['applicability']) is not dict:
            raise ValueError('Explicit calibrated applicability domain required.')
        if any(type(values) is not list or not values or any(type(v) is not str or not v for v in values)
               for values in method['applicability'].values()):
            raise ValueError('Explicit finite method applicability categories required.')
        bins = qualification['score_bins']
        if type(bins) is not list or not bins:
            raise ValueError('Predeclared independently measured score bins required.')
        previous = 0.
        for index, row in enumerate(bins):
            lo = _probability(row['lower_inclusive'], 'bin lower')
            hi = _probability(row['upper_exclusive'], 'bin upper')
            if lo != previous or lo >= hi:
                raise ValueError('Calibration bins must be disjoint and cover [0,1].')
            previous = hi
            C._integer(row['independent_recordings'], 'calibration recordings', 1)
            C._integer(row['role_failures'], 'calibration failures')
            if row['role_failures'] > row['independent_recordings']:
                raise ValueError('Calibration failure accounting differs.')
            bound = _probability(row['one_sided_error_upper_bound'], 'calibration error bound')
            if bound < row['role_failures'] / row['independent_recordings']:
                raise ValueError('Calibration bound is below its observed error rate.')
            if row.get('bound_method') != qualification['bound_method']:
                raise ValueError('Original calibration bound method differs.')
        if previous != 1.:
            raise ValueError('Calibration score coverage incomplete.')
    return catalogue


def decide_role(role, observation, catalogue):
    """Assess an actual method output against the application-selected policy.

    A source observation cannot select a different policy, provide reference
    labels, or override a missing score/domain. An admitted role is estimated
    under its reported calibration bound; it never asserts absolute truth.
    """
    validate_catalogue(catalogue)
    if role not in ROLES:
        raise ValueError('Unknown natural role.')
    result = {'role': role, 'status': 'unqualified', 'estimated_role_error_upper_bound': None,
              'calibration_reference': None, 'reason': 'No calibrated applicable method output.'}
    if type(observation) is not dict:
        return result
    methods = [m for m in catalogue['methods'] if m['role'] == role
               and m['method_id'] == observation.get('method_id')]
    if len(methods) != 1:
        return result
    method = methods[0]
    if (observation.get('implementation_reference') != method['implementation_reference']
            or observation.get('model_reference') != method['model_reference']
            or observation.get('status') != 'complete_original_method_output'):
        return {**result, 'reason': 'Actual method/version/model output does not match calibration.'}
    actual_domain = observation.get('applicability', {})
    if any(actual_domain.get(key) not in allowed for key, allowed in method['applicability'].items()):
        return {**result, 'reason': 'Customer source outside measured method applicability.'}
    if observation.get('full_selected_window_coverage') is not True:
        return {**result, 'reason': 'Original selected-window method coverage is incomplete.'}
    score = _probability(observation['quality_score'], 'original quality score')
    bins = method['calibration']['score_bins']
    selected = [b for b in bins if b['lower_inclusive'] <= score < b['upper_exclusive']
                or score == 1. and b['upper_exclusive'] == 1.]
    if len(selected) != 1:
        raise ValueError('Original quality score has no unique calibration bin.')
    row = selected[0]; upper = row['one_sided_error_upper_bound']
    result.update(estimated_role_error_upper_bound=upper,
                  calibration_reference=deepcopy(method['calibration']['qualification_reference']),
                  method_id=method['method_id'], calibration_independent_recordings=row['independent_recordings'],
                  observed_calibration_failure_fraction=row['role_failures']/row['independent_recordings'],
                  applicability=deepcopy(actual_domain), score=score,
                  application_maximum_error_probability=method['maximum_error_probability'])
    if upper <= method['maximum_error_probability']:
        result.update(status='estimated_role_admitted', reason='Measured applicable method bound meets application policy.')
    else:
        result['reason'] = 'Measured method uncertainty exceeds application policy.'
    return result


def evaluate_window(window, catalogue):
    """Combine role-specific uncertainty conservatively, without independence.

    The union bound is exposed; methods are not presumed independent. Positive
    word crossings and ambiguous meter/phase remain hard conflicts even if a
    method confidence is high. Exact component/clock facts are checked by the
    render contract separately from learned musical quality.
    """
    decisions = {role: decide_role(role, window.get('method_outputs', {}).get(role), catalogue)
                 for role in ROLES}
    reasons = [value['reason'] for value in decisions.values() if value['status'] != 'estimated_role_admitted']
    if window.get('detected_word_crossings', 0): reasons.append('Detected word cut conflict.')
    if window.get('meter_phase_ambiguity') != 'resolved_by_calibrated_method':
        reasons.append('Meter/phase alternatives are not resolved within qualified applicability.')
    if window.get('original_native_coordinate_mapping') != 'exact_observed_mapping':
        reasons.append('Original native coordinate mapping unavailable.')
    bounds = [d['estimated_role_error_upper_bound'] for d in decisions.values()]
    upper = min(1., sum(bounds)) if all(v is not None for v in bounds) else None
    return {'status': 'estimated_musical_roles_admitted' if not reasons else 'unsupported',
            'role_decisions': decisions, 'estimated_any_role_error_upper_bound': upper,
            'roles_assumed_independent': False, 'reasons': reasons,
            'customer_reference_annotations_required': False,
            'claim': 'Calibrated estimate in declared applicability, not guaranteed absence/meter/phrase truth.'}
