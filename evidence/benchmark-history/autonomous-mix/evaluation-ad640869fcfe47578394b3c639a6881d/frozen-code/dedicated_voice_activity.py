"""Strict dedicated-detector attachment; no lyric gate or PANN conversion."""
from copy import deepcopy
import math
from .voice_activity_query import query_voice_activity,CHECKPOINT_SHA

def validate_activity(artifact, source):
    duration=source.get('duration_seconds')
    header=artifact.get('source_duration_seconds') if isinstance(artifact,dict) else None
    if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in (duration,header)) or abs(duration-header)>1e-9:
        raise ValueError('Dedicated activity source header timeline mismatch.')
    return query_voice_activity(artifact,source_sha256=source['sha256'],start_seconds=0,end_seconds=duration)

def attach_activity(report,artifact):
    from .contracts import AdapterEvidence
    from . import __version__
    summary=validate_activity(artifact,report['source'])
    branch=deepcopy(artifact)
    branch['whole_source_query']=summary
    report['analysis']['dedicated_voice_activity']=branch
    report['capabilities']=[r for r in report.get('capabilities',[]) if r['name']!='Dedicated voice activity']
    report['capabilities'].append({'name':'Dedicated voice activity','status':'estimated','detail':'Independent uncalibrated detector scores; low scores do not establish voice absence. No PANN labels or lyric gate changes.'})
    report['evidence']=[r for r in report.get('evidence',[]) if r['capability']!='dedicated_voice_activity']
    configuration=deepcopy(artifact['configuration'])
    configuration.update(canonical=deepcopy(artifact['canonical']),model=deepcopy(artifact['model']),implementation_fingerprint=artifact['implementation_fingerprint'],artifact_semantic_sha256=summary['artifact_semantic_sha256'])
    report['evidence'].append(AdapterEvidence('dedicated_voice_activity','Veracity SVD source-bound frame scores',__version__,'estimated',report['source']['sha256'],report['source']['duration_seconds'],22050,'uncalibrated_model',configuration,CHECKPOINT_SHA).to_dict())
    return report
