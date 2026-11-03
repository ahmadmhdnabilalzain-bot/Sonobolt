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


FINAL0_MODEL_URL = 'https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/final0.ckpt'
FINAL0_MODEL_ROOT = ROOT / 'models' / 'beat-this-final0'
FINAL0_EXPECTED_BYTES = 81058141
FINAL0_EXPECTED_SHA256 = '8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'


def _profile(profile):
    # Resolve legacy constants at call time; callers may use a different root.
    if profile == 'small0':
        return MODEL_ROOT, MODEL_URL, 'small0.ckpt', 32 * 1024 ** 2
    if profile == 'final0':
        return FINAL0_MODEL_ROOT, FINAL0_MODEL_URL, 'final0.ckpt', 128 * 1024 ** 2
    raise ValueError('Unsupported beat checkpoint profile.')


def _verify_final0(checkpoint, manifest):
    if (type(manifest) is not dict or checkpoint.is_symlink() or not checkpoint.is_file()
            or checkpoint.stat().st_size != FINAL0_EXPECTED_BYTES
            or manifest.get('checkpoint_profile') != 'final0'
            or manifest.get('name') != 'Beat This! final0'
            or manifest.get('source_url') != FINAL0_MODEL_URL
            or manifest.get('device') != 'cpu'
            or type(manifest.get('code_version')) is not str or not manifest.get('code_version')
            or type(manifest.get('bytes')) is not int
            or manifest.get('bytes') != FINAL0_EXPECTED_BYTES
            or manifest.get('sha256') != FINAL0_EXPECTED_SHA256
            or file_hash(checkpoint) != FINAL0_EXPECTED_SHA256):
        raise ValueError('Local final0 checkpoint profile/identity differs.')


def installed_model(*, profile='small0') -> tuple[Path, dict] | None:
    root, _, filename, _ = _profile(profile)
    manifest_path = root / 'manifest.json'
    if not manifest_path.exists():
        return None
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    checkpoint = root / filename
    if profile == 'final0':
        if manifest_path.is_symlink():
            raise ValueError('Local final0 checkpoint profile/identity differs.')
        _verify_final0(checkpoint, manifest)
    if not checkpoint.is_file() or file_hash(checkpoint) != manifest.get('sha256'):
        raise ValueError('Local beat model integrity check failed. Reinstall with djai install-model.')
    return checkpoint, manifest


def install_model(*, profile='small0') -> dict:
    root, url, filename, maximum_bytes = _profile(profile)
    try:
        current = installed_model() if profile == 'small0' else installed_model(profile=profile)
    except (ValueError, OSError):
        current = None  # Explicit setup may repair a damaged local installation.
    if current:
        return current[1]
    importlib.metadata.version('beat-this')  # Fail before download if runtime is absent.
    root.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=root, suffix='.download', delete=False) as target:
            temporary = Path(target.name)
            with urllib.request.urlopen(url, timeout=60) as response:
                count = 0
                for chunk in iter(lambda: response.read(1024 * 1024), b''):
                    count += len(chunk)
                    if count > maximum_bytes:
                        raise ValueError('Checkpoint exceeds the 32 MB small-model download budget.'
                                         if profile == 'small0' else 'Checkpoint exceeds the 128 MiB final0 download budget.')
                    target.write(chunk)
        if temporary.stat().st_size < 1024:
            raise ValueError('Downloaded checkpoint is unexpectedly small.')
        digest = file_hash(temporary)
        if profile == 'final0' and (count != FINAL0_EXPECTED_BYTES or digest != FINAL0_EXPECTED_SHA256):
            raise ValueError('Downloaded final0 differs from observed received-and-read-back bytes.')
        temporary.replace(root / filename)
        manifest = {'name': 'Beat This! '+profile, 'sha256': digest, 'bytes': count,
                    'source_url': url, 'code_version': importlib.metadata.version('beat-this'),
                    'license': 'MIT (code and published weights, per publisher)',
                    'license_source': 'https://github.com/CPJKU/beat_this#license',
                    'installed_at': datetime.now(timezone.utc).isoformat(), 'device': 'cpu',
                    'coverage': 'Publisher training excludes GTZAN; local real-music evaluation pending.',
                    'integrity_note': 'SHA-256 records this TLS download; no independent publisher digest was supplied.'}
        if profile == 'final0':
            manifest.update(checkpoint_profile=profile,
                integrity_basis='observed_received_and_read_back_bytes_2026-10-09',
                publisher_sha256=None)
        atomic_json(root / 'manifest.json', manifest)
        return manifest
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def beat_this_rhythm(y, sr: int, checkpoint: Path, manifest: dict, *, checkpoint_profile='small0') -> dict:
    _profile(checkpoint_profile)
    if (checkpoint_profile == 'small0' and isinstance(manifest, dict)
            and 'checkpoint_profile' in manifest and manifest['checkpoint_profile'] != 'small0'):
        raise ValueError('Beat checkpoint manifest conflicts with requested profile.')
    if checkpoint_profile == 'final0':
        _verify_final0(checkpoint, manifest)
    import numpy as np
    result = {'status': 'unavailable', 'bpm': None, 'alternatives_bpm': [], 'beats_seconds': [],
              'downbeats_seconds': [], 'local_tempo': [], 'periodicity_score': None,
              'score_kind': 'uncalibrated_model', 'method': 'Beat This! '+checkpoint_profile+', CPU, no DBN; local checkpoint.',
              'checkpoint_sha256': manifest['sha256'],
              'limitations': ['Beat/downbeat positions are model hypotheses, not calibrated probabilities.',
                              'Meter and groove labels are not implemented.',
                              'Global BPM summarizes inter-beat intervals; local estimates can contain metrical errors.',
                              'Real-music and Arabic accuracy have not yet been measured locally.']}
    if checkpoint_profile == 'final0':
        result.update(checkpoint_profile=checkpoint_profile, checkpoint_bytes=manifest['bytes'])
    if len(y) / sr < 3 or np.max(np.abs(y), initial=0) < 1e-5:
        return result
    # This path is deliberately checked locally before invoking upstream code,
    # whose convenience shortnames would otherwise trigger a network download.
    if not checkpoint.is_file() or file_hash(checkpoint) != manifest['sha256']:
        raise ValueError('Checkpoint disappeared or changed before inference.')
    import torch
    from beat_this.inference import Audio2Beats
    torch.set_num_threads(4)
    if checkpoint_profile == 'small0':
        model = Audio2Beats(checkpoint_path=str(checkpoint), device='cpu', dbn=False)
    else:
        model = Audio2Beats(checkpoint_path=str(checkpoint), device='cpu', float16=False, dbn=False)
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
