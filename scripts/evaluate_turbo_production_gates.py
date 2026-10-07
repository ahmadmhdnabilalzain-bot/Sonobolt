"""Frozen development replay through the unchanged production lyric gates."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys
import uuid

from djai.audio import ROOT, executable
from djai.cache import atomic_json, file_hash

OUT = ROOT / 'benchmarks/turbo-production-gates'
PROTOCOL = OUT / 'protocol.json'
PREVIOUS = ROOT / 'benchmarks/pjs-turbo-comparison'
FORCED = PREVIOUS / 'evaluation-02ea357885d94513b86946a595fc0dc3/results.json'
MODULES = ('lyrics.py', 'lyrics_worker.py', 'ct2_lyric_output.py', 'turbo_int8_model.py',
           'lyric_model.py', 'fast_lyric_model.py',
           'vocal_worker.py', 'sound_tags.py', 'tag_model.py', 'audio.py', 'jobs.py',
           'cache.py', 'text_evaluation.py')


def identities():
    from djai.turbo_int8_model import installed_turbo_int8_model
    from djai.tag_model import installed_tag_model
    return {'code': {name: file_hash(ROOT / 'src/djai' / name) for name in MODULES},
            'driver_sha256': file_hash(Path(__file__)),
            'python_version': sys.version,
            'decoder_sha256': {name:file_hash(Path(executable(name))) for name in ('ffmpeg','ffprobe')},
            'models': {'turbo': installed_turbo_int8_model(), 'tagger': installed_tag_model()},
            'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions()
                         if d.metadata['Name']}}


def freeze():
    if PROTOCOL.exists():
        raise FileExistsError('Preserve the existing frozen gate protocol.')
    old = json.loads((PREVIOUS / 'protocol.json').read_text(encoding='utf-8'))
    result = json.loads(FORCED.read_text(encoding='utf-8'))
    if result['status'] != 'complete' or not result['final_freeze_verified']:
        raise ValueError('The forced comparison must be complete and verified.')
    cases = [c for c in old['cases'] if c['kind'] in ('song', 'negative')]
    if len(cases) != 12 or sum(c['kind']=='song' for c in cases)!=6 or len({c['id'] for c in cases})!=12:
        raise ValueError('Expected six songs and six negative controls.')
    if result['protocol_sha256']!=file_hash(PREVIOUS/'protocol.json'):
        raise ValueError('Forced result belongs to another protocol.')
    identity=identities()
    forced_rows={r['id']:r for r in result['cases'] if r['backend']=='turbo-int8'}
    forced_hashes={}
    for case in cases:
        if file_hash(Path(case['source'])) != case['sha256']:
            raise ValueError('Source changed before protocol freeze.')
        row=forced_rows[case['id']]
        path=Path(row['result_path'])
        if row['sha256']!=case['sha256'] or row['status']!='complete' or file_hash(path)!=row['result_sha256']:
            raise ValueError('Forced row identity or output mismatch.')
        worker=json.loads(path.read_text(encoding='utf-8'))
        if worker['source_sha256']!=case['sha256'] or worker['model']!=identity['models']['turbo']:
            raise ValueError('Forced worker model/source differs.')
        forced_hashes[str(path)]=row['result_sha256']
    p = {'purpose': 'Replay known development cases through full production vocal/silence gates; not new held-out accuracy.',
         'cases': cases, 'identities': identity, 'forced_result_sha256': file_hash(FORCED),
         'forced_worker_sha256':forced_hashes,
         'source_protocol_sha256': file_hash(PREVIOUS / 'protocol.json'),
         'settings': {'backend': 'turbo-int8', 'language': None, 'timeout_seconds': 600,
                      'memory_mib': 3072, 'available_memory_floor_mib': 256, 'serial': True},
         'limitations': ['All sources were already used in model comparison.',
                         'Full production gate outcomes differ from forced decoding outcomes.',
                         'No threshold tuning, language hints, source substitution or default promotion.']}
    OUT.mkdir(exist_ok=True)
    atomic_json(PROTOCOL, p)


def check(p):
    if identities() != p['identities'] or file_hash(FORCED) != p['forced_result_sha256']:
        raise ValueError('Frozen code, environment, model or forced result changed.')
    if json.loads(PROTOCOL.read_text(encoding='utf-8')) != p:
        raise ValueError('Protocol changed.')
    if file_hash(PREVIOUS / 'protocol.json') != p['source_protocol_sha256']:
        raise ValueError('Source protocol changed.')
    for case in p['cases']:
        if file_hash(Path(case['source'])) != case['sha256']:
            raise ValueError('Frozen source changed.')
    for path,expected in p['forced_worker_sha256'].items():
        if file_hash(Path(path))!=expected:
            raise ValueError('Frozen forced-worker output changed.')


def run(p):
    from djai.lyrics import transcribe
    from djai.text_evaluation import score_text_detailed
    check(p)
    prior = json.loads(FORCED.read_text(encoding='utf-8'))
    forced = {r['id']: r for r in prior['cases'] if r['backend'] == 'turbo-int8'}
    destination = OUT / ('evaluation-' + uuid.uuid4().hex)
    destination.mkdir()
    result = {'status': 'running', 'protocol_sha256': file_hash(PROTOCOL), 'cases': []}
    for case in p['cases']:
        check(p)
        folder = destination / case['id']
        folder.mkdir()
        row = {k: case[k] for k in ('id', 'kind', 'group', 'sha256')}
        print('Starting ' + case['id'], flush=True)
        try:
            x = transcribe(Path(case['source']), folder, **{k: v for k, v in p['settings'].items()
                                                           if k in ('backend', 'language', 'timeout_seconds', 'memory_mib')})
            if x['status'] != 'complete' or x['source_sha256'] != case['sha256']:
                raise ValueError('Production result identity/status mismatch.')
            prior_row=forced[case['id']]
            prior_path=Path(prior_row['result_path'])
            if file_hash(prior_path)!=prior_row['result_sha256']:
                raise ValueError('Forced worker output changed.')
            prior_worker=json.loads(prior_path.read_text(encoding='utf-8'))
            canonical_path=Path(x['result_path']).parent/'canonical.wav'
            canonical_sha256=file_hash(canonical_path)
            if canonical_sha256!=prior_worker['canonical']['sha256']:
                raise ValueError('Production canonical audio differs from the forced comparison.')
            text = ''.join(s['text'] for w in x['windows'] for s in w['segments'])
            row.update(status='complete', text=text, nonempty=bool(text.strip()), characters=len(text),
                       window_statuses=[w['status'] for w in x['windows']],
                       maximum_vocal_evidence=max((v for w in x['windows'] for v in w.get('vocal_evidence', [])), default=None),
                       equal_to_forced_current=text == forced[case['id']]['current']['text'],
                       canonical_path=str(canonical_path),canonical_sha256=canonical_sha256,
                       metrics=score_text_detailed(case['reference'], text, word_policy='none') if case['kind'] == 'song' else None,
                       result_path=x['result_path'], result_sha256=file_hash(Path(x['result_path'])),
                       lyric_resources=x['resources'], vocal_resources=x.get('vocal_stage_resources'))
        except Exception as error:
            row.update(status='failed', error=f'{type(error).__name__}: {error}')
        row['job_evidence']=[]
        for path in sorted(folder.glob('job-*/job-status.json')):
            item={'path':str(path)}
            try:
                item['sha256']=file_hash(path)
                item['record']=json.loads(path.read_text(encoding='utf-8'))
            except Exception as error:
                item['evidence_read_error']=f'{type(error).__name__}: {error}'
            row['job_evidence'].append(item)
        result['cases'].append(row)
        atomic_json(destination / 'results.json', result)
        print(case['id'] + ' ' + row['status'], flush=True)
    check(p)
    for row in result['cases']:
        if row['status'] == 'complete' and file_hash(Path(row['result_path'])) != row['result_sha256']:
            raise ValueError('Production output changed.')
        if 'canonical_path' in row and file_hash(Path(row['canonical_path']))!=row['canonical_sha256']:
            raise ValueError('Production canonical audio changed.')
        for item in row['job_evidence']:
            if 'sha256' in item and file_hash(Path(item['path']))!=item['sha256']:
                raise ValueError('Recorded job evidence changed.')
    result['status'] = 'complete' if all(r['status'] == 'complete' for r in result['cases']) else 'complete_with_failures'
    result['final_freeze_verified'] = True
    atomic_json(destination / 'results.json', result)
    print(destination / 'results.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--freeze', action='store_true')
    mode.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if args.freeze:
        freeze()
        print(PROTOCOL)
    else:
        protocol = json.loads(PROTOCOL.read_text(encoding='utf-8'))
        run(protocol) if args.run else check(protocol)
