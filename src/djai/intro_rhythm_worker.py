"""Supervised intro-only rhythm estimate from an installed local checkpoint.

This worker does not install models, call APIs or run broad musical analysis.
Beat/downbeat predictions remain hypotheses for the preparation planner.
"""
from copy import deepcopy
import json
from pathlib import Path
import sys

from .audio import ANALYSIS_RATE, load_audio
from .cache import atomic_json, file_hash
from .models import installed_model, beat_this_rhythm


def work(job):
    destination = Path(job['destination']).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    try:
        output = destination / 'intro-rhythm.json'
        if output.exists():
            raise ValueError('Intro rhythm publication requires a new output file.')
        # Missing runtime admission fails before any audio decoding.
        installed = installed_model()
        if installed is None:
            raise ValueError('An installed local beat checkpoint is required; no model is downloaded.')
        checkpoint, manifest = installed
        checkpoint = Path(checkpoint).resolve(strict=True)
        manifest = deepcopy(manifest)
        checkpoint_hash = manifest.get('sha256')
        if (not isinstance(checkpoint_hash, str) or len(checkpoint_hash) != 64
                or any(character not in '0123456789abcdef' for character in checkpoint_hash)
                or file_hash(checkpoint) != checkpoint_hash):
            raise ValueError('Installed checkpoint identity differs before decoding.')
        source = Path(job['source']).resolve(strict=True)
        identity = job['source_sha256']
        if (not isinstance(identity, str) or len(identity) != 64
                or any(character not in '0123456789abcdef' for character in identity)
                or file_hash(source) != identity):
            raise ValueError('Source identity differs before decoding.')
        atomic_json(destination / 'worker-progress.json', {'stage': 'decode', 'kind': 'intro-rhythm'})
        metadata, _, signal, warnings = load_audio(source)
        if (metadata.get('sha256') != identity or file_hash(source) != identity
                or file_hash(checkpoint) != checkpoint_hash):
            raise ValueError('Source or installed checkpoint changed during decoding.')
        atomic_json(destination / 'worker-progress.json', {'stage': 'inference', 'kind': 'intro-rhythm'})
        rhythm = beat_this_rhythm(signal, ANALYSIS_RATE, checkpoint, manifest)
        if (file_hash(source) != identity or file_hash(checkpoint) != checkpoint_hash
                or manifest.get('sha256') != checkpoint_hash):
            raise ValueError('Source or installed checkpoint changed during inference.')
        if not isinstance(rhythm, dict) or rhythm.get('status') not in ('estimated', 'unavailable'):
            raise ValueError('Installed rhythm estimator returned an unsupported result.')
        result = {'status': 'complete', 'source_sha256': identity, 'source': metadata,
                  'analysis': {'rhythm': rhythm}, 'model': manifest,
                  'warnings': warnings, 'professional_qualified': False,
                  'limitations': ['Beat/downbeat estimates do not certify meter, cue placement or groove.',
                                  'An unavailable estimate is not a supported intro grid.',
                                  'No loudness, lyrics, stem separation or perceptual reviewer is run here.']}
        # Refuse NaN and unserializable model results before success publication.
        json.dumps(result, allow_nan=False)
        atomic_json(output, result)
        return result
    except Exception as error:
        atomic_json(destination / 'worker-error.json', {'error': str(error), 'type': type(error).__name__})
        raise


if __name__ == '__main__':
    work(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
