"""One explicitly frozen short-input resource probe, with no accuracy claim."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys
import uuid

from djai.audio import ROOT, executable
from djai.cache import atomic_json, file_hash
from djai.veracity_model import installed_veracity_model

OUT = ROOT / 'benchmarks/veracity-resource-probe'
PROTOCOL = OUT / 'protocol.json'
PREPARED = ROOT / 'benchmarks/jam-alt-pilot/prepared.json'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def identity():
    model = installed_veracity_model()
    if model is None:
        raise ValueError('Verified assets required before probe.')
    return {
        'model': model,
        'code': {str(p): file_hash(p) for p in [Path(__file__), *sorted((ROOT / 'src/djai').glob('*.py'))]},
        'python': sys.version, 'python_sha256': file_hash(Path(sys.executable)),
        'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions() if d.metadata['Name']},
        'decoders': {name: {'path': executable(name), 'sha256': file_hash(Path(executable(name)))}
                     for name in ('ffmpeg', 'ffprobe')},
    }


def freeze():
    if PROTOCOL.exists():
        raise FileExistsError('Preserve the frozen resource protocol.')
    data = read(PREPARED)
    clip = next(c for song in data['items'] for c in song['excerpts'] if c['id'] == 'en-line-000')
    if file_hash(Path(clip['excerpt_file'])) != clip['excerpt_sha256']:
        raise ValueError('Prepared probe source changed.')
    protocol = {
        'status': 'frozen_before_checkpoint_loading', 'identity': identity(),
        'prepared_sha256': file_hash(PREPARED),
        'source': {'id': clip['id'], 'path': clip['excerpt_file'], 'sha256': clip['excerpt_sha256'],
                   'duration_seconds': clip['clip_duration_seconds']},
        'resources': {'timeout_seconds': 600, 'memory_mib': 3072, 'available_memory_floor_mib': 256},
        'scope': 'Known 1.51-second accompanied clip; restricted load, edge handling and CPU resources only. No accuracy or threshold tuning.',
    }
    OUT.mkdir(parents=True, exist_ok=True)
    with PROTOCOL.open('x', encoding='utf-8') as stream:
        json.dump(protocol, stream, ensure_ascii=False, indent=2, allow_nan=False)
    snapshot = OUT / 'frozen-code'
    snapshot.mkdir(exist_ok=False)
    for original, digest in protocol['identity']['code'].items():
        path = Path(original)
        target = snapshot / path.resolve().relative_to(ROOT.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        data = path.read_bytes()
        with target.open('xb') as stream:
            stream.write(data)
        if file_hash(target) != digest:
            raise ValueError('Source changed during snapshot.')
    atomic_json(snapshot / 'manifest.json', {'protocol_sha256': file_hash(PROTOCOL), 'files': protocol['identity']['code']})
    print(PROTOCOL, file_hash(PROTOCOL), flush=True)


def check(protocol):
    if read(PROTOCOL) != protocol or identity() != protocol['identity'] or file_hash(PREPARED) != protocol['prepared_sha256']:
        raise ValueError('Frozen code/model/runtime/reference changed.')
    if file_hash(Path(protocol['source']['path'])) != protocol['source']['sha256']:
        raise ValueError('Frozen source changed.')
    for original, digest in protocol['identity']['code'].items():
        path = OUT / 'frozen-code' / Path(original).resolve().relative_to(ROOT.resolve())
        if file_hash(path) != digest:
            raise ValueError('Frozen source snapshot changed.')


def run(protocol):
    from djai.jobs import run_worker
    check(protocol)
    folder = OUT / ('evaluation-' + uuid.uuid4().hex)
    folder.mkdir()
    result = {'status': 'running', 'protocol_sha256': file_hash(PROTOCOL), 'final_freeze_verified': False,
              'source': protocol['source'], 'evidence': []}
    atomic_json(folder / 'results.json', result)
    try:
        try:
            value = run_worker(Path(protocol['source']['path']), folder, module='djai.veracity_probe_worker',
                               result_name='veracity-probe.json', parameters={}, timeout_seconds=600, memory_mib=3072)
            result.update(status='complete', result_path=value['result_path'],
                          result_sha256=file_hash(Path(value['result_path'])), resources=value['resources'])
        except BaseException as error:
            result.update(status='failed' if isinstance(error, Exception) else 'cancelled',
                          error={'type': type(error).__name__, 'message': str(error)})
            if not isinstance(error, Exception):
                raise
        finally:
            try:
                paths = sorted(folder.glob('job-*/*'))
            except Exception as error:
                paths = []
                result['evidence_enumeration_error'] = str(error)
            for path in paths:
                entry = {'path': str(path)}
                try:
                    if not path.is_file():
                        continue
                    entry.update(sha256=file_hash(path), bytes=path.stat().st_size)
                    if path.name in {'job-status.json', 'worker-error.json', 'job.json'}:
                        try:
                            entry['record'] = read(path)
                        except Exception as error:
                            entry['json_read_error'] = str(error)
                except Exception as error:
                    entry['hash_error'] = str(error)
                result['evidence'].append(entry)
        check(protocol)
        if result.get('evidence_enumeration_error') or not result['evidence']:
            raise ValueError('Probe evidence unavailable.')
        for entry in result['evidence']:
            if 'sha256' not in entry or file_hash(Path(entry['path'])) != entry['sha256']:
                raise ValueError('Probe evidence identity unavailable/changed.')
        result['final_freeze_verified'] = True
    except BaseException as error:
        result['final_verification_error'] = {'type': type(error).__name__, 'message': str(error)}
        atomic_json(folder / 'results.json', result)
        raise
    atomic_json(folder / 'results.json', result)
    print(folder / 'results.json', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--freeze', action='store_true')
    group.add_argument('--check', action='store_true')
    group.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if args.freeze:
        freeze()
    else:
        frozen = read(PROTOCOL)
        run(frozen) if args.run else check(frozen)
