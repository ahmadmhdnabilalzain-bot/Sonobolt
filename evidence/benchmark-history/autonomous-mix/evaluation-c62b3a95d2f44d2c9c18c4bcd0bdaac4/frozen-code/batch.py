"""Sequential folder analysis with atomic progress and content-aware resume."""
from pathlib import Path
from .cache import atomic_json
from .engine import analyze, save_report

EXTENSIONS = {'.wav', '.mp3', '.flac', '.m4a', '.aac', '.ogg', '.aiff', '.aif', '.opus'}


def analyze_folder(source: Path, destination: Path, *, rhythm_method: str = 'auto') -> dict:
    if not source.is_dir():
        raise ValueError('Batch source must be a folder.')
    files = sorted(p for p in source.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONS)
    if not files:
        raise ValueError('No supported recordings found in the folder.')
    destination.mkdir(parents=True, exist_ok=True)
    ledger = {'version': '1.0.0', 'source': str(source.resolve()), 'status': 'running', 'items': []}
    # Resume uses validated content/configuration cache, not stale success flags.
    for audio in files:
        row = {'audio': str(audio.resolve()), 'status': 'failed'}
        try:
            result = analyze(audio, rhythm_method=rhythm_method)
            folder = save_report(result, destination, audio)
            row.update(status='complete', report=str(folder), cache_hit=result['processing']['cache_hit'])
        except (ValueError, OSError, RuntimeError) as exc:
            row['error'] = str(exc)
        ledger['items'].append(row)
        atomic_json(destination / 'batch-progress.json', ledger)
    ledger['status'] = 'complete_with_errors' if any(r['status'] == 'failed' for r in ledger['items']) else 'complete'
    atomic_json(destination / 'batch-progress.json', ledger)
    return ledger
