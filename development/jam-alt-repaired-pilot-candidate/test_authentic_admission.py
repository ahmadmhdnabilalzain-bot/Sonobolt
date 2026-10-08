"""RED admission/order contracts; genuine tiny filesystem, no audio/models."""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_jam_launcher_fixture', HERE / 'fixture.py')
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


def test_frozen_authentic_protocol_matches_published_two_sources_and_four_metadata():
    root = HERE.parents[1]
    original = root / 'development/jam-alt-transition-diagnostic-candidate/FIXED-PROTOCOL.json'
    assert (HERE / 'FIXED-PROTOCOL.json').read_bytes() == original.read_bytes()
    p = json.loads(original.read_bytes())
    assert p['publisher_revision'] == '28302224954ef050fe752d1628dd9bac4fc8c02b'
    assert [s['sha256'] for s in p['source_rows']] == [
        '24090af9ca4886bb0551f7c1896c249af3311cce1c585092054ed5c428834d44',
        '618f9ce69e7703e5f0574c754f20b9899f602afd5792d832876d12b995d96fa7']
    assert [s['bytes'] for s in p['source_rows']] == [5672448, 6289920]
    assert len(p['retained_metadata']) == 4 and p['references']['read_after_both_predictions_frozen'] is True
    for row in p['source_rows']:
        assert row['publisher_url'] == ('https://huggingface.co/datasets/jamendolyrics/jam-alt/resolve/'
            + p['publisher_revision'] + '/' + row['publisher_repository_path'])
        assert row['license']['source_sha256'] == row['sha256']
        assert row['license']['family'] == 'CC BY' and row['license']['version'] == '3.0'


def test_admitted_fixed_physical_fixture_retains_all_authorities_and_deferred_descriptor(tmp_path, monkeypatch):
    api, root, fixed, sources, metadata, code = f.case(tmp_path, monkeypatch)
    raw = f.raw_path(api, metadata)
    original_open = Path.open
    def no_gold_open(path, *a, **kw):
        assert path != raw, 'Raw reference bytes must remain unopened before both predictions.'
        return original_open(path, *a, **kw)
    monkeypatch.setattr(Path, 'open', no_gold_open)
    result = api.admit_fixed_pair(root)
    assert result['status'] == 'admitted_fixed_originals_raw_reference_deferred'
    p = result['protocol']
    assert p['schema_version'] == 'jam-alt-transition-protocol-v1'
    assert p['duration_seconds'] == 60 and p['maximum_renders'] == 2 and p['allow_pair_substitution'] is False
    assert p['limits'] == {'seconds': 600, 'memory_mib': 3072, 'available_floor_mib': 256}
    assert [x['path'] for x in p['source_rows']] == [str(x) for x in sources]
    assert [x['sha256'] for x in p['source_rows']] == [x['sha256'] for x in fixed['source_rows']]
    descriptor = p['reference']
    assert descriptor['schema_version'] == 'jam-alt-publisher-reference-v1'
    assert descriptor['publisher_revision'] == fixed['publisher_revision']
    assert descriptor['metadata_reference'] == {'path': str(raw), **fixed['retained_metadata'][api.RAW_METADATA_RELATIVE]}
    assert descriptor['metadata_row_count'] == 79
    assert descriptor['mapping_policy'] == 'jam-alt-full-ordered-line-envelopes-v1'
    assert [x['id'] for x in descriptor['sources']] == [x['id'] for x in fixed['source_rows']]
    assert [x['duration_seconds'] for x in descriptor['sources']] == [x['retained_duration_seconds'] for x in fixed['source_rows']]
    assert descriptor['scope']['unannotated_time'] == 'unknown' and descriptor['scope']['population_acceptance'] is False
    assert result['raw_reference']['hash_verified'] is False and result['raw_reference']['physical']
    for path in [*sources, *[p for p in metadata.values() if p != raw], code]:
        assert result['authorities'][str(path)]['sha256'] == f.identity(path)['sha256']
    assert str(raw) not in result['authorities'], 'Unopened raw gold must not be reported byte-verified.'


@pytest.mark.parametrize('damage', ['missing', 'changed-size', 'same-size-byte-change'])
def test_original_source_missing_or_wrong_bytes_rejected(tmp_path, monkeypatch, damage):
    api, root, _, sources, _, _ = f.case(tmp_path, monkeypatch)
    path = sources[0]
    if damage == 'missing': path.unlink()
    elif damage == 'changed-size': path.write_bytes(path.read_bytes() + b'x')
    else: path.write_bytes(b'Z' + path.read_bytes()[1:])
    with pytest.raises((ValueError, OSError), match='source|Source|identity|changed|No such|cannot find'):
        api.admit_fixed_pair(root)


@pytest.mark.parametrize('which', ['prepared.json', 'replacement-selection-frozen.json', 'original-song-data-LICENSE.txt'])
def test_provenance_and_original_notice_bytes_cannot_change(tmp_path, monkeypatch, which):
    api, root, _, _, metadata, _ = f.case(tmp_path, monkeypatch)
    path = next(p for p in metadata.values() if p.name == which)
    path.write_bytes(b'X' + path.read_bytes()[1:])
    with pytest.raises(ValueError, match='metadata|notice|identity|changed'):
        api.admit_fixed_pair(root)


@pytest.mark.parametrize('which', ['publisher_revision', 'raw-source-pin', 'source-order'])
def test_frozen_protocol_cannot_rebase_revision_source_pin_or_pair_order(tmp_path, monkeypatch, which):
    api, root, fixed, _, _, _ = f.case(tmp_path, monkeypatch)
    if which == 'publisher_revision': fixed['publisher_revision'] = 'f' * 40
    elif which == 'raw-source-pin': fixed['source_rows'][0]['sha256'] = 'e' * 64
    else: fixed['source_rows'].reverse()
    api.PROTOCOL_PATH.write_text(json.dumps(fixed), encoding='utf-8')
    with pytest.raises(ValueError, match='protocol|Protocol|identity|changed|fixed'):
        api.admit_fixed_pair(root)


def test_wrong_raw_reference_descriptor_rejected_before_any_gold_open(tmp_path, monkeypatch):
    api, root, fixed, _, metadata, _ = f.case(tmp_path, monkeypatch)
    fixed['retained_metadata'][api.RAW_METADATA_RELATIVE]['sha256'] = 'd' * 64
    api.PROTOCOL_PATH.write_text(json.dumps(fixed), encoding='utf-8')
    raw = f.raw_path(api, metadata)
    real_open = Path.open
    def watch(path, *a, **kw):
        assert path != raw, 'Invalid descriptor must not open gold.'
        return real_open(path, *a, **kw)
    monkeypatch.setattr(Path, 'open', watch)
    with pytest.raises(ValueError, match='protocol|Protocol|descriptor|identity|changed'):
        api.admit_fixed_pair(root)


@pytest.mark.parametrize('damage', ['missing', 'wrong-size'])
def test_raw_reference_physical_preflight_rejects_missing_or_wrong_size(tmp_path, monkeypatch, damage):
    api, root, _, _, metadata, _ = f.case(tmp_path, monkeypatch)
    raw = f.raw_path(api, metadata)
    if damage == 'missing': raw.unlink()
    else: raw.write_bytes(raw.read_bytes() + b'x')
    with pytest.raises((ValueError, OSError), match='reference|metadata|size|No such|cannot find'):
        api.admit_fixed_pair(root)


def test_same_size_corrupted_gold_stays_deferred_and_is_not_claimed_hash_verified(tmp_path, monkeypatch):
    api, root, fixed, _, metadata, _ = f.case(tmp_path, monkeypatch)
    raw = f.raw_path(api, metadata)
    raw.write_bytes(b'!' + raw.read_bytes()[1:])
    real_open = Path.open
    def unopened(path, *a, **kw):
        assert path != raw
        return real_open(path, *a, **kw)
    monkeypatch.setattr(Path, 'open', unopened)
    admitted = api.admit_fixed_pair(root)
    assert admitted['raw_reference']['hash_verified'] is False
    assert admitted['protocol']['reference']['metadata_reference']['sha256'] == fixed['retained_metadata'][api.RAW_METADATA_RELATIVE]['sha256']


@pytest.mark.parametrize('target', ['source', 'raw-reference'])
def test_single_link_authorities_reject_actual_hardlink_alias(tmp_path, monkeypatch, target):
    api, root, _, sources, metadata, _ = f.case(tmp_path, monkeypatch)
    path = sources[0] if target == 'source' else f.raw_path(api, metadata)
    os.link(path, tmp_path / 'alias')
    assert path.stat().st_nlink == 2
    with pytest.raises(ValueError, match='link|alias|physical|regular'):
        api.admit_fixed_pair(root)


def test_unlinked_source_cannot_escape_frozen_relative_project_path(tmp_path, monkeypatch):
    api, root, fixed, _, _, _ = f.case(tmp_path, monkeypatch)
    fixed['source_rows'][0]['path_relative_to_project'] = '../foreign-source.mp3'
    api.PROTOCOL_PATH.write_text(json.dumps(fixed), encoding='utf-8')
    with pytest.raises(ValueError, match='protocol|identity|changed|path|fixed'):
        api.admit_fixed_pair(root)


def test_code_authority_change_rejected_before_lazy_import(tmp_path, monkeypatch):
    api, root, _, _, _, code = f.case(tmp_path, monkeypatch)
    code.write_bytes(code.read_bytes() + b'# changed')
    monkeypatch.setattr(api, '_driver', lambda: pytest.fail('Changed code was imported.'))
    with pytest.raises(ValueError, match='code|identity|changed'):
        api.admit_fixed_pair(root)


def test_command_without_opt_in_never_admits_or_imports(tmp_path, monkeypatch):
    api, _, _, _, _, _ = f.case(tmp_path, monkeypatch)
    monkeypatch.setattr(api, 'admit_fixed_pair', lambda *a: pytest.fail('Implicit run admitted files.'))
    monkeypatch.setattr(api, '_driver', lambda: pytest.fail('Implicit run imported models.'))
    with pytest.raises(SystemExit) as error: api.main([])
    assert error.value.code == 2


def test_launch_preflight_precedes_import_and_keeps_original_context_default_adapters(tmp_path, monkeypatch):
    from djai.mix_execution import ExecutionContext
    api, root, _, _, _, _ = f.case(tmp_path, monkeypatch)
    events = []
    context = ExecutionContext(started_monotonic=10., deadline_monotonic=610.,
        supervisor_guard=lambda: events.append('guard'), clock=lambda: 10.)
    admitted = {'protocol': {'schema_version': 'synthetic-order-control'}, 'authorities': {},
                'raw_reference': {'hash_verified': False}}
    def preflight(project):
        assert project == root and events == ['guard']
        events.append('admitted'); return deepcopy(admitted)
    monkeypatch.setattr(api, 'admit_fixed_pair', preflight)
    def load():
        assert events[:3] == ['guard', 'admitted', 'guard']
        events.append('imported')
        class Driver:
            @staticmethod
            def run_pair(protocol, output_root, *, execution_context, adapters=None, reference_reader=None):
                assert protocol == admitted['protocol'] and output_root == tmp_path / 'output'
                assert execution_context is context and (context.started, context.deadline) == (10., 610.)
                assert adapters is None and reference_reader is None
                assert context.analysis_budget().deadline == 610.
                events.append('delegated-default')
                return {'status': 'incomplete', 'evaluated_transitions': 0, 'scores': {}}
        return Driver
    monkeypatch.setattr(api, '_driver', load)
    result = api.launch(root, tmp_path / 'output', execution_context=context)
    assert result['status'] == 'incomplete' and result['scores'] == {}
    assert events[:4] == ['guard', 'admitted', 'guard', 'imported'] and 'delegated-default' in events


def test_rejected_preflight_never_imports_or_creates_output(tmp_path, monkeypatch):
    from djai.mix_execution import ExecutionContext
    api, root, _, sources, _, _ = f.case(tmp_path, monkeypatch)
    sources[0].unlink()
    context = ExecutionContext(started_monotonic=1., deadline_monotonic=601.,
        supervisor_guard=lambda: None, clock=lambda: 1.)
    monkeypatch.setattr(api, '_driver', lambda: pytest.fail('Missing original was imported/analyzed.'))
    output = tmp_path / 'output'
    with pytest.raises((ValueError, OSError), match='source|Source|identity|No such|cannot find'):
        api.launch(root, output, execution_context=context)
    assert not output.exists()
