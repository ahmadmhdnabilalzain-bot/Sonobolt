"""Explicit-control transition workflow; musical planning is a separate layer."""
from pathlib import Path
import uuid
import re
from .deck import prepare_deck
from .render import render_transition
from .cache import atomic_json, file_hash, fingerprint
from .quality import loudness


def transition(first, second, output_root, *, first_start=0., second_start=0.,
               first_duration=30., second_duration=30., second_tempo=1., overlap=8., expected_source_sha256=None,
               outgoing_filter=None):
    if expected_source_sha256 is not None:
        if len(expected_source_sha256)!=2 or any(not isinstance(v,str) or not re.fullmatch('[0-9a-f]{64}',v) for v in expected_source_sha256):
            raise ValueError('Expected source identities must contain two SHA-256 digests.')
    folder = Path(output_root).resolve() / ('transition-' + uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    record = {'status': 'running', 'folder': str(folder), 'configuration': {
        'first_start': first_start, 'second_start': second_start,
        'first_duration': first_duration, 'second_duration': second_duration,
        'second_tempo': second_tempo, 'overlap': overlap,'outgoing_filter':outgoing_filter}}
    if expected_source_sha256 is not None:
        record['expected_source_sha256']=list(expected_source_sha256)
    atomic_json(folder/'performance.json', record)
    try:
        if expected_source_sha256 is not None and [file_hash(Path(first)),file_hash(Path(second))]!=list(expected_source_sha256):
            raise ValueError('Source identity changed after pulse analysis.')
        a = prepare_deck(first, folder/'deck-a.wav', start_seconds=first_start, duration_seconds=first_duration)
        b = prepare_deck(second, folder/'deck-b.wav', start_seconds=second_start,
                         duration_seconds=second_duration, tempo=second_tempo)
        if expected_source_sha256 is not None and [a['source_sha256'],b['source_sha256']]!=list(expected_source_sha256):
            raise ValueError('Prepared deck identity does not match the analyzed source.')
        outgoing=folder/'deck-a.wav'
        if outgoing_filter is not None:
            from .deck_filter import filter_outgoing_deck
            if not isinstance(outgoing_filter,dict) or set(outgoing_filter)!={'mode','start_hz','end_hz'}:
                raise ValueError('Outgoing filter needs exactly mode, start_hz and end_hz controls.')
            record['effects']=[filter_outgoing_deck(outgoing,folder/'deck-a-filtered.wav',
                overlap_seconds=overlap,**outgoing_filter)]
            outgoing=folder/'deck-a-filtered.wav'
        result = render_transition(outgoing, folder/'deck-b.wav', folder/'transition.wav', overlap)
        record.update(status='complete', decks=[a, b], render=result,
                      implementation_fingerprint=fingerprint(record['configuration']),
                      output_sha256=file_hash(folder/'transition.wav'),
                      loudness=loudness(folder/'transition.wav', result['duration_seconds']),
                      limits=['Explicit cue/tempo controls only; no automatic beat/phrase alignment or transition selection.',
                              'Bass exchange and an optional explicit outgoing filter sweep are implemented; automatic technique selection remains unfinished.'])
    except Exception as exc:
        record.update(status='failed', error=f'{type(exc).__name__}: {exc}')
        atomic_json(folder/'performance.json', record)
        raise
    atomic_json(folder/'performance.json', record)
    return record
