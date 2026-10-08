"""Release the sound classifier runtime before loading a transcription model."""
import json
from pathlib import Path
import sys
from .audio import native_decoded_timeline
from .cache import atomic_json,file_hash,fingerprint
from .sound_tags import analyze_sounds


def work(job):
    destination=Path(job['destination'])
    source=Path(job['source'])
    if file_hash(source)!=job['source_sha256']:
        raise ValueError('Sound analysis source identity changed.')
    source_clock=native_decoded_timeline(source,expected_sha256=job['source_sha256'])
    duration=source_clock['source_duration_seconds']
    evidence=analyze_sounds(source,duration,model_name=job.get('model','cnn6'),window_seconds=job.get('window_seconds',2))
    if file_hash(source)!=job['source_sha256']:
        raise ValueError('Sound analysis source changed during inference.')
    result={'status':'complete','source_sha256':job['source_sha256'],'duration_seconds':duration,'source_timeline':source_clock['source_timeline'],
            'analysis':evidence,'implementation_fingerprint':fingerprint({'sound_model':evidence['model'],
            'window_seconds':evidence['window_seconds'],'decision_policy':evidence['decision_policy']})}
    atomic_json(destination/'sound-evidence.json',result)
    return result


if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as exc:
        atomic_json(Path(job['destination'])/'worker-error.json',{'error':str(exc),'type':type(exc).__name__})
        raise
