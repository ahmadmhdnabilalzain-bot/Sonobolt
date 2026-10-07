"""Bounded sequential separation and semantic inference entry point."""
import time
from pathlib import Path
from .audio import probe
from .jobs import run_worker
from .structure_model import installed_structure_model


def analyze_structure(path, output_root, *, separation_path=None, timeout_seconds=1800, model='fold0', window_seconds=180):
    if not 30 <= window_seconds <= 180:
        raise ValueError('Structure window must be between 30 and 180 seconds.')
    started=time.monotonic()
    separated=None
    path=Path(path).resolve()
    metadata=probe(path)
    if not 2 <= metadata['duration_seconds'] <= 1200:
        raise ValueError('Semantic structure supports recordings of 2–1200 seconds within worker resource limits.')
    if model not in {'fold0','ensemble'}:
        raise ValueError('Unknown structure model.')
    from .structure_model import installed_structure_ensemble
    if (installed_structure_ensemble() if model=='ensemble' else installed_structure_model()) is None:
        raise ValueError('Install the structure checkpoint before inference.')
    if separation_path is None:
        from .separation import separate
        separated=separate(path,Path(output_root),timeout_seconds=timeout_seconds)
        separation_path=separated['result_path']
    remaining=timeout_seconds-(time.monotonic()-started)
    if remaining < 1:
        raise TimeoutError('Structure deadline expired after separation.')
    result=run_worker(path,Path(output_root),module='djai.structure_worker',result_name='structure.json',
                      parameters={'separation_path':str(Path(separation_path).resolve()),'model':model,'window_seconds':window_seconds},timeout_seconds=remaining)
    from .worker_publication import publish_pipeline_result
    return publish_pipeline_result(result, path, {
        'pipeline_elapsed_seconds': time.monotonic()-started,
        'separation_resources': separated['resources'] if separated else None}, deadline=started+timeout_seconds)
