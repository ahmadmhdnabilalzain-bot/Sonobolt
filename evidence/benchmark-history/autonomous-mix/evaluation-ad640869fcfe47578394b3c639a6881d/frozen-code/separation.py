"""Public broad-source separation entry point."""
from pathlib import Path
from .stem_model import installed_stem_model
from .jobs import run_worker


def separate(path: Path, output_root: Path, *, segment_seconds: float = 2,
             timeout_seconds: float = 1800, memory_mib: int = 3072, model: str = "hdemucs") -> dict:
    if model not in {'hdemucs','htdemucs'}:
        raise ValueError('Unknown separation model.')
    if model == 'htdemucs':
        from .htdemucs_model import installed_htdemucs
        if installed_htdemucs() is None:
            raise ValueError('Original HTDemucs model missing. Run install-htdemucs first.')
        return run_worker(path, output_root, module='djai.htdemucs_worker', result_name='separation.json',
                          parameters={'overlap': .25}, timeout_seconds=timeout_seconds, memory_mib=memory_mib)
    if not 1 <= segment_seconds <= 8:
        raise ValueError('Invalid separation resource settings.')
    if installed_stem_model() is None:
        raise ValueError('Stem model missing. Run install-stem-model first.')
    return run_worker(path, output_root, module='djai.stems_worker', result_name='separation.json',
                      parameters={'segment_seconds': segment_seconds, 'overlap': .25},
                      timeout_seconds=timeout_seconds, memory_mib=memory_mib)
