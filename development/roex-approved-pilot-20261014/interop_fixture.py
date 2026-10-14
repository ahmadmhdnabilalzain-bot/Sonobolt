"""Windows/Python offline crypto bridge only; no HTTP, keys from humans or audio."""
import argparse
import base64
import hashlib
from pathlib import Path

from cryptography.hazmat.primitives import serialization

import handoff


def prepare(public_path, output):
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    public_pem = Path(public_path).read_bytes()
    key = serialization.load_pem_public_key(public_pem)
    der = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    binding = {'pilot_id': 'right-now-roex-100-credit-20261014', 'purpose': 'credit_reservation',
        'run_id': '123', 'source_commit': 'a' * 40,
        'recipient_sha256': hashlib.sha256(der).hexdigest()}
    payload = {'offline_fixture': True, 'reserved_credits': 100,
        'retry_permitted': False, 'contains_audio': False, 'contains_api_credentials': False}
    envelope = handoff.seal(public_pem, payload, binding)
    raw = handoff.canonical(envelope)
    (root / 'reservation.enc.json').write_bytes(raw)
    tampered = dict(envelope)
    body = bytearray(base64.b64decode(envelope['ciphertext_b64']))
    body[0] ^= 1
    tampered['ciphertext_b64'] = base64.b64encode(body).decode()
    bad_raw = handoff.canonical(tampered)
    (root / 'tampered.enc.json').write_bytes(bad_raw)
    (root / 'fixture.json').write_bytes(handoff.canonical({
        'run_id': '123', 'source_commit': 'a' * 40,
        'plaintext_sha256': hashlib.sha256(handoff.canonical(payload)).hexdigest(),
        'envelope_sha256': hashlib.sha256(raw).hexdigest(),
        'tampered_sha256': hashlib.sha256(bad_raw).hexdigest()}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--public-key', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    prepare(args.public_key, args.output)
