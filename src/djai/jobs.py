"""Bounded local inference jobs; only this job's processes may be terminated."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
import psutil
from .audio import ROOT, probe, _hidden
from .cache import file_hash, atomic_json


class WorkerFatalError(RuntimeError):
    """An execution failure optional-model adapters must not suppress."""


class WorkerIntegrityError(WorkerFatalError):
    """Source, code, request, artifact or publication binding failed."""


class WorkerResourceError(WorkerFatalError):
    """The job exceeded a supervised memory, floor or wall-time budget."""


class WorkerCleanupError(WorkerFatalError):
    """Owned identity or bounded exit could not be verified."""


def run_worker(path: Path, output_root: Path, *, module: str, result_name: str, parameters: dict,
               timeout_seconds: float = 1800, memory_mib: int = 3072) -> dict:
    expected = {'djai.stems_worker':'separation.json','djai.htdemucs_worker':'separation.json','djai.lyrics_worker':'lyrics.json',
                'djai.basic_pitch_worker':'polyphonic-notes.json','djai.pitch_worker':'pitch.json','djai.vocal_worker':'sound-evidence.json','djai.structure_worker':'structure.json',
                'djai.beat_frontend_worker':'beat-frontends.json','djai.clap_worker':'similarity.json',
                'djai.lyrics_policy_diagnostic_worker':'lyrics-policy-diagnostic.json',
                'djai.turbo_probe_worker':'turbo-probe.json',
                'djai.veracity_probe_worker':'veracity-probe.json',
                'djai.veracity_activity_worker':'voice-activity.json'}
    if expected.get(module) != result_name:
        raise ValueError('Unsupported local worker.')
    if not 1 <= timeout_seconds <= 14400 or not 512 <= memory_mib <= 6144:
        raise ValueError('Invalid worker resource settings.')
    path = path.resolve()
    source = probe(path)
    identity = file_hash(path)
    before = path.stat()
    destination = output_root.resolve()/('job-'+uuid.uuid4().hex)
    destination.mkdir(parents=True, exist_ok=False)
    job = dict(parameters, source=str(path), source_sha256=identity, destination=str(destination))
    atomic_json(destination/'job.json', job)
    status_path = destination/'job-status.json'
    status = {'status': 'running', 'source_sha256': identity, 'limits': {'timeout_seconds': timeout_seconds,
              'memory_mib': memory_mib, 'available_memory_floor_mib': 256}}
    atomic_json(status_path, status)
    environment = dict(os.environ, OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', PYTHONUTF8='1')
    started = time.monotonic()
    peak = 0
    process = None
    try:
        with (destination/'worker.log').open('w', encoding='utf-8') as log:
            process = subprocess.Popen([sys.executable, '-m', module, str(destination/'job.json')],
                        cwd=ROOT, env=environment, stdout=log, stderr=log, **_hidden())
            monitored = psutil.Process(process.pid)
            while process.poll() is None:
                try:
                    group = [monitored]+monitored.children(recursive=True)
                    rss = sum(p.memory_info().rss for p in group if p.is_running())
                    peak = max(peak, rss)
                except psutil.NoSuchProcess:
                    pass
                if peak > memory_mib*1024**2:
                    raise ValueError('Worker exceeded its process memory budget.')
                if psutil.virtual_memory().available < 256*1024**2:
                    raise ValueError('Worker stopped at the available-memory floor.')
                if time.monotonic()-started > timeout_seconds:
                    raise ValueError('Worker exceeded its time budget.')
                time.sleep(.2)
            if process.returncode:
                error_path = destination/'worker-error.json'
                detail = json.loads(error_path.read_text(encoding='utf-8'))['error'] if error_path.exists() else 'See worker.log.'
                raise ValueError('Inference worker failed: '+detail)
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or file_hash(path) != identity:
            raise ValueError('Original source changed during inference.')
        result = json.loads((destination/result_name).read_text(encoding='utf-8'))
        if result.get('source_sha256') != identity or result.get('status') != 'complete':
            raise ValueError('Worker returned incomplete or mismatched results.')
        result['result_path'] = str(destination/result_name)
        result['resources'] = {'peak_process_tree_rss_mib': peak/1024**2, 'elapsed_seconds': time.monotonic()-started}
        atomic_json(destination/result_name, result)
        status.update(status='complete', resources=result['resources'])
        return result
    except BaseException as exc:
        status.update(status='cancelled' if isinstance(exc, KeyboardInterrupt) else 'failed', error=str(exc),
                      resources={'peak_process_tree_rss_mib':peak/1024**2,'elapsed_seconds':time.monotonic()-started})
        raise
    finally:
        if process is not None and process.poll() is None:
            try:
                descendants = psutil.Process(process.pid).children(recursive=True)
            except psutil.NoSuchProcess:
                descendants = []
            for child in descendants:
                try:
                    child.kill()
                except psutil.NoSuchProcess:
                    pass
            process.kill()
            process.wait()
        atomic_json(status_path, status)
