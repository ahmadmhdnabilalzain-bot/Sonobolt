"""Duration-weighted evidence from quarter-second estimated stem measurements."""
import math

NAMES=('drums','bass','other','vocals')


def summarize_activity(report,start,end):
    activity=report['analysis'].get('source_activity')
    if activity is None:
        return None
    if activity['source_sha256']!=report['source']['sha256']:
        raise ValueError('Passage source activity identity mismatch.')
    if not all(math.isfinite(x) for x in (start,end)) or not 0<=start<end<=report['source']['duration_seconds']:
        raise ValueError('Invalid source activity passage.')
    pieces=[]
    previous=0.
    for row in activity['windows']:
        a,b=row['start_seconds'],row['end_seconds']
        if not all(math.isfinite(x) for x in (a,b)) or abs(a-previous)>1e-6 or b<=a:
            raise ValueError('Invalid source activity window coverage.')
        previous=b
        weight=max(0.,min(end,b)-max(start,a))
        if weight:
            values={name:row['stems'][name]['rms'] for name in NAMES}
            if any(not math.isfinite(v) or v<0 for v in values.values()):
                raise ValueError('Invalid source activity RMS.')
            pieces.append((weight,values))
    covered=sum(weight for weight,_ in pieces)
    if abs(covered-(end-start))>1e-6:
        raise ValueError('Source activity does not cover selected passage.')
    scale=max((v for _,values in pieces for v in values.values()),default=0.)
    energy={name:sum(weight*(values[name]/scale)**2 for weight,values in pieces)/covered
            if scale else 0. for name in NAMES}
    total=sum(energy.values())
    return {'coverage_seconds':covered,'separation_model_sha256':activity['separation_model_sha256'],
        'stems':{name:{'rms':scale*math.sqrt(energy[name]),
                      'rms_dbfs':20*(math.log10(scale)+.5*math.log10(energy[name])) if energy[name]>0 else None,
                      'sum_stem_energy_fraction':energy[name]/total if total else None}
                 for name in NAMES},
        'method':'Duration-weighted squared RMS of overlapping source-activity windows.',
        'limitations':['Partial boundary windows assume energy is uniform within each quarter-second window.',
                      'Energy of separated estimates is not original-mixture contribution or proof of source presence.',
                      'No vocal phrase conflict, lead role or artistic compatibility is inferred.']}
