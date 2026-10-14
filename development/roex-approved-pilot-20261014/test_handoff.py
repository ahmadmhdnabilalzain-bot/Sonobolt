"""Offline cryptography/persistence/geometry controls; no recordings or HTTP."""
import hashlib
import json
from pathlib import Path
import struct
import unittest

import handoff
import native_controls
import pilot_worker


class Controls(unittest.TestCase):
    def binding(self):
        return {'pilot_id': 'right-now-roex-100-credit-20261014', 'purpose': 'upload_ticket',
            'run_id': '123', 'source_commit': 'a' * 40, 'recipient_sha256': 'b' * 64}

    def test_invalid_binding_rejected(self):
        for change in ({'run_id': 'abc'}, {'purpose': 'master'}, {'source_commit': 'short'}):
            with self.assertRaises(handoff.HandoffRefused):
                handoff.validate_binding({**self.binding(), **change})

    def test_roundtrip_authenticated_encryption(self):
        import base64
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
        public = key.public_key()
        der = public.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        binding = {**self.binding(), 'recipient_sha256': hashlib.sha256(der).hexdigest()}
        secret = {'signed_url': 'https://storage.googleapis.com/offline?not-real=1'}
        envelope = handoff.seal(public.public_bytes(serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo), secret, binding)
        decode = base64.b64decode
        aes_key = key.decrypt(decode(envelope['wrapped_key_b64']), padding.OAEP(
            mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
        body = decode(envelope['ciphertext_b64']) + decode(envelope['tag_b64'])
        aad = decode(envelope['aad_b64'])
        plaintext = AESGCM(aes_key).decrypt(decode(envelope['nonce_b64']), body, aad)
        self.assertEqual(json.loads(plaintext), secret)
        self.assertNotIn(secret['signed_url'], json.dumps(envelope))
        with self.assertRaises(Exception):
            AESGCM(aes_key).decrypt(decode(envelope['nonce_b64']), body, aad + b'changed')

    def test_optional_operation_not_reserved(self):
        with self.assertRaises(handoff.HandoffRefused):
            handoff.reservation_record(operation='master', media_sha256='a' * 64,
                run_id='123', source_commit='a' * 40, previous_ledger_sha256='b' * 64,
                recipient_sha256='c' * 64)

    def test_external_receipt_required(self):
        with self.assertRaises(handoff.HandoffRefused):
            handoff.verify_persisted_reservation({}, b'cipher', {}, '', {})

    def fixture(self):
        record = handoff.reservation_record(operation='analysis_baseline', media_sha256='a' * 64,
            run_id='123', source_commit='a' * 40, previous_ledger_sha256='b' * 64,
            recipient_sha256='c' * 64)
        cipher = b'offline fake encrypted envelope'
        receipt = {'artifact_id': 7, 'artifact_zip_sha256': 'd' * 64,
            'envelope_sha256': handoff.sha(cipher), 'reservation_sha256': handoff.sha(handoff.canonical(record)),
            'run_id': '123', 'source_commit': 'a' * 40, 'persisted_before_post': True}
        metadata = {'id': 7, 'digest': 'sha256:' + 'd' * 64, 'expired': False,
            'workflow_run': {'id': 123, 'head_sha': 'a' * 40}}
        return record, cipher, receipt, metadata

    def test_exact_persisted_artifact_admitted(self):
        record, cipher, receipt, metadata = self.fixture()
        self.assertTrue(handoff.verify_persisted_reservation(record, cipher, metadata, handoff.sha(cipher), receipt))

    def test_wrong_artifact_head_and_digest_refused(self):
        record, cipher, receipt, metadata = self.fixture()
        for change in ({'digest': 'sha256:' + 'e' * 64}, {'expired': True},
                       {'workflow_run': {'id': 123, 'head_sha': 'e' * 40}}):
            with self.assertRaises(handoff.HandoffRefused):
                handoff.verify_persisted_reservation(record, cipher, {**metadata, **change}, handoff.sha(cipher), receipt)

    def test_local_file_is_not_a_persistence_receipt(self):
        record, cipher, receipt, metadata = self.fixture()
        with self.assertRaises(handoff.HandoffRefused):
            handoff.verify_persisted_reservation(record, cipher, metadata, handoff.sha(cipher),
                {**receipt, 'persisted_before_post': False})

    def test_native_float_geometry(self):
        data = native_controls.wav_bytes(struct.pack('<ffff', .25, -.25, .5, -.5))
        geometry = native_controls.inspect(data)
        self.assertEqual((geometry['frames'], geometry['rate'], geometry['channels']), (2, 44100, 2))

    def test_riff_length_and_duplicate_data_refused(self):
        data = native_controls.wav_bytes(struct.pack('<ff', .25, -.25))
        with self.assertRaises(ValueError):
            native_controls.inspect(data + b'changed')
        extra = data[8:] + b'data' + struct.pack('<I', 8) + struct.pack('<ff', .25, -.25)
        with self.assertRaises(ValueError):
            native_controls.inspect(b'RIFF' + struct.pack('<I', len(extra)) + extra)

    def test_public_control_proof_allowlist_and_finite_measurements(self):
        secret = 'https://private.invalid/object?secret=do-not-publish'
        proof = {'source_sha256': native_controls.PREVIEW_SHA256,
            'source_pcm_sha256': 'a' * 64, 'source_start_frame': 172872,
            'source_end_frame': 1054872, 'join_frame': 613872, 'rate': 44100,
            'channels': 2, 'threshold': .05, 'baseline_rms': .1, 'control_rms': .1,
            'private_url': secret, 'api_key': secret, 'provider_prose': secret,
            'cases': [{'case_id': case_id, 'sha256': 'b' * 64, 'bytes': 7056056,
                'native_pcm_sha256': 'c' * 64, 'frames': 882000,
                'path': secret, 'signed_url': secret} for case_id in ('a', 'b')]}
        result = pilot_worker.public_control_proof(proof)
        self.assertNotIn(secret, json.dumps(result))
        self.assertEqual(set(result['cases'][0]),
            {'case_id', 'file_sha256', 'bytes', 'native_pcm_sha256', 'frames'})
        self.assertFalse(result['professional_qualified'])
        for changed in ({'baseline_rms': float('nan')}, {'join_frame': True},
                        {'source_sha256': secret}, {'control_rms': 1.0}):
            with self.assertRaises(ValueError):
                pilot_worker.public_control_proof({**proof, **changed})

    def test_public_remote_receipt_matches_bytes_and_retains_mismatch(self):
        data = native_controls.wav_bytes(struct.pack('<ffff', .25, -.25, .5, -.5))
        geometry = native_controls.inspect(data)
        case = {'case_id': 'a', 'sha256': hashlib.sha256(data).hexdigest(),
            'bytes': len(data), 'native_pcm_sha256': geometry['native_pcm_sha256'],
            'frames': 2, 'path': 'private-do-not-copy', 'signed_url': 'private-do-not-copy'}
        result = pilot_worker.public_remote_readback(case, data)
        self.assertTrue(result['identity_verified'])
        self.assertNotIn('private-do-not-copy', json.dumps(result))
        changed = bytearray(data)
        changed[-1] ^= 1
        mismatch = pilot_worker.public_remote_readback(case, bytes(changed))
        self.assertFalse(mismatch['identity_verified'])
        self.assertNotEqual(mismatch['observed_file_sha256'], result['observed_file_sha256'])

    def test_failure_capsule_phase_http_and_privacy(self):
        secret = 'https://private.invalid/object?key=must-not-appear'
        result = pilot_worker.safe_failure_capsule('ticket', RuntimeError(secret),
            {'endpoint_class': 'roex_upload', 'http_status': 401, 'error': 'http', 'raw_body': secret})
        self.assertEqual((result['phase'], result['failure_class'], result['last_observed_http_status']),
            ('ticket', 'http_failure', 401))
        self.assertEqual(result['fixed_reason'], 'authorization_http_401')
        self.assertNotIn(secret, json.dumps(result))
        refused = pilot_worker.safe_failure_capsule('analyse', RuntimeError(secret),
            {'endpoint_class': secret, 'http_status': True, 'error': secret})
        self.assertIsNone(refused['last_observed_http_status'])
        self.assertEqual(refused['endpoint_class'], 'unclassified')
        self.assertNotIn(secret, json.dumps(refused))


if __name__ == '__main__':
    unittest.main()
