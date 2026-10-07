"""Public transcription entry point; inference stays in a bounded worker."""
from .jobs import run_worker
from .lyric_model import installed_lyric_model
from .tag_model import installed_tag_model
import time


def transcribe(path, output_root, *, language=None, timeout_seconds=1800, memory_mib=3072, backend='base', vocal_evidence_path=None):
    started = time.monotonic()
    if backend not in {'base','small-int8','turbo-int8'}:
        raise ValueError('Unknown lyric backend.')
    from .fast_lyric_model import installed_fast_model
    if backend=='turbo-int8':
        from .turbo_int8_model import installed_turbo_int8_model
        manifest=installed_turbo_int8_model()
    else:
        manifest=installed_fast_model() if backend=='small-int8' else installed_lyric_model()
    if manifest is None or installed_tag_model() is None:
        raise ValueError('Install the lyric and sound models before transcription.')
    if vocal_evidence_path is None:
        vocals=run_worker(path,output_root,module='djai.vocal_worker',result_name='sound-evidence.json',
                         parameters={},timeout_seconds=timeout_seconds,memory_mib=memory_mib)
    else:
        import json
        from pathlib import Path
        from .cache import file_hash
        vocals=json.loads(Path(vocal_evidence_path).read_text(encoding='utf-8'))
        if vocals.get('status')!='complete' or vocals.get('source_sha256')!=file_hash(Path(path)):
            raise ValueError('Reusable vocal evidence does not match this source.')
        vocals['result_path']=str(Path(vocal_evidence_path).resolve())
    remaining = timeout_seconds - (time.monotonic() - started)
    if remaining <= 0:
        raise TimeoutError('Transcription deadline expired after vocal analysis.')
    result=run_worker(path, output_root, module='djai.lyrics_worker', result_name='lyrics.json',
                      parameters={'language': language,'backend':backend,'vocal_evidence_path':vocals['result_path']},
                      timeout_seconds=remaining, memory_mib=memory_mib)
    from .worker_publication import publish_pipeline_result
    return publish_pipeline_result(result, path, {
        'vocal_stage_resources': vocals.get('resources'),
        'vocal_stage_reused': vocal_evidence_path is not None}, deadline=started+timeout_seconds)
