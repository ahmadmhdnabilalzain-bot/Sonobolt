"""Offline budget/publication boundary tests; never contact RoEx."""
import hashlib
import importlib.util
import json
from pathlib import Path
import wave

import pytest


def module():
    path = Path(__file__).parents[1] / 'pilot.py'
    assert path.exists(), 'Missing bounded pilot runner'
    spec = importlib.util.spec_from_file_location('roex_pilot', path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def case(tmp_path, label='edited', passage='opening'):
    path = tmp_path / (label + '.wav')
    with wave.open(str(path), 'wb') as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(44100)
        output.writeframes(bytes(4 * 4410))
    return {'label': label, 'path': path, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'source_sha256': 'f43885a16204e153bcd95b6f83f98bbb61eb4f52a3f6b20d52964a5705fb7227',
            'passage_id': passage}


def network(ledger, fail=False):
    calls = []
    def transport(request, timeout, maximum_bytes):
        calls.append(request.get_method() + ' ' + request.full_url.split('?')[0])
        records = [json.loads(row) for row in (ledger / 'ledger.jsonl').read_text().splitlines()]
        assert any(row['event'] == 'reserved' for row in records), 'Network before durable reservation'
        if fail:
            raise RuntimeError('secret-key https://storage.example/private?secret=key')
        if request.full_url.endswith('/upload'):
            response = {'signed_url': 'https://storage.example/upload?secret=signed',
                        'readable_url': 'https://storage.example/read?secret=read'}
        elif request.get_method() == 'PUT':
            return 204, b''
        else:
            response = {'error': False, 'mixDiagnosisResults': {'error': False, 'payload': {
                'integrated_loudness_lufs': -10, 'clipping': 'NONE',
                'phase_issues': False, 'summary': {'note': 'secret-key https://storage.example/private?secret=key'}}}}
        return 200, json.dumps(response).encode()
    return calls, transport


def test_reserves_before_any_network_and_keeps_keys_urls_out_of_receipts(tmp_path):
    runner = module()
    ledger = tmp_path / 'pilot'
    calls, transport = network(ledger)
    result = runner.run_pilot('secret-key', [case(tmp_path)], ledger, approved_credits=100,
                              transport=transport)
    assert len(calls) == 3
    assert result['reserved_credits'] == 10
    assert result['professional_qualified'] is False
    assert result['scope'] == 'technical_mix_analysis'
    saved = '\n'.join(path.read_text() for path in ledger.glob('*.json*'))
    assert 'secret-key' not in saved
    assert 'storage.example' not in saved
    assert result['analyses'][0]['status'] == 'received'


def test_unknown_failure_is_retained_without_retry(tmp_path):
    runner = module()
    ledger = tmp_path / 'pilot'
    calls, transport = network(ledger, fail=True)
    result = runner.run_pilot('secret-key', [case(tmp_path)], ledger, approved_credits=100,
                              transport=transport)
    assert len(calls) == 1
    assert result['reserved_credits'] == 10
    assert result['analyses'][0]['status'] == 'unknown_failure'
    assert 'secret-key' not in (ledger / 'ledger.jsonl').read_text()


def test_lifetime_five_call_cap_survives_restart(tmp_path):
    runner = module()
    ledger = tmp_path / 'pilot'
    item = case(tmp_path)
    for _ in range(5):
        _, transport = network(ledger, fail=True)
        runner.run_pilot('secret-key', [item], ledger, approved_credits=100, transport=transport)
    calls, transport = network(ledger)
    with pytest.raises(runner.PilotError, match='budget'):
        runner.run_pilot('secret-key', [item], ledger, approved_credits=100, transport=transport)
    assert calls == []
    assert len([json.loads(row) for row in (ledger / 'ledger.jsonl').read_text().splitlines()
                if json.loads(row)['event'] == 'reserved']) == 5


@pytest.mark.parametrize('credits', [None, True, 0, 9, 101, 100.0])
def test_requires_explicit_bounded_credit_approval(tmp_path, credits):
    runner = module()
    calls, transport = network(tmp_path / 'pilot')
    with pytest.raises(runner.PilotError):
        runner.run_pilot('secret-key', [case(tmp_path)], tmp_path / 'pilot',
                         approved_credits=credits, transport=transport)
    assert calls == []


def test_invalid_or_changed_media_refused_before_upload(tmp_path):
    runner = module()
    item = case(tmp_path)
    item['path'].write_bytes(b'not approved content')
    calls, transport = network(tmp_path / 'pilot')
    with pytest.raises(runner.PilotError):
        runner.run_pilot('secret-key', [item], tmp_path / 'pilot', approved_credits=100,
                         transport=transport)
    assert calls == []


def test_increasing_approval_or_corrupt_ledger_is_refused(tmp_path):
    runner = module()
    ledger = tmp_path / 'pilot'
    _, transport = network(ledger, fail=True)
    item = case(tmp_path)
    runner.run_pilot('secret-key', [item], ledger, approved_credits=20, transport=transport)
    with pytest.raises(runner.PilotError):
        runner.run_pilot('secret-key', [item], ledger, approved_credits=100, transport=transport)
    with (ledger / 'ledger.jsonl').open('a') as output:
        output.write('{broken\n')
    with pytest.raises(runner.PilotError):
        runner.run_pilot('secret-key', [item], ledger, approved_credits=20, transport=transport)


def test_concurrent_run_lock_is_fail_closed(tmp_path):
    runner = module()
    ledger = tmp_path / 'pilot'
    ledger.mkdir()
    (ledger / '.lock').write_text('owned by another run')
    with pytest.raises(runner.PilotError):
        runner.run_pilot('secret-key', [case(tmp_path)], ledger, approved_credits=100)


def test_scope_matched_control_flags_are_observations_not_musical_approval():
    runner = module()
    results = [
        {'label': 'edited', 'passage_id': 'opening', 'status': 'received',
         'payload': {'integrated_loudness_lufs': -10, 'clipping': 'NONE', 'phase_issues': False}},
        {'label': 'quiet_control', 'passage_id': 'opening', 'status': 'received',
         'payload': {'integrated_loudness_lufs': -20}},
        {'label': 'clipped_control', 'passage_id': 'opening', 'status': 'received',
         'payload': {'clipping': 'MAJOR'}},
        {'label': 'antiphase_control', 'passage_id': 'other', 'status': 'received',
         'payload': {'phase_issues': True}},
    ]
    observations = runner.compare_controls(results)
    assert [row['status'] for row in observations] == ['observed_expected_direction',
        'observed_expected_direction', 'unsupported_passage_mismatch']
    assert all(row['professional_qualified'] is False for row in observations)


def test_secret_in_caller_metadata_is_refused_before_persistence(tmp_path):
    runner = module()
    item = case(tmp_path, passage='secret-key')
    calls, transport = network(tmp_path / 'pilot')
    with pytest.raises(runner.PilotError):
        runner.run_pilot('secret-key', [item], tmp_path / 'pilot', approved_credits=100,
                         transport=transport)
    assert not (tmp_path / 'pilot').exists()
    assert calls == []


def test_duplicate_ledger_keys_are_refused(tmp_path):
    runner = module()
    ledger = tmp_path / 'pilot'
    _, transport = network(ledger, fail=True)
    item = case(tmp_path)
    runner.run_pilot('secret-key', [item], ledger, approved_credits=20, transport=transport)
    text = (ledger / 'ledger.jsonl').read_text()
    text = text.replace('"approved_credits":20', '"approved_credits":100,"approved_credits":20')
    (ledger / 'ledger.jsonl').write_text(text)
    with pytest.raises(runner.PilotError):
        runner.run_pilot('secret-key', [item], ledger, approved_credits=20, transport=transport)


def test_reservation_write_failure_prevents_all_network(tmp_path, monkeypatch):
    runner = module()
    calls, transport = network(tmp_path / 'pilot')
    append = runner._append
    def failing_append(path, row):
        if row['event'] == 'reserved':
            raise OSError('disk unavailable')
        return append(path, row)
    monkeypatch.setattr(runner, '_append', failing_append)
    with pytest.raises(OSError):
        runner.run_pilot('secret-key', [case(tmp_path)], tmp_path / 'pilot',
                         approved_credits=100, transport=transport)
    assert calls == []


def test_missing_outcome_after_crash_keeps_reservation(tmp_path):
    runner = module()
    ledger = tmp_path / 'pilot'
    _, transport = network(ledger, fail=True)
    item = case(tmp_path)
    runner.run_pilot('secret-key', [item], ledger, approved_credits=20, transport=transport)
    rows = (ledger / 'ledger.jsonl').read_text().splitlines()
    (ledger / 'ledger.jsonl').write_text('\n'.join(rows[:2]) + '\n')
    result = runner.run_pilot('secret-key', [item], ledger, approved_credits=20, transport=transport)
    assert result['reserved_credits'] == 20
    calls, transport = network(ledger)
    with pytest.raises(runner.PilotError, match='budget'):
        runner.run_pilot('secret-key', [item], ledger, approved_credits=20, transport=transport)
    assert calls == []
