"""RED subject for a fixed, evaluation-only Arabic base/turbo comparison.

No public production route or installed model is changed. The factory currently
returns the genuine production adapter and therefore still selects installed
base first. Explicit profile preparation is intentionally unimplemented until
the frozen tests have failed in the parent's guarded cloud execution.
"""
from djai.automatic_analysis import LocalAdapters

PROFILE = 'arabic-base-turbo-heldout-v1'
SCHEMA = 'arabic-backend-profile-v1'
CONFIGURATION = {
    'language': None, 'task': 'transcribe', 'word_timestamps': True,
    'temperature': 0, 'beam_size': 3, 'vocal_gate': .2,
}
MODEL_SPECS = {
    'base': {
        'module': 'djai.lyric_model', 'registry': 'installed_lyric_model',
        'repository': None, 'revision': None,
        'assets': {'base.pt': {
            'bytes': 145262807,
            'sha256': 'ed3a0b6b1c0edf879ad9b11b1af5a0e6ab5db9205f891f668f8b0e6c6326e34e'}},
    },
    'turbo-int8': {
        'module': 'djai.turbo_int8_model', 'registry': 'installed_turbo_int8_model',
        'repository': 'Kernicterus/whisper-large-v3-turbo-ct2-int8',
        'revision': '13adbbd86e0ad62c910282db9cfbc49c1378239d',
        'assets': {
            'README.md': {'bytes': 3462, 'sha256': '5d743a4fcd7549d8aa46896d4ed928004d99b4b9767a72628b72aac9f2c86ced'},
            'config.json': {'bytes': 2263, 'sha256': 'b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e'},
            'preprocessor_config.json': {'bytes': 340, 'sha256': '7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711'},
            'tokenizer.json': {'bytes': 2710337, 'sha256': '297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd'},
            'vocabulary.json': {'bytes': 1068114, 'sha256': 'c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1'},
            'model.bin': {'bytes': 814054531, 'sha256': '7482f978f9493b93b3d0bf68a148a1a62ca02547e8ee981358ff8ef2de8a9418'},
        },
    },
}


def prepare_profile(source_path, *, backend):
    """Bind a physical source and exactly one verified pinned installed backend.

    Intended return: schema_version, profile, backend, source {path,bytes,sha256},
    selection {selection,model,local_assets}, and configuration. No remaining
    time or private resource budget is created. No install/download/fallback.
    """
    raise NotImplementedError('Explicit source-bound comparison inventory is pending actual RED.')


def adapters_for_profile(profile=None):
    """Current behavior retained as the genuine RED subject, including base-first.

    A later implementation will verify a supplied fixed profile, retain its
    original authority, select only its backend for lyrics, and inherit genuine
    LocalAdapters execution with unchanged kwargs and post-execution policy
    validation. None must preserve this exact ordinary default behavior.
    """
    return LocalAdapters()
