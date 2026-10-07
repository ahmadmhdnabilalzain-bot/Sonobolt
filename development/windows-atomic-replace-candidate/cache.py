"""Content/configuration/code-aware local cache; atomic, disposable entries."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import tempfile
from functools import lru_cache
from time import sleep as _replace_sleep

from .audio import ROOT, executable
from .contracts import validate_report


_WINDOWS_REPLACE = os.name == 'nt'


def _replace_json(temporary, path):
    """Retain atomic replacement while briefly allowing Windows readers to close.

    Four attempts share the same already flushed temporary file. Persistent
    denial and other filesystem errors propagate; the destination is never
    deleted or rewritten in place. The maximum added sleep is 70 milliseconds.
    """
    delays = (.01, .02, .04)
    for attempt in range(4):
        try:
            os.replace(temporary, path)
            return
        except PermissionError as error:
            if (not _WINDOWS_REPLACE or getattr(error, 'winerror', None) not in {5, 32, 33}
                    or attempt == 3):
                raise
            _replace_sleep(delays[attempt])


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


@lru_cache(maxsize=8)
def _decoder_hash(path: str, size: int, modified: int) -> str:
    return file_hash(Path(path))


def fingerprint(configuration: dict) -> str:
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob('*.py')):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    versions = {}
    for name in ('numpy', 'scipy', 'librosa', 'soundfile', 'torch', 'torchaudio', 'beat-this', 'openai-whisper', 'tiktoken', 'faster-whisper', 'ctranslate2', 'tokenizers', 'all-in-one-infer', 'madmom-infer', 'demucs-infer', 'omegaconf', 'onnxruntime', 'soxr'):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    decoders = {}
    for name in ('ffmpeg', 'ffprobe'):
        path = Path(executable(name)).resolve()
        stat = path.stat()
        decoders[name] = _decoder_hash(str(path), stat.st_size, stat.st_mtime_ns)
    digest.update(json.dumps({'configuration': configuration, 'libraries': versions, 'decoders': decoders}, sort_keys=True).encode())
    return digest.hexdigest()


def atomic_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix='.write-', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(data, stream, ensure_ascii=False, allow_nan=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        _replace_json(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


class AnalysisCache:
    def __init__(self, root: Path | None = None):
        self.root = root or ROOT / '.runtime' / 'cache'

    def _path(self, audio_hash: str, configuration_hash: str) -> Path:
        key = hashlib.sha256((audio_hash + configuration_hash).encode()).hexdigest()
        return self.root / key[:2] / (key + '.json')

    def get(self, audio_hash: str, configuration_hash: str) -> dict | None:
        path = self._path(audio_hash, configuration_hash)
        try:
            if path.stat().st_size > 32 * 1024 ** 2:
                return None
            envelope = json.loads(path.read_text(encoding='utf-8'))
            if envelope['configuration_hash'] != configuration_hash or envelope['audio_hash'] != audio_hash:
                return None
            report = envelope['report']
            validate_report(report)
            if report['source']['sha256'] != audio_hash:
                return None
            return deepcopy(report)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    def put(self, report: dict, configuration_hash: str) -> None:
        validate_report(report)
        audio_hash = report['source']['sha256']
        atomic_json(self._path(audio_hash, configuration_hash),
                    {'audio_hash': audio_hash, 'configuration_hash': configuration_hash, 'report': report})
