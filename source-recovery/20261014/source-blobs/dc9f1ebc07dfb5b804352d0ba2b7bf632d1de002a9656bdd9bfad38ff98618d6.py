"""Explicit opt-in, bounded RoEx technical pilot. No command-line credentials.

Pricing verified 2026-10-13: https://tonn-portal.roexaudio.com/pricing
Mix Analysis: 10 credits. Five lifetime reservations per retained ledger.
Reservations are conservative accounting, not a provider billing receipt.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re

SOURCE_SHA256 = 'f43885a16204e153bcd95b6f83f98bbb61eb4f52a3f6b20d52964a5705fb7227'
CREDITS_PER_ANALYSIS = 10
MAX_ANALYSES = 5
PRICING_URL = 'https://tonn-portal.roexaudio.com/pricing'
LABELS = ('original', 'edited', 'quiet_control', 'clipped_control', 'antiphase_control')


class PilotError(RuntimeError):
    """Safe local policy failure without credentials or capability URLs."""


def _client():
    spec = importlib.util.spec_from_file_location('bounded_roex_client', Path(__file__).with_name('roex_client.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        while block := handle.read(65536):
            digest.update(block)
    return digest.hexdigest()


def _cases(cases):
    if not isinstance(cases, (list, tuple)) or not 1 <= len(cases) <= MAX_ANALYSES:
        raise PilotError('Select one to five approved pilot cases.')
    validated = []
    for case in cases:
        try:
            if (not isinstance(case, dict) or case.get('label') not in LABELS
                    or case.get('source_sha256') != SOURCE_SHA256
                    or not isinstance(case.get('sha256'), str)
                    or not re.fullmatch('[0-9a-f]{64}', case['sha256'])
                    or not isinstance(case.get('passage_id'), str)
                    or not re.fullmatch('[A-Za-z0-9_-]{1,64}', case['passage_id'])):
                raise ValueError
            path = Path(case['path']).resolve(strict=True)
            if not path.is_file() or not 1 <= path.stat().st_size <= 64 * 1024 * 1024:
                raise ValueError
            with path.open('rb') as handle:
                header = handle.read(12)
            ext = path.suffix.lower()
            valid = ((ext == '.wav' and header[:4] in (b'RIFF', b'RF64') and header[8:12] == b'WAVE')
                or (ext == '.flac' and header[:4] == b'fLaC')
                or (ext == '.mp3' and (header[:3] == b'ID3'
                    or len(header) >= 2 and header[0] == 255 and header[1] & 224 == 224)))
            if not valid or _sha(path) != case['sha256']:
                raise ValueError
            if case['label'] == 'original' and case['sha256'] != SOURCE_SHA256:
                raise ValueError
        except (TypeError, ValueError, KeyError, OSError):
            raise PilotError('Case must bind approved source, current media hash and an opaque passage identifier.') from None
        validated.append({**case, 'path': path})
    return validated


def _append(path, row):
    data = (json.dumps(row, allow_nan=False, separators=(',', ':')) + '\n').encode('utf-8')
    with path.open('ab') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _ledger(path, approved):
    if not path.exists():
        _append(path, {'event': 'approved', 'approved_credits': approved,
            'maximum_analyses': MAX_ANALYSES, 'credits_per_analysis': CREDITS_PER_ANALYSIS,
            'source_sha256': SOURCE_SHA256, 'pricing_url': PRICING_URL,
            'pricing_verified_date': '2026-10-13'})
    try:
        if path.stat().st_size > 1024 * 1024:
            raise ValueError
        data = path.read_bytes()
        if not data.endswith(b'\n'):
            raise ValueError
        def pairs(items):
            decoded = {}
            for key, value in items:
                if key in decoded:
                    raise ValueError
                decoded[key] = value
            return decoded
        rows = [json.loads(row, object_pairs_hook=pairs,
            parse_constant=lambda token: (_ for _ in ()).throw(ValueError()))
            for row in data.decode('utf-8').splitlines()]
        head = rows[0]
        if (head.get('event') != 'approved' or type(head.get('approved_credits')) is not int
                or head['approved_credits'] != approved
                or head.get('source_sha256') != SOURCE_SHA256
                or head.get('maximum_analyses') != MAX_ANALYSES
                or head.get('credits_per_analysis') != CREDITS_PER_ANALYSIS):
            raise ValueError
        count = 0
        completed = set()
        for row in rows[1:]:
            if row.get('event') == 'reserved':
                count += 1
                if type(row.get('request')) is not int or row['request'] != count or row.get('credits') != CREDITS_PER_ANALYSIS:
                    raise ValueError
            elif row.get('event') == 'outcome':
                number = row.get('request')
                if (type(number) is not int or not 1 <= number <= count or number in completed
                        or row.get('status') not in ('received', 'unknown_failure')):
                    raise ValueError
                completed.add(number)
            else:
                raise ValueError
        if count > MAX_ANALYSES or count * CREDITS_PER_ANALYSIS > approved:
            raise ValueError
        return count
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, UnicodeError, OSError):
        raise PilotError('Ledger invalid or approval changed; refuse further network access.') from None


def compare_controls(analyses):
    """Observed directions only; passage equivalence is caller supplied, unverified."""
    baseline = next((row for row in analyses if row.get('label') == 'edited' and row.get('status') == 'received'), None)
    observations = []
    for row in analyses:
        if row.get('label') not in ('quiet_control', 'clipped_control', 'antiphase_control'):
            continue
        item = {'label': row['label'], 'professional_qualified': False,
                'passage_equivalence_verified': False, 'scope': 'technical_control_direction'}
        if not baseline or row.get('status') != 'received':
            item['status'] = 'unsupported_missing_diagnosis'
        elif row.get('passage_id') != baseline.get('passage_id'):
            item['status'] = 'unsupported_passage_mismatch'
        else:
            original, control = baseline['payload'], row['payload']
            label = row['label']
            if label == 'quiet_control':
                left, right = original.get('integrated_loudness_lufs'), control.get('integrated_loudness_lufs')
                matched = None if left is None or right is None else right <= left - 6
            elif label == 'clipped_control':
                scale = {'NONE': 0, 'MINOR': 1, 'MAJOR': 2}
                left, right = original.get('clipping'), control.get('clipping')
                matched = None if left not in scale or right not in scale else scale[right] > scale[left]
            else:
                matched = None if 'phase_issues' not in control or 'phase_issues' not in original else (
                    original['phase_issues'] is False and control['phase_issues'] is True)
            item['status'] = ('unsupported_missing_measurement' if matched is None else
                'observed_expected_direction' if matched else 'expected_direction_not_observed')
        observations.append(item)
    return observations


def run_pilot(api_key, cases, ledger_directory, *, approved_credits, transport=None, timeout=120):
    """At most five lifetime analyses under this retained ledger; no retries.

    Caller must obtain user-approved account access, free credit availability,
    source-bound clip provenance, and unchanged current pricing before calling.
    API key stays in memory; use encrypted key helper in the calling workflow.
    Deleting/moving the ledger does not grant another pilot or reset approval.
    """
    if type(approved_credits) is not int or not CREDITS_PER_ANALYSIS <= approved_credits <= 100:
        raise PilotError('Explicit approved credits must be an integer between 10 and 100.')
    client = _client()
    try:
        client._key(api_key)
        if type(timeout) not in (int, float) or not 1 <= timeout <= 300:
            raise ValueError
    except (client.RoexError, ValueError):
        raise PilotError('Valid in-memory credentials and a bounded timeout are required.') from None
    selected = _cases(cases)
    if any(api_key in str(case[field]) for case in selected
           for field in ('label', 'sha256', 'source_sha256', 'passage_id')):
        raise PilotError('Credential content in case metadata is prohibited.')
    root = Path(ledger_directory)
    root.mkdir(parents=True, exist_ok=True)
    lock = root / '.lock'
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except OSError:
        raise PilotError('Pilot locked; inspect the owning run before recovery.') from None
    os.close(descriptor)
    try:
        ledger = root / 'ledger.jsonl'
        count = _ledger(ledger, approved_credits)
        if count + len(selected) > MAX_ANALYSES or (count + len(selected)) * CREDITS_PER_ANALYSIS > approved_credits:
            raise PilotError('Pilot budget exhausted; no network access attempted.')
        analyses = []
        for case in selected:
            # Conservatively reserve even before upload; never release unknown charges.
            count += 1
            _append(ledger, {'event': 'reserved', 'request': count, 'credits': CREDITS_PER_ANALYSIS,
                'label': case['label'], 'media_sha256': case['sha256'], 'passage_id': case['passage_id']})
            row = {'request': count, 'label': case['label'], 'passage_id': case['passage_id'],
                   'media_sha256': case['sha256'], 'professional_qualified': False}
            try:
                if _sha(case['path']) != case['sha256']:
                    raise PilotError('Media changed.')
                upload = client.upload_audio(api_key, case['path'], transport=transport, timeout=timeout)
                if _sha(case['path']) != case['sha256']:
                    raise PilotError('Media changed.')
                response = client.submit_mix_analysis(api_key, upload['readable_url'],
                    transport=transport, timeout=timeout, musical_style='RNB', is_master=True)
                extracted = client.extract_mix_analysis_result(response)
                # Commentary/style can contain echoed secrets or URLs. Persist only typed fields.
                payload = {name: value for name, value in extracted['payload'].items()
                    if name not in ('summary', 'musical_style', 'mix_style')}
                row.update(status='received', payload=payload)
            except Exception:
                row.update(status='unknown_failure', reason='Request or diagnosis failed; no retry and reservation retained.')
            _append(ledger, {'event': 'outcome', **row})
            analyses.append(row)
            if row['status'] != 'received':
                break
        result = {'status': 'received' if all(row['status'] == 'received' for row in analyses) else 'incomplete',
            'scope': 'technical_mix_analysis', 'professional_qualified': False,
            'reserved_credits': count * CREDITS_PER_ANALYSIS, 'maximum_analyses': MAX_ANALYSES,
            'provider_actual_charge_verified': False, 'analyses': analyses,
            'controls': compare_controls(analyses),
            'limitations': ['No DJ taste, cue, beat, melody, vocal collision or localized seam qualification.',
                'Source derivation and matching control passages require independent local verification.',
                'Ledger reservations are conservative; actual provider deductions remain unverified.']}
        _append(root / 'results.jsonl', result)
        return result
    finally:
        lock.unlink()
