"""Auxiliary encrypted ticket and persisted-reservation checks; no network calls.

Requires cryptography on Ubicloud when executed. No cryptographic dependency is
installed or imported by source-only checks. The operator verifies the official
artifact/run/source receipt before the PC accepts an envelope digest.
"""
import base64
import hashlib
import json
import os
import re


class HandoffRefused(RuntimeError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
        allow_nan=False, ensure_ascii=True).encode('ascii')


def sha(value):
    return hashlib.sha256(value).hexdigest()


def validate_binding(binding):
    if not isinstance(binding, dict) or set(binding) != {
            'pilot_id', 'purpose', 'run_id', 'source_commit', 'recipient_sha256'}:
        raise HandoffRefused('Invalid handoff binding.')
    if (binding['pilot_id'] != 'right-now-roex-100-credit-20261014'
            or binding['purpose'] not in ('upload_ticket', 'credit_reservation')
            or not re.fullmatch('[0-9]{1,20}', binding['run_id'])
            or not re.fullmatch('[0-9a-f]{40}', binding['source_commit'])
            or not re.fullmatch('[0-9a-f]{64}', binding['recipient_sha256'])):
        raise HandoffRefused('Invalid handoff identity.')


def seal(public_pem, private_payload, binding):
    """Hybrid encryption; never print payload, keys, signed URLs or ciphertext.

    RSA-OAEP/SHA256 wraps a random 32-byte AES key. AES-256-GCM encrypts the
    payload with a random 12-byte nonce and authenticates the exact binding AAD.
    Encryption is not sender authentication; official artifact provenance and
    externally verified envelope SHA-256 are mandatory at the receiving PC.
    """
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    validate_binding(binding)
    recipient = serialization.load_pem_public_key(public_pem)
    if not isinstance(recipient, rsa.RSAPublicKey) or recipient.key_size != 4096:
        raise HandoffRefused('Expected the frozen RSA-4096 recipient.')
    der = recipient.public_bytes(serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo)
    if sha(der) != binding['recipient_sha256']:
        raise HandoffRefused('Recipient identity differs.')
    payload = canonical(private_payload)
    if len(payload) > 65536:
        raise HandoffRefused('Payload exceeds ticket limit.')
    aad = canonical(binding)
    key, nonce = os.urandom(32), os.urandom(12)
    encrypted = AESGCM(key).encrypt(nonce, payload, aad)
    wrapped = recipient.encrypt(key, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),
        algorithm=hashes.SHA256(), label=None))
    encode = lambda value: base64.b64encode(value).decode('ascii')
    return {'schema': 'roex-encrypted-handoff-v1',
        'aad_b64': encode(aad), 'wrapped_key_b64': encode(wrapped),
        'nonce_b64': encode(nonce), 'ciphertext_b64': encode(encrypted[:-16]),
        'tag_b64': encode(encrypted[-16:])}


def reservation_record(*, operation, media_sha256, run_id, source_commit,
                       previous_ledger_sha256, recipient_sha256):
    """Prepare BEFORE POST. Reservation remains spent locally even on a crash."""
    costs = {'analysis_baseline': 10, 'analysis_clipped_control': 10}
    if operation not in costs or any(not re.fullmatch('[0-9a-f]{64}', value)
            for value in (media_sha256, previous_ledger_sha256, recipient_sha256)):
        raise HandoffRefused('Invalid reservation input.')
    binding = {'pilot_id': 'right-now-roex-100-credit-20261014',
        'purpose': 'credit_reservation', 'run_id': run_id,
        'source_commit': source_commit, 'recipient_sha256': recipient_sha256}
    validate_binding(binding)
    return {**binding, 'operation': operation, 'credits': costs[operation],
        'media_sha256': media_sha256, 'previous_ledger_sha256': previous_ledger_sha256,
        'state': 'reserved_before_request', 'retry_permitted': False}


def verify_persisted_reservation(record, envelope_bytes, official_metadata,
                                 member_sha256, root_receipt):
    """Pure gate; inputs must come from fresh official GitHub readback.

    The caller verifies/downloads the official artifact ZIP digest, exact members
    and envelope SHA before supplying these values. No archive PUT or charged
    API occurs here. Merely creating a local file does not satisfy this gate.
    """
    required_receipt = {'artifact_id', 'artifact_zip_sha256', 'envelope_sha256',
        'reservation_sha256', 'run_id', 'source_commit', 'persisted_before_post'}
    if not isinstance(root_receipt, dict) or set(root_receipt) != required_receipt:
        raise HandoffRefused('External persistence receipt missing.')
    if (type(root_receipt['artifact_id']) is not int or root_receipt['artifact_id'] <= 0
            or root_receipt['persisted_before_post'] is not True
            or root_receipt['run_id'] != record['run_id']
            or root_receipt['source_commit'] != record['source_commit']
            or root_receipt['reservation_sha256'] != sha(canonical(record))
            or root_receipt['envelope_sha256'] != sha(envelope_bytes)
            or member_sha256 != sha(envelope_bytes)):
        raise HandoffRefused('Reservation receipt binding differs.')
    expected = 'sha256:' + root_receipt['artifact_zip_sha256']
    if (not re.fullmatch('sha256:[0-9a-f]{64}', expected)
            or official_metadata.get('id') != root_receipt['artifact_id']
            or official_metadata.get('digest') != expected
            or official_metadata.get('expired') is not False
            or str(official_metadata.get('workflow_run', {}).get('id')) != record['run_id']
            or official_metadata.get('workflow_run', {}).get('head_sha') != record['source_commit']):
        raise HandoffRefused('Official durable artifact identity differs.')
    return True
