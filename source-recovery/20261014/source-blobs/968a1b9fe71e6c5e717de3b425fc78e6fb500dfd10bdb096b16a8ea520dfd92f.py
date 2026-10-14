"""Source/report-bound consumer: current estimates never mint musical eligibility."""
from copy import deepcopy
import hashlib
import json


def buffer(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(buffer(value)).hexdigest()


def decide(request, reports, closures):
    """Consume genuine automatic evidence; no caller boolean or gold promotion.

    There is currently no qualified production producer/profile registered for
    these prerequisites. Completed branches remain uncalibrated observations.
    TEST evidence is handled by a different explicitly scoped job path.
    """
    from djai.contracts import validate_report
    from djai.automatic_analysis import verify_dependency_closure
    if request.get('request_sha256') != digest({k:v for k,v in request.items() if k!='request_sha256'}):
        raise ValueError('Original request digest differs.')
    if len(reports) != len(request['tracks']) or len(closures) != len(reports):
        raise ValueError('Automatic decision requires every original map/closure.')
    rows = []
    for track,report,closure in zip(request['tracks'],reports,closures):
        validate_report(report); verify_dependency_closure(closure)
        if (report['source']['sha256'] != track['source_sha256']
                or report['source']['path'] != track['source_path']
                or closure['source_sha256'] != track['source_sha256']):
            raise ValueError('Decision source/map/closure correspondence differs.')
        rhythm = report['analysis'].get('rhythm')
        rows.append({'track_id':track['track_id'],'source_sha256':track['source_sha256'],
            'report_semantic_sha256':digest(report),'closure_semantic_sha256':digest(closure),
            'rhythm_observation':deepcopy(rhythm),
            'automatic_branches':deepcopy(report['processing']['automatic_branches']),
            'beat_unit':'unknown','meter':'unknown','phrase':'unknown',
            'intro_presence':'unknown','original_entry':'unknown','stem_quality':'unknown',
            'qualified_bar_profile_reference':None})
    reasons = ['No admitted physical beat-unit/meter and complete eight-bar phrase producer.',
               'No admitted source-bound no-instrumental-intro and original-entry producer.',
               'Real stem alignment/closure is structural evidence; natural vocal leakage/preservation remains unqualified.']
    if len(rows) != 2:
        reasons.insert(0,'This private generated-intro allocator supports exactly two tracks; none may be omitted.')
    if request['instructions']['text'].strip():
        reasons.insert(0,'Variable-clock instruction/effect compliance is not activated for this private route.')
    return {'schema':'automatic-generated-intro-decision-v1','status':'unsupported',
        'scope':'automatic_observations_only','request_sha256':request['request_sha256'],
        'all_uploaded_tracks_required':True,'tracks':rows,'unknown_reasons':reasons,
        'eligible_window':None,'quality_qualification':'unknown','production_activation':False}
