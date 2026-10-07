"""Adapters preserve supervised publications while adding pipeline metadata.

The workers and source header are substituted expensive boundaries. Actual
adapter calls, JSON files, bytes, hashes and journals remain under test. These
fixtures do not establish decoder, model, process-cleanup or musical accuracy.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True,
                               allow_nan=False), encoding='utf-8')


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    from djai import lyrics, structure, separation

    source = tmp_path/'source.wav'
    source.write_bytes(b'Synthetic source identity; audio decoding is substituted.')
    identity = digest(source)
    publications = []
    calls = []
    damage = {'kind': None}

    def worker(path, output, **options):
        assert Path(path).resolve() == source.resolve()
        calls.append(deepcopy(options))
        folder = Path(output)/('owned-worker-'+str(len(calls)))
        artifact = folder/options['result_name']
        journal = folder/'job-status.json'
        result = {'status': 'complete', 'source_sha256': identity,
                  'duration_seconds': 30., 'result_path': str(artifact.resolve()),
                  'resources': {'elapsed_seconds': .125,
                                'peak_process_tree_rss_mib': 1.},
                  'supervision': {'cleanup_complete': True,
                                  'containment_mode': 'observed_pid_birth',
                                  'unobserved_descendants_excluded': True}}
        write_json(artifact, result)
        status = {'status': 'complete', 'cleanup_complete': True,
                  'result_sha256': digest(artifact)}
        if options['module'] != 'djai.vocal_worker' and damage['kind'] == 'journal_digest':
            status['result_sha256'] = '0'*64
        write_json(journal, status)
        publications.append({'path': artifact, 'bytes': artifact.read_bytes(),
                             'sha256': digest(artifact), 'status_path': journal,
                             'status_bytes': journal.read_bytes(),
                             'status_sha256': digest(journal)})
        returned = deepcopy(result)
        if options['module'] != 'djai.vocal_worker' and damage['kind'] == 'returned_identity':
            returned['source_sha256'] = 'f'*64
        return returned

    monkeypatch.setattr(lyrics, 'installed_lyric_model', lambda: {'name': 'fixture-base'})
    monkeypatch.setattr(lyrics, 'installed_tag_model', lambda: {'name': 'fixture-tagger'})
    monkeypatch.setattr(lyrics, 'run_worker', worker)
    monkeypatch.setattr(structure, 'probe', lambda path: {'duration_seconds': 30.})
    monkeypatch.setattr(structure, 'installed_structure_model', lambda: {'name': 'fixture-fold0'})
    monkeypatch.setattr(structure, 'run_worker', worker)

    voice_path = tmp_path/'reused-voice.json'
    write_json(voice_path, {'status': 'complete', 'source_sha256': identity,
                           'resources': {'elapsed_seconds': .25}})
    separation_path = tmp_path/'reused-separation.json'
    write_json(separation_path, {'status': 'complete', 'source_sha256': identity})

    def separate(path, output, **options):
        assert Path(path).resolve() == source.resolve()
        return {'status': 'complete', 'source_sha256': identity,
                'result_path': str(separation_path.resolve()),
                'resources': {'elapsed_seconds': .5}}

    monkeypatch.setattr(separation, 'separate', separate)

    def invoke(adapter, reused):
        if adapter == 'lyrics':
            return lyrics.transcribe(source, tmp_path/'outputs', language='ar',
                timeout_seconds=60, memory_mib=1024,
                vocal_evidence_path=voice_path if reused else None)
        return structure.analyze_structure(source, tmp_path/'outputs',
            separation_path=separation_path if reused else None,
            timeout_seconds=60, model='fold0', window_seconds=60)

    return invoke, publications, calls, damage


def assert_original_publications_intact(publications):
    for record in publications:
        assert record['path'].read_bytes() == record['bytes'], (
            'Adapter rewrote a supervised worker artifact after its journal bound the bytes.')
        assert record['status_path'].read_bytes() == record['status_bytes'], (
            'Adapter changed the original completed supervision journal.')
        assert digest(record['path']) == record['sha256']
        status = json.loads(record['status_path'].read_text(encoding='utf-8'))
        assert status['result_sha256'] == digest(record['path'])


@pytest.mark.parametrize('adapter', ['lyrics', 'structure'])
@pytest.mark.parametrize('reused', [False, True])
def test_pipeline_metadata_is_separate_and_binds_immutable_supervised_worker(pipeline, adapter, reused):
    invoke, publications, calls, _ = pipeline
    result = invoke(adapter, reused)
    assert_original_publications_intact(publications)

    original = publications[-1]
    derived = Path(result['result_path']).resolve()
    assert derived != original['path'].resolve()
    assert derived.parent == original['path'].resolve().parent
    assert json.loads(derived.read_text(encoding='utf-8')) == result
    assert result['status'] == 'complete'
    assert result['supervised_worker_artifact'] == {
        'path': str(original['path'].resolve()), 'sha256': original['sha256'],
        'status_path': str(original['status_path'].resolve()),
        'status_sha256': original['status_sha256']}

    if adapter == 'lyrics':
        assert result['vocal_stage_reused'] is reused
        assert result['vocal_stage_resources']['elapsed_seconds'] == (.25 if reused else .125)
        assert calls[-1]['parameters']['language'] == 'ar'
        assert calls[-1]['parameters']['backend'] == 'base'
        assert len(calls) == (1 if reused else 2)
    else:
        assert result['pipeline_elapsed_seconds'] >= 0
        assert result['separation_resources'] == (None if reused else {'elapsed_seconds': .5})
        assert calls[-1]['parameters']['window_seconds'] == 60


@pytest.mark.parametrize('adapter', ['lyrics', 'structure'])
@pytest.mark.parametrize('damage_kind', ['journal_digest', 'returned_identity'])
def test_adapter_rejects_unbound_worker_publication_as_fatal(pipeline, adapter, damage_kind):
    from djai.jobs import WorkerIntegrityError

    invoke, publications, _, damage = pipeline
    damage['kind'] = damage_kind
    with pytest.raises(WorkerIntegrityError):
        invoke(adapter, True)
    # A failed wrapper cannot repair evidence by rewriting frozen bytes or its
    # completed journal. The intentionally bad journal remains diagnostic data.
    for record in publications:
        assert record['path'].read_bytes() == record['bytes']
        assert record['status_path'].read_bytes() == record['status_bytes']


@pytest.mark.parametrize('adapter', ['lyrics', 'structure'])
def test_pipeline_publication_time_cannot_escape_original_adapter_deadline(pipeline, adapter, tmp_path, monkeypatch):
    from djai import lyrics, structure, worker_publication
    from djai.jobs import WorkerResourceError

    invoke, publications, calls, _ = pipeline
    clock = {'now': 100.}
    # Both actual wrappers and the publication helper use this same monotonic
    # time module. No sleeps, real workers or source mutations are introduced.
    monkeypatch.setattr(lyrics.time, 'monotonic', lambda: clock['now'])
    monkeypatch.setattr(structure.time, 'monotonic', lambda: clock['now'])
    original_write = worker_publication.atomic_json
    derived_paths = []
    source = tmp_path/'source.wav'
    original_source_identity = digest(source)
    def publish_then_consume_allowance(path, value):
        original_write(path, value)
        path = Path(path)
        if path.name.startswith('pipeline-') and path.suffix == '.json' and not derived_paths:
            derived_paths.append(path)
            # Fixture invocation grants 60 seconds. Only the new derived
            # publication consumes 61; the completed worker was within budget.
            clock['now'] += 61.
    monkeypatch.setattr(worker_publication, 'atomic_json', publish_then_consume_allowance)
    with pytest.raises(WorkerResourceError) as caught:
        invoke(adapter, True)
    assert type(caught.value) is WorkerResourceError
    assert len(derived_paths) == 1, 'The intended pipeline publication phase was not reached.'
    assert calls[-1]['timeout_seconds'] == 60
    assert not derived_paths[0].exists(), 'Timed-out derived publication must be retracted.'
    assert digest(source) == original_source_identity
    assert_original_publications_intact(publications)
