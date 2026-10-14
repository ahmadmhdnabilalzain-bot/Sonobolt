"""Mandatory root-run ABI/DBN construction gate, no audio or annotation input."""
import hashlib
import importlib.metadata
import inspect
import json
from pathlib import Path
import sys

import madmom
from madmom.ml import hmm
from madmom.features.downbeats import DBNDownBeatTrackingProcessor
from beat_this.model.postprocessor import Postprocessor


def ref(path):
    p = Path(path).resolve()
    raw = p.read_bytes()
    return {'path': str(p), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    if importlib.metadata.version('madmom') != '0.17.dev0+djai.dbncode1':
        raise ValueError('Wrong installed derivative version.')
    package = Path(madmom.__file__).resolve().parent
    if (package / 'models').exists() or any(n.startswith('madmom.models') for n in sys.modules):
        raise ValueError('Excluded trained-model namespace is present.')
    defaults = inspect.signature(DBNDownBeatTrackingProcessor.__init__).parameters
    wanted = {'min_bpm': 55, 'max_bpm': 215, 'num_tempi': 60,
              'transition_lambda': 100, 'observation_lambda': 16,
              'threshold': .05, 'correct': True, 'num_threads': 1}
    for name in ('num_tempi', 'observation_lambda', 'threshold', 'correct'):
        if name not in defaults or defaults[name].default != wanted[name]:
            raise ValueError('Official fixed DBN defaults differ: ' + name)
    direct = DBNDownBeatTrackingProcessor(beats_per_bar=[3, 4], fps=50,
                                        min_bpm=55, max_bpm=215, transition_lambda=100)
    actual = Postprocessor(type='dbn', fps=50)
    # The official single-thread setting is read from **kwargs, not an explicit
    # signature default. Its actual constructor leaves the built-in map intact.
    if direct.map is not map:
        raise ValueError('Actual DBN constructor created a worker pool.')
    if direct is None or actual is None:
        raise ValueError('Real DBN construction did not return objects.')
    if (package / 'models').exists() or any(n.startswith('madmom.models') for n in sys.modules):
        raise ValueError('Actual constructor admitted excluded model material.')
    print(json.dumps({'schema': 'actual-code-only-dbn-abi-construction-v1',
        'status': 'actual_import_and_fixed_constructors_completed',
        'version': importlib.metadata.version('madmom'), 'hypotheses': [3, 4], 'fps': 50,
        'parameters': wanted, 'compiled_hmm': ref(hmm.__file__),
        'madmom_initializer': ref(madmom.__file__),
        'official_dbn_source': ref(inspect.getfile(DBNDownBeatTrackingProcessor)),
        'installed_beat_this_postprocessor': ref(inspect.getfile(Postprocessor)),
        'no_audio_gold_model_or_decoder_inference': True}))


if __name__ == '__main__':
    main()
