"""Observational delegate to the exact installed original Viterbi dispatcher."""
from contextlib import contextmanager
import importlib
import json
import os
from pathlib import Path
from .markers import mark, reprove_librosa_sources


@contextmanager
def observe_original_viterbi():
    mark('child_sequence_module_import_begin')
    sequence = importlib.import_module('librosa.sequence')
    pitch = importlib.import_module('librosa.core.pitch')
    import librosa
    mark('child_sequence_module_import_end', version=librosa.__version__)
    expected = json.loads(os.environ['DJAI_PYIN_MARKER_AUTHORITY'])['installed_librosa_sources']
    if (librosa.__version__ != '0.11.0'
            or str(Path(pitch.__file__).resolve(strict=True)) != expected[0]['identity']['path']
            or str(Path(sequence.__file__).resolve(strict=True)) != expected[1]['identity']['path']
            or pitch.pyin.__globals__['sequence'] is not sequence):
        raise ValueError('Original pYIN/sequence module association differs.')
    original = sequence._viterbi
    if (not hasattr(original, 'py_func')
            or Path(original.py_func.__code__.co_filename).resolve(strict=True) != Path(sequence.__file__).resolve(strict=True)
            or sequence.viterbi.__globals__['_viterbi'] is not original):
        raise ValueError('Original installed Viterbi callable association differs.')
    reprove_librosa_sources()
    calls = 0
    def delegated(*args, **kwargs):
        nonlocal calls
        calls += 1
        mark('viterbi_begin', call=calls)
        try:
            result = original(*args, **kwargs)
        except BaseException as error:
            # Preserve the genuine delegate exception even if an error marker cannot publish.
            try: mark('viterbi_error', call=calls, error_type=type(error).__name__)
            except BaseException: pass
            raise
        mark('viterbi_end', call=calls)
        return result
    sequence._viterbi = delegated
    try:
        yield
    finally:
        owned = sequence._viterbi is delegated
        sequence._viterbi = original
        if not owned or sequence.viterbi.__globals__['_viterbi'] is not original:
            raise ValueError('Diagnostic delegate changed before original restoration.')
        reprove_librosa_sources()
        mark('viterbi_original_restored', calls=calls)
