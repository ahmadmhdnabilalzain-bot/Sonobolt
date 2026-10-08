"""Invented publisher-schema rows; no authentic lyrics or recordings."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location('_jam_publisher_original_fixture', HERE / 'harness.py')
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)
REVISION = '28302224954ef050fe752d1628dd9bac4fc8c02b'


def rows():
    return [
        {'name': 'fixture-out', 'file_name': 'subsets/en/audio/fixture-out.mp3',
         'artist': 'Invented Out', 'title': 'Synthetic Out', 'language': 'en', 'license_type': 'CC BY',
         'text': 'invented first\ninvented last\n',
         'lines': [{'start': .5, 'end': 3., 'text': 'invented first\n'},
                   {'start': 3., 'end': 3.2, 'text': ''},
                   {'start': 20., 'end': 20.5, 'text': 'invented last\n'}]},
        {'name': 'fixture-in', 'file_name': 'subsets/fr/audio/fixture-in.mp3',
         'artist': 'Invented In', 'title': 'Synthetic In', 'language': 'fr', 'license_type': 'CC BY',
         'text': 'invented incoming\n', 'lines': [{'start': 1., 'end': 39., 'text': 'invented incoming\n'}]},
        {'name': 'fixture-unselected', 'file_name': 'subsets/de/audio/fixture-unselected.mp3',
         'artist': 'Invented Other', 'title': 'Synthetic Other', 'language': 'de', 'license_type': 'CC BY-SA',
         'text': 'not selected\n', 'lines': [{'start': 5., 'end': 6., 'text': 'not selected\n'}]},
    ]


def save_rows(path, value):
    path.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in value), encoding='utf-8')
    return f.identity(path)


def metadata(tmp_path, paths):
    raw = tmp_path / 'publisher-metadata.jsonl'
    content = rows()
    descriptor = {'schema_version': 'jam-alt-publisher-reference-v1',
        'publisher_revision': REVISION, 'metadata_reference': save_rows(raw, content),
        'metadata_row_count': 3, 'mapping_policy': 'jam-alt-full-ordered-line-envelopes-v1',
        'sources': [{
            'id': row['name'], 'publisher_repository_path': row['file_name'],
            'artist': row['artist'], 'title': row['title'], 'language': row['language'],
            'source_sha256': f.identity(path)['sha256'], 'duration_seconds': 40.,
            'license': {'family': 'CC BY', 'version': '3.0',
                        'url': 'http://creativecommons.org/licenses/by/3.0/'}
        } for row, path in zip(content[:2], paths)],
        'scope': {'annotation_unit': 'lyric_line_envelope', 'unannotated_time': 'unknown',
            'development_reuse': True, 'pretraining_overlap': 'unknown',
            'population_acceptance': False, 'arabic': False}}
    return descriptor, content


def pure_case(tmp_path):
    paths = f.recordings(tmp_path)
    descriptor, content = metadata(tmp_path, paths)
    source_rows = [f.identity(path) for path in paths]
    geometry = [{'source_sha256': row['sha256'], 'duration_seconds': 40.} for row in source_rows]
    api = f.load('_jam_publisher_api_' + tmp_path.name.replace('-', '_'), 'publisher_reference.py')
    return api, descriptor, source_rows, geometry, content


def connected(tmp_path, monkeypatch, *, legacy=False):
    # Private copies make the parser-code mutation test safe for the frozen
    # candidate and other tests. ROOT is metadata for the original production
    # source/pins; genuine execution functions are not replaced.
    private = tmp_path / 'private-candidate'
    private.mkdir()
    for name in ['driver_candidate.py', 'scorer_candidate.py', 'publisher_reference.py',
                 'SOURCE-PINS.json', 'FIXED-PROTOCOL.json']:
        shutil.copyfile(HERE / name, private / name)
    monkeypatch.setattr(f, 'HERE', private)
    case = f.connected(tmp_path, monkeypatch)
    module, protocol, context, adapters, reader, state = case
    module.ROOT = ROOT
    descriptor, _ = metadata(tmp_path, [Path(row['path']) for row in protocol['source_rows']])
    state['raw_reads'] = []
    if legacy:
        return case, descriptor, private
    protocol['reference'] = deepcopy(descriptor)
    raw_path = Path(descriptor['metadata_reference']['path'])
    real_open = Path.open

    def observe_open(path, *args, **kwargs):
        if path == raw_path:
            mode = args[0] if args else kwargs.get('mode', 'r')
            if 'r' in mode:
                assert len(state['analysis']) == len(state['render']) == 2
                assert len(state['plan']) == len(state['select']) == 1
                for label in ('baseline', 'candidate'):
                    saved = tmp_path / 'diagnostic' / 'predictions' / (label + '.json')
                    prediction = json.loads(saved.read_bytes())
                    assert prediction['label'] == label and prediction['plan_sha256'] == f.digest(prediction['plan'])
                    assert prediction['rendered']['output_sha256'] == f.identity(prediction['rendered']['path'])['sha256']
                state['raw_reads'].append('after-two-frozen-predictions')
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', observe_open)
    return (module, protocol, context, adapters, None, state), descriptor, private
