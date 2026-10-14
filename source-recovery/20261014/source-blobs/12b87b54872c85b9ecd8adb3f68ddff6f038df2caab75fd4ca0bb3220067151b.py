"""Explicit unqualified natural-profile boundary; no TEST evidence promotion."""
from copy import deepcopy

REQUIRED=('meter_downbeat_full_bar_receipt','same_source_accompaniment_reconstruction_receipt',
          'residual_voice_quality_receipt','dry_vocal_occupancy_receipt','wet_tail_occupancy_receipt')


def observe_natural_profile_requirements(request,reports,*,receipts=None):
    """Existing automatic outputs do not qualify this receipt interface.

    A future independent receipt validator must be source/report bound and
    separately admitted. This version accepts no natural eligibility, including
    caller-created fields labelled qualified or a renamed TEST bar profile.
    """
    if len(request['tracks'])!=2 or len(reports)!=2:raise ValueError('Natural profile requires both original reports.')
    rows=[]
    for track,report in zip(request['tracks'],reports):
        if report['source']['sha256']!=track['source_sha256'] or report['source']['path']!=track['source_path']:
            raise ValueError('Natural requirement observation source/report differs.')
        rows.append({'track_id':track['track_id'],'source_reference':{
            'path':track['source_path'],'bytes':track['source_bytes'],'sha256':track['source_sha256']},
            'required_receipts':list(REQUIRED),'status':'unknown',
            'automatic_rhythm_is_only_an_estimated_hypothesis':True})
    return {'schema':'two-track-natural-prepared-entry-requirements-v1','status':'unsupported',
        'request_sha256':request['request_sha256'],'tracks':rows,
        'supplied_receipts_considered_qualified':False,'receipt_validator_admitted':False,
        'reason':'No qualified source-bound natural bar, accompaniment, residual voice or tail receipt validator is admitted.',
        'TEST_profile_promotion_allowed':False,'clock_activation':False,'production_activation':False}
