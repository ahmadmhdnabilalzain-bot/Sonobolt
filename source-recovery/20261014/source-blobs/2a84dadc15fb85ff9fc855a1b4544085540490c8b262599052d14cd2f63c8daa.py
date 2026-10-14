"""Explicit model setup; analysis only loads verified local checkpoints."""
from __future__ import annotations

from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import tempfile
import urllib.request

from .audio import ROOT
from .cache import atomic_json, file_hash

MODEL_URL = 'https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/small0.ckpt'
MODEL_ROOT = ROOT / 'models' / 'beat-this-small0'


def installed_model() -> tuple[Path, dict] | None:
    manifest_path = MODEL_ROOT / 'manifest.json'
    if not manifest_path.exists():
        return None
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    checkpoint = MODEL_ROOT / 'small0.ckpt'
    if not checkpoint.is_file() or file_hash(checkpoint) != manifest.get('sha256'):
        raise ValueError('Local beat model integrity check failed. Reinstall with djai install-model.')
    return checkpoint, manifest


def install_model() -> dict:
    try:
        current = installed_model()
    except (ValueError, OSError):
        current = None  # Explicit setup may repair a damaged local installation.
    if current:
        return current[1]
    importlib.metadata.version('beat-this')  # Fail before download if runtime is absent.
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=MODEL_ROOT, suffix='.download', delete=False) as target:
            temporary = Path(target.name)
            with urllib.request.urlopen(MODEL_URL, timeout=60) as response:
                count = 0
                for chunk in iter(lambda: response.read(1024 * 1024), b''):
                    count += len(chunk)
                    if count > 32 * 1024 ** 2:
                        raise ValueError('Checkpoint exceeds the 32 MB small-model download budget.')
                    target.write(chunk)
        if temporary.stat().st_size < 1024:
            raise ValueError('Downloaded checkpoint is unexpectedly small.')
        digest = file_hash(temporary)
        temporary.replace(MODEL_ROOT / 'small0.ckpt')
        manifest = {'name': 'Beat This! small0', 'sha256': digest, 'bytes': count,
                    'source_url': MODEL_URL, 'code_version': importlib.metadata.version('beat-this'),
                    'license': 'MIT (code and published weights, per publisher)',
                    'license_source': 'https://github.com/CPJKU/beat_this#license',
                    'installed_at': datetime.now(timezone.utc).isoformat(), 'device': 'cpu',
                    'coverage': 'Publisher training excludes GTZAN; local real-music evaluation pending.',
                    'integrity_note': 'SHA-256 records this TLS download; no independent publisher digest was supplied.'}
        atomic_json(MODEL_ROOT / 'manifest.json', manifest)
        return manifest
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def beat_this_rhythm(y, sr: int, checkpoint: Path, manifest: dict, *, cpu_threads: int = 4) -> dict:
    if type(cpu_threads) is not int or cpu_threads not in (2, 4):
        raise ValueError('Beat model threads must be two or the original four-thread default.')
    import numpy as np
    result = {'status': 'unavailable', 'bpm': None, 'alternatives_bpm': [], 'beats_seconds': [],
              'downbeats_seconds': [], 'local_tempo': [], 'periodicity_score': None,
              'score_kind': 'uncalibrated_model', 'method': 'Beat This! small0, CPU, no DBN; local checkpoint.',
              'checkpoint_sha256': manifest['sha256'],
              'limitations': ['Beat/downbeat positions are model hypotheses, not calibrated probabilities.',
                              'Meter and groove labels are not implemented.',
                              'Global BPM summarizes inter-beat intervals; local estimates can contain metrical errors.',
                              'Real-music and Arabic accuracy have not yet been measured locally.']}
    if len(y) / sr < 3 or np.max(np.abs(y), initial=0) < 1e-5:
        return result
    # This path is deliberately checked locally before invoking upstream code,
    # whose convenience shortnames would otherwise trigger a network download.
    if not checkpoint.is_file() or file_hash(checkpoint) != manifest['sha256']:
        raise ValueError('Checkpoint disappeared or changed before inference.')
    import torch
    from beat_this.inference import Audio2Beats
    torch.set_num_threads(cpu_threads)
    model = Audio2Beats(checkpoint_path=str(checkpoint), device='cpu', dbn=False)
    beats, downbeats = model(y, sr)
    duration = len(y) / sr
    beats = np.unique(np.asarray(beats, dtype=float))
    beats = beats[(beats >= 0) & (beats <= duration)]
    downbeats = np.unique(np.asarray(downbeats, dtype=float))
    downbeats = downbeats[(downbeats >= 0) & (downbeats <= duration)]
    if len(beats) < 4:
        return result
    intervals = np.diff(beats)
    bpm = float(60 / np.median(intervals))
    result.update(status='estimated', bpm=round(bpm, 3),
                  alternatives_bpm=[round(v, 3) for v in (bpm/2, bpm*2) if 30 <= v <= 300],
                  beats_seconds=[round(float(v), 6) for v in beats],
                  downbeats_seconds=[round(float(v), 6) for v in downbeats],
                  local_tempo=[{'time_seconds': round(float((a+b)/2), 6), 'bpm': round(float(60/(b-a)), 3)}
                               for a, b in zip(beats, beats[1:])])
    return result
