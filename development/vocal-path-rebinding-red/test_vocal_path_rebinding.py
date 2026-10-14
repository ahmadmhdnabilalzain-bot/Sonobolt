"""Prospective provenance regression; executed only by the authorized cloud job.

Reuse the permanent typed-report fixture and the real consumer. All media,
model names, process identities and resource numbers are controlled synthetic
fixtures: no model/process supervision or musical accuracy is claimed here.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inventory(folder):
    return {str(p): digest(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def permanent_fixture():
    spec = importlib.util.spec_from_file_location(
        '_permanent_typed_vocal_fixture', ROOT/'tests/test_intro_preparation.py')
    assert spec is not None and spec.loader is not None
    owner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(owner)
    return owner


def write_json(path, payload):
    from djai.cache import atomic_json
    atomic_json(path, payload)


def construct(base, monkeypatch, *, absolute_metadata=False):
    """Freeze typed fixture plus transparent synthetic supervisor sidecars."""
    from djai import intro_preparation as api
    from djai.lyrics_worker import inspect_decoded_segments
    from djai.intro_selection import lexical_word_projection
    base.mkdir()
    source, root, result, voice_path, word_path = permanent_fixture().typed_vocal_reports(base, monkeypatch)
    if absolute_metadata:
        literal = str(source)
        # These are expressly nonpath metadata, even though their text is an
        # absolute path. Installed fixture names retain these literal bytes.
        for model in result['models'].values():
            model.update(name=literal, annotation={literal: literal})
        voice = json.loads(voice_path.read_text(encoding='utf-8'))
        words = json.loads(word_path.read_text(encoding='utf-8'))
        voice['model'] = deepcopy(result['models']['voice'])
        words['model'] = deepcopy(result['models']['words'])
        raw = words['windows'][0]['decoded_segments']
        raw[0]['words'][0]['word'] = literal
        raw[0]['text'] = literal+' بكم'
        accepted, _ = inspect_decoded_segments(raw, 0, 30)
        words['windows'][0]['segments'] = accepted
        projected = []
        for segment in accepted:
            for word in segment['words']:
                projected.append({'start_frame': round(word['start_seconds']*8000),
                                  'end_frame': round(word['end_seconds']*8000),
                                  'text': word['text'], 'score': word['score'],
                                  'language': 'ar', 'segment_text': segment['text']})
        result['transcription']['words'] = projected
        result['transcription']['lexical_projection'] = lexical_word_projection(projected)
        result['method'] = result['transcription']['method'] = literal
        result['annotation'] = {literal: literal}
        write_json(voice_path, voice)
        write_json(word_path, words)
        for name, path in [('voice', voice_path), ('words', word_path)]:
            result['reports'][name]['sha256'] = digest(path)
            result['evidence_exports_sha256'][str(path)] = digest(path)
    result_path, request_path, status_path = root/'intro.json', root/'job.json', root/'job-status.json'
    request = {'source': str(source), 'source_sha256': digest(source),
               'destination': str(root), 'mode': 'vocal_evidence',
               'separation_path': str(base/'separation.json'),
               'grid_path': str(base/'grid.json'), 'language': None}
    write_json(request_path, request)
    # Current producer bytes are real; the receipt's process/resource claims
    # are declared fixture values, never represented as an executed guard.
    implementations = {str(p.resolve()): digest(p) for p in sorted(Path(api.__file__).parent.glob('*.py'))}
    before_decoration = hashlib.sha256(json.dumps(result, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    resources = {'peak_process_tree_rss_mib': 64., 'elapsed_seconds': .5}
    result = deepcopy(result)
    result.update(result_path=str(result_path), resources=resources,
                  fixture_kind='controlled_synthetic_supervisor_boundary',
                  supervision={'cleanup_complete': True, 'containment_mode': 'observed_pid_birth',
                               'unobserved_descendants_excluded': True,
                               'request_sha256': digest(request_path),
                               'implementation_hashes': implementations,
                               'worker_result_sha256_before_supervisor_fields': before_decoration})
    write_json(result_path, result)
    status = {'status': 'complete', 'source_sha256': digest(source),
              'cleanup_complete': True, 'cleanup_state': 'verified_observed_identities',
              'containment_mode': 'observed_pid_birth', 'unobserved_descendants_excluded': True,
              'observed_process_identities': [{'pid': 123, 'creation_time': 1.}],
              'request_sha256': digest(request_path), 'result_sha256': digest(result_path),
              'implementation_hashes': implementations, 'resources': resources,
              'limits': {'memory_mib': 3072, 'timeout_seconds': 600},
              'worker_result_sha256_before_supervisor_fields': before_decoration,
              'fixture_kind': 'controlled_synthetic_supervisor_boundary'}
    write_json(status_path, status)
    return source, result_path, result


def consume(path, source, vocals):
    from djai import intro_preparation as api
    dependencies = {str(source): digest(source), str(vocals): digest(vocals)}
    return api._vocal_entry_input(path, source, source, {'vocals': vocals},
                                  sf.info(source), dependencies)


def descriptor(path, origin, mapping):
    write_json(path, {'evidence_kind': 'rebound_vocal_entry',
                      'origin_result_path': str(origin), 'path_rebindings': mapping})
    return path


def test_default_original_consumer_control(tmp_path, monkeypatch):
    base = tmp_path/'original'
    source, origin, original = construct(base, monkeypatch)
    frozen = inventory(base)
    admitted = consume(origin, source, base/'vocals.wav')
    assert admitted == original
    assert inventory(base) == frozen


def test_byte_identical_relocation_control(tmp_path, monkeypatch):
    base, moved = tmp_path/'original', tmp_path/'moved'
    source, origin, original = construct(base, monkeypatch)
    consume(origin, source, base/'vocals.wav')  # Real fixture validity before transport.
    frozen = inventory(base)
    shutil.copytree(base, moved)
    mappings = {str(p): str(moved/p.relative_to(base)) for p in base.rglob('*') if p.is_file()}
    moved_origin = moved/origin.relative_to(base)
    note = descriptor(tmp_path/'relocation.json', moved_origin, mappings)
    admitted = consume(note, moved/source.relative_to(base), moved/'vocals.wav')
    assert admitted['transcription'] == original['transcription']
    assert admitted['models'] == original['models']
    assert admitted['source_sha256'] == original['source_sha256']
    assert inventory(base) == frozen
    assert all(digest(moved/Path(p).relative_to(base)) == h for p, h in frozen.items())


def test_desired_nonpath_scalar_mappings_refused(tmp_path, monkeypatch):
    base = tmp_path/'original'
    source, origin, original = construct(base, monkeypatch)
    consume(origin, source, base/'vocals.wav')
    frozen = inventory(base)
    note = descriptor(tmp_path/'text-rebinding.json', origin, {'مرحبا': 'اهلا'})
    with pytest.raises(ValueError):
        consume(note, source, base/'vocals.wav')
    assert inventory(base) == frozen
    # Every mapping entry must be path-valued, including an unused digest.
    # On the vulnerable predecessor this second subscene is not reached after
    # the first DID NOT RAISE; it is not an independently observed RED claim.
    note = descriptor(tmp_path/'digest-rebinding.json', origin, {original['source_sha256']: 'f'*64})
    with pytest.raises(ValueError):
        consume(note, source, base/'vocals.wav')
    assert inventory(base) == frozen


def test_desired_same_geometry_foreign_source_refused(tmp_path, monkeypatch):
    from djai.audio import decode_file
    base = tmp_path/'original'
    source, origin, _ = construct(base, monkeypatch)
    consume(origin, source, base/'vocals.wav')
    foreign = tmp_path/'foreign'; foreign.mkdir()
    target_source, target_vocals = foreign/'original.wav', foreign/'vocals.wav'
    for old, new in [(source, target_source), (base/'vocals.wav', target_vocals)]:
        pcm, rate = sf.read(old, dtype='float32', always_2d=True)
        sf.write(new, (pcm.astype(np.float64)*.5).astype(np.float32), rate, subtype='FLOAT')
        assert digest(old) != digest(new)
        assert (sf.info(old).frames, sf.info(old).samplerate, sf.info(old).channels) == (
            sf.info(new).frames, sf.info(new).samplerate, sf.info(new).channels)
    # Ownership remains valid: different canonical files are deliberately
    # beneath the unchanged original report root, not outside its boundary.
    target_root = origin.parent/'different-recording'; target_root.mkdir()
    pairs = [(source, target_source), (base/'vocals.wav', target_vocals)]
    for name, rate in [('voice', 22050), ('word', 16000)]:
        old, new = origin.parent/(name+'-canonical.wav'), target_root/(name+'-canonical.wav')
        decode_file(target_source, new, sample_rate=rate, channels=1)
        assert digest(old) != digest(new)
        pairs.append((old, new))
    mappings = {}
    for old, new in pairs:
        mappings[str(old)] = str(new)
        mappings[digest(old)] = digest(new)
    frozen = inventory(base)
    note = descriptor(tmp_path/'foreign-rebinding.json', origin, mappings)
    with pytest.raises(ValueError):
        consume(note, target_source, target_vocals)
    assert inventory(base) == frozen


def test_desired_absolute_lyric_metadata_preserved(tmp_path, monkeypatch):
    base = tmp_path/'original'
    source, origin, original = construct(base, monkeypatch, absolute_metadata=True)
    consume(origin, source, base/'vocals.wav')
    moved_source = tmp_path/'same-recording.wav'
    shutil.copyfile(source, moved_source)
    assert digest(moved_source) == digest(source)
    frozen = inventory(base)
    note = descriptor(tmp_path/'absolute-path-metadata.json', origin, {str(source): str(moved_source)})
    try:
        admitted = consume(note, moved_source, base/'vocals.wav')
    except ValueError as exc:
        pytest.fail('Valid source transport changed literal lyric/model metadata: '+str(exc))
    assert admitted['transcription'] == original['transcription']
    assert admitted['models'] == original['models']
    assert admitted['method'] == original['method']
    assert admitted['annotation'] == original['annotation']
    assert inventory(base) == frozen
