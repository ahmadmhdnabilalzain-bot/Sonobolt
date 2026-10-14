"""Three-stage, one-shot Ubicloud pilot candidate. Never execute during staging."""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import time
import urllib.error
import urllib.request
import uuid

import adapter
import handoff
import native_controls

ROOT = Path('roex-private-pilot')
PRIVATE = ROOT / '_private'
PUBLIC = ROOT / 'public'
HTTP_STATUSES = frozenset((200, 201, 202, 204, 301, 302, 303, 307, 308,
    400, 401, 402, 403, 404, 408, 409, 413, 415, 422, 429, 500, 502, 503, 504))
ENDPOINTS = frozenset(('none', 'github_metadata', 'roex_upload', 'roex_analysis',
    'storage_get', 'storage_put', 'unclassified'))
TRACE = {'endpoint_class': 'none', 'http_status': None, 'error': None}


def _hash(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
        raise ValueError('Invalid proof hash.')
    return value


def _integer(value):
    if type(value) is not int or value < 0:
        raise ValueError('Invalid proof integer.')
    return value


def _positive(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError('Invalid proof measurement.')
    return value


def public_control_proof(proof):
    """Allowlisted pathless evidence only; never copy the private input mapping."""
    cases = []
    for expected_id, case in zip(('a', 'b'), proof['cases'], strict=True):
        if case['case_id'] != expected_id:
            raise ValueError('Invalid proof case identity.')
        cases.append({'case_id': expected_id, 'file_sha256': _hash(case['sha256']),
            'bytes': _integer(case['bytes']), 'native_pcm_sha256': _hash(case['native_pcm_sha256']),
            'frames': _integer(case['frames'])})
    result = {'schema': 'roex-pathless-control-proof-v1',
        'approved_original_sha256': adapter.SOURCE_SHA256,
        'preview_file_sha256': _hash(proof['source_sha256']),
        'preview_native_pcm_sha256': _hash(proof['source_pcm_sha256']),
        'source_start_frame': _integer(proof['source_start_frame']),
        'source_end_frame': _integer(proof['source_end_frame']),
        'join_frame': _integer(proof['join_frame']), 'rate': _integer(proof['rate']),
        'channels': _integer(proof['channels']),
        'recipe': 'clamp_0_1_of_peak_then_match_rms_float64_once_float32',
        'clamp_threshold': _positive(proof['threshold']),
        'baseline_rms': _positive(proof['baseline_rms']),
        'control_rms': _positive(proof['control_rms']), 'cases': cases,
        'professional_qualified': False}
    if (result['preview_file_sha256'] != native_controls.PREVIEW_SHA256
            or result['source_start_frame'] != native_controls.JOIN_FRAME - 10 * native_controls.RATE
            or result['source_end_frame'] != native_controls.JOIN_FRAME + 10 * native_controls.RATE
            or result['join_frame'] != native_controls.JOIN_FRAME
            or result['rate'] != native_controls.RATE or result['channels'] != native_controls.CHANNELS
            or any(case['frames'] != 20 * native_controls.RATE for case in cases)
            or abs(result['control_rms'] / result['baseline_rms'] - 1) > 1e-6):
        raise ValueError('Public proof does not bind the fixed experiment.')
    return result


def public_remote_readback(case, data):
    """Computed from actual downloaded bytes, including a safe mismatch receipt."""
    if case['case_id'] not in ('a', 'b'):
        raise ValueError('Invalid remote case.')
    result = {'schema': 'roex-pathless-remote-readback-v1', 'case_id': case['case_id'],
        'expected_file_sha256': _hash(case['sha256']), 'expected_bytes': _integer(case['bytes']),
        'expected_native_pcm_sha256': _hash(case['native_pcm_sha256']),
        'expected_frames': _integer(case['frames']), 'observed_file_sha256': hashlib.sha256(data).hexdigest(),
        'observed_bytes': len(data), 'observed_native_pcm_sha256': None, 'observed_frames': None,
        'observed_rate': None, 'observed_channels': None, 'geometry_valid': False,
        'identity_verified': False, 'professional_qualified': False}
    try:
        geometry = native_controls.inspect(data)
    except (ValueError, struct.error):
        return result
    result.update(observed_native_pcm_sha256=_hash(geometry['native_pcm_sha256']),
        observed_frames=_integer(geometry['frames']), observed_rate=_integer(geometry['rate']),
        observed_channels=_integer(geometry['channels']), geometry_valid=True)
    result['identity_verified'] = (result['expected_file_sha256'] == result['observed_file_sha256']
        and result['expected_bytes'] == result['observed_bytes']
        and result['expected_native_pcm_sha256'] == result['observed_native_pcm_sha256']
        and result['expected_frames'] == result['observed_frames'])
    return result


def safe_transport(request, timeout, maximum_bytes):
    """Observe typed status only; never save exception text, URL or response body."""
    endpoint = ('github_metadata' if request.full_url.startswith('https://api.github.com/')
        else 'roex_upload' if request.full_url == 'https://tonn.roexaudio.com/upload'
        else 'roex_analysis' if request.full_url == 'https://tonn.roexaudio.com/mixanalysis'
        else 'storage_get' if request.get_method() == 'GET'
        else 'storage_put' if request.get_method() == 'PUT' else 'unclassified')
    TRACE.update(endpoint_class=endpoint, http_status=None, error=None)
    try:
        status, data = adapter.client()._transport(request, timeout, maximum_bytes)
    except urllib.error.HTTPError as error:
        TRACE.update(http_status=error.code if type(error.code) is int and error.code in HTTP_STATUSES else None,
            error='http')
        raise
    except Exception:
        TRACE['error'] = 'transport'
        raise
    TRACE['http_status'] = status if type(status) is int and status in HTTP_STATUSES else None
    return status, data


def safe_failure_capsule(phase, failure, trace=None):
    if phase not in ('reserve', 'ticket', 'analyse', 'finalize'):
        raise ValueError('Invalid failure phase.')
    observed = trace if isinstance(trace, dict) else TRACE
    status = observed.get('http_status')
    status = status if type(status) is int and status in HTTP_STATUSES else None
    endpoint = observed.get('endpoint_class')
    endpoint = endpoint if endpoint in ENDPOINTS else 'unclassified'
    name = type(failure).__name__  # Used only for fixed mapping, never persisted.
    if observed.get('error') == 'http':
        category, reason = 'http_failure', ('authorization_http_401' if status == 401
            else 'redirect_refused' if status in (301, 302, 303, 307, 308)
            else 'provider_or_storage_http_failure')
    elif observed.get('error') == 'transport':
        category, reason = 'transport_unknown', 'response_not_established_no_retry'
    elif name == 'RoexError':
        category, reason = 'provider_response_refused', 'response_schema_or_success_not_established'
    elif name in ('ValueError', 'Refused', 'HandoffRefused', 'KeyError', 'OSError', 'FileExistsError'):
        category, reason = 'binding_or_local_refused', 'input_control_configuration_or_persistence_refused'
    else:
        category, reason = 'unexpected_failure', 'bounded_pilot_stopped_no_retry'
    return {'schema': 'roex-safe-failure-v1', 'phase': phase, 'failure_class': category,
        'last_observed_http_status': status, 'endpoint_class': endpoint, 'fixed_reason': reason,
        'state': 'refused_or_uncertain', 'retry_permitted': False, 'professional_qualified': False}


def write(path, value):
    data = handoff.canonical(value)
    with path.open('xb') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    path.chmod(0o600)


def load(path):
    return adapter.strict_json(path.read_bytes())


def context(purpose):
    if (os.environ.get('GITHUB_RUN_ATTEMPT') != '1'
            or os.environ.get('GITHUB_EVENT_NAME') != 'workflow_dispatch'
            or os.environ.get('RUNNER_OS') != 'Linux'):
        raise ValueError('Live execution environment refused.')
    binding = {'pilot_id': adapter.PILOT_ID, 'purpose': purpose,
        'run_id': os.environ['GITHUB_RUN_ID'], 'source_commit': os.environ['GITHUB_SHA'],
        'recipient_sha256': os.environ['RECIPIENT_SHA256']}
    handoff.validate_binding(binding)
    return binding


def github_json(path):
    request = urllib.request.Request('https://api.github.com/' + path,
        headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
            'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'})
    data = adapter.client()._send(request, timeout=30, maximum_bytes=1024 * 1024,
        accepted=(200,), transport=safe_transport)
    return adapter.strict_json(data)


def reserve():
    binding = context('credit_reservation')
    # Refuse sequential new live attempts, including a prior cancelled run.
    # Fixed run-name is part of the frozen workflow; incomplete history refuses.
    repo = os.environ['GITHUB_REPOSITORY']
    runs = github_json('repos/' + repo + '/actions/workflows/roex-pilot-source.yml/runs?event=workflow_dispatch&per_page=100')
    if runs.get('total_count', 101) > 100:
        raise ValueError('Pilot history exceeds bounded admission.')
    for row in runs['workflow_runs']:
        if str(row['id']) != binding['run_id'] and row.get('display_title') == 'RoEx bounded pilot LIVE':
            raise ValueError('An earlier live pilot exists; no new run permitted.')
    PRIVATE.mkdir(parents=True, exist_ok=False)
    PUBLIC.mkdir(parents=True, exist_ok=False)
    record = {**binding, 'reserved_credits': 100, 'approved_credits': 100,
        'maximum_upload_helper_posts': 3, 'maximum_analysis_posts': 2,
        'separation_enabled': False, 'no_purchase': True,
        'source_sha256': adapter.SOURCE_SHA256,
        'preview_sha256': native_controls.PREVIEW_SHA256,
        'preview_bytes': native_controls.PREVIEW_BYTES,
        'state': 'reserved_before_any_roex_request', 'retry_permitted': False}
    write(PRIVATE / 'reservation.json', record)
    envelope = handoff.seal(os.environ['RECIPIENT_PUBLIC_PEM'].encode(), record, binding)
    write(PUBLIC / 'reservation.enc.json', envelope)


def persistence_gate():
    binding = context('credit_reservation')
    artifact = github_json('repos/' + os.environ['GITHUB_REPOSITORY'] + '/actions/artifacts/' + os.environ['RESERVATION_ARTIFACT_ID'])
    if (artifact.get('expired') is not False
            or artifact.get('digest') != 'sha256:' + os.environ['RESERVATION_ARTIFACT_DIGEST']
            or str(artifact.get('workflow_run', {}).get('id')) != binding['run_id']
            or artifact.get('workflow_run', {}).get('head_sha') != binding['source_commit']):
        raise ValueError('Durable reservation not established.')
    return artifact


def ticket():
    persistence_gate()  # Must complete after native artifact upload step.
    key = os.environ['ROEX_PILOT_API_KEY']
    module = adapter.client()
    TRACE.update(endpoint_class='none', http_status=None, error=None)
    module._key(key)
    # One initial upload-helper POST. No query credentials and no fallback.
    started = int(time.time())
    write(PRIVATE / 'initial-upload-started.json', {'started_unix': started})
    reply = module._api_request(key, '/upload', {'filename': uuid.uuid4().hex + '.wav',
        'contentType': 'audio/wav'}, timeout=120, transport=safe_transport)
    if reply.get('error') is not False:
        raise ValueError('Upload helper refused.')
    signed = adapter.read_url(reply.get('signed_url'))
    readable = adapter.read_url(reply.get('readable_url'))
    payload = {'signed_url': signed, 'readable_url': readable,
        'media_sha256': native_controls.PREVIEW_SHA256, 'bytes': native_controls.PREVIEW_BYTES,
        'content_type': 'audio/wav', 'expires_unix': started + 3600}
    write(PRIVATE / 'ticket.json', payload)
    envelope = handoff.seal(os.environ['RECIPIENT_PUBLIC_PEM'].encode(), payload, context('upload_ticket'))
    write(PUBLIC / 'ticket.enc.json', envelope)


def download_approved_preview():
    module = adapter.client()
    url = adapter.read_url(load(PRIVATE / 'ticket.json')['readable_url'])
    deadline = time.monotonic() + 540
    while time.monotonic() < deadline:
        request = urllib.request.Request(url, method='GET')  # No API key on storage.
        try:
            data = module._send(request, timeout=15, maximum_bytes=native_controls.PREVIEW_BYTES,
                accepted=(200,), transport=safe_transport)
        except module.RoexError:
            # This bounded wait concerns storage visibility, never charged API retry.
            time.sleep(min(10, max(0, deadline - time.monotonic())))
            continue
        if (len(data) != native_controls.PREVIEW_BYTES
                or hashlib.sha256(data).hexdigest() != native_controls.PREVIEW_SHA256):
            raise ValueError('Uploaded preview changed; no analysis permitted.')
        native_controls.inspect(data)
        path = PRIVATE / 'preview.wav'
        with path.open('xb') as handle:
            handle.write(data)
        return path
    raise ValueError('No operator-authorized upload arrived before deadline.')


def analyse():
    persistence_gate()
    context('credit_reservation')
    key = os.environ['ROEX_PILOT_API_KEY']
    module = adapter.client()
    TRACE.update(endpoint_class='none', http_status=None, error=None)
    module._key(key)
    # Operator uploads only after fresh zero-debit/account observation. The PC
    # DPAPI receipt records that observation; no provider balance API is invented.
    preview = download_approved_preview()
    proof = native_controls.prepare(preview, PRIVATE / 'clips')
    write(PRIVATE / 'control-proof.json', proof)
    write(PUBLIC / 'verification-prepared.json', public_control_proof(proof))
    results = []
    for index, case in enumerate(proof['cases']):
        # Append a marker before every one-shot request. The durable 100-credit
        # reservation covers this entire finite run; any crash makes it unknown.
        write(PRIVATE / f'clip-upload-{index}-started.json', {'case_id': case['case_id']})
        uploaded = adapter.upload_approved_audio(key, case['path'], timeout=120, transport=safe_transport)
        read = adapter.read_url(uploaded['readable_url'])
        path = Path(case['path'])
        if hashlib.sha256(path.read_bytes()).hexdigest() != case['sha256']:
            raise ValueError('Clip source changed.')
        remote = module._send(urllib.request.Request(read, method='GET'), timeout=120,
            maximum_bytes=case['bytes'], accepted=(200,), transport=safe_transport)
        receipt = public_remote_readback(case, remote)
        write(PUBLIC / ('verification-remote-' + case['case_id'] + '.json'), receipt)
        if not receipt['identity_verified']:
            raise ValueError('Uploaded clip identity differs.')
        write(PRIVATE / f'analysis-{index}-started.json', {'case_id': case['case_id'], 'credits': 10})
        raw = module.submit_mix_analysis(key, read, musical_style='RNB', is_master=True,
            timeout=120, transport=safe_transport)
        write(PRIVATE / f'analysis-{index}-response.json', raw)
        extracted = module.extract_mix_analysis_result(raw)
        payload = {k: v for k, v in extracted['payload'].items()
            if k not in ('summary', 'musical_style', 'mix_style')}
        results.append({'case_id': case['case_id'], 'status': 'received',
            'media_sha256': case['sha256'], 'payload': payload})
    severity = {'NONE': 0, 'MINOR': 1, 'MAJOR': 2}
    left, right = (row['payload'].get('clipping') for row in results)
    status = ('inconclusive' if left not in severity or right not in severity or left == 'MAJOR'
        else 'expected_clipping_direction_observed' if severity[right] > severity[left]
        else 'clipping_sensitivity_failed')
    findings = {'status': status, 'professional_qualified': False,
        'conservative_reserved_credits': 100, 'analysis_requests': 2,
        'upload_helper_requests': 3, 'provider_actual_charge_verified': False,
        'analyses': results, 'limitations': ['One technical control pair; no musical readiness.']}
    write(PUBLIC / 'sanitized-findings.json', findings)


def finalize():
    if not PRIVATE.is_dir():
        return
    # Sensitive JSON only; no audio bytes in any artifact.
    documents = {p.name: base64.b64encode(p.read_bytes()).decode()
        for p in PRIVATE.glob('*.json')}
    envelope = handoff.seal(os.environ['RECIPIENT_PUBLIC_PEM'].encode(),
        {'private_records_b64': documents, 'state': 'completed_or_unknown_no_retry'},
        context('credit_reservation'))
    write(PUBLIC / 'private-records.enc.json', envelope)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('reserve', 'ticket', 'analyse', 'finalize'))
    selected = parser.parse_args().phase
    try:
        {'reserve': reserve, 'ticket': ticket, 'analyse': analyse, 'finalize': finalize}[selected]()
    except Exception as failure:
        try:
            PUBLIC.mkdir(parents=True, exist_ok=True)
            write(PUBLIC / ('failure-' + selected + '.json'), safe_failure_capsule(selected, failure))
        except Exception:
            print('Safe failure receipt could not be persisted; retain the durable pilot reservation.')
        print('RoEx pilot refused or uncertain. No charged retry or capability disclosure permitted.')
        raise SystemExit(1)
