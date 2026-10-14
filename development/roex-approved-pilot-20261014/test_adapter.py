"""Offline controls only. Never contacts RoEx or opens an audio recording."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('roex_pilot_candidate', Path(__file__).with_name('adapter.py'))
subject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(subject)
URL = 'https://storage.googleapis.com/opaque-test/audio.wav?test=not-a-real-capability'
HASH = 'a' * 64


class Controls(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'ledger.jsonl'
        subject.initialize_ledger(self.path, '123')
        self.calls = []

    def tearDown(self):
        self.directory.cleanup()

    def transport(self, request, timeout, maximum_bytes):
        self.calls.append(request)
        return 200, json.dumps({'error': False, 'mixDiagnosisResults': {'error': False,
            'payload': {'clipping': 'NONE', 'integrated_loudness_lufs': -12.0,
                'summary': {'unsafe': 'https://private.invalid/secret'}}}}).encode()

    def call(self, operation='analysis_baseline', **kw):
        return subject.analyse_once('offline-not-real-key', URL, HASH, self.path,
            operation=operation, run_id='123', transport=self.transport, **kw)

    def test_two_calls_only_and_safe_result(self):
        self.call()
        result = self.call('analysis_clipped_control')
        self.assertNotIn('summary', result['payload'])
        self.assertFalse(result['professional_qualified'])
        self.assertEqual(len(self.calls), 2)
        with self.assertRaises(subject.Refused):
            self.call('analysis_clipped_control')
        rows, _ = subject.ledger_rows(self.path, '123', '1')
        self.assertEqual(sum(r.get('credits', 0) for r in rows), 20)
        self.assertNotIn(URL, self.path.read_text())
        self.assertNotIn('offline-not-real-key', self.path.read_text())

    def test_request_exact_schema_header_only(self):
        self.call()
        request = self.calls[0]
        self.assertEqual(request.full_url, 'https://tonn.roexaudio.com/mixanalysis')
        self.assertEqual(request.get_header('X-api-key'), 'offline-not-real-key')
        self.assertEqual(json.loads(request.data), {'mixDiagnosisData': {
            'audioFileLocation': URL, 'musicalStyle': 'RNB', 'isMaster': True}})

    def test_missing_ledger_no_network(self):
        self.path.unlink()
        with self.assertRaises(subject.Refused):
            self.call()
        self.assertEqual(self.calls, [])

    def test_wrong_order_no_network(self):
        with self.assertRaises(subject.Refused):
            self.call('analysis_clipped_control')
        self.assertEqual(self.calls, [])

    def test_rerun_no_network(self):
        with self.assertRaises(subject.Refused):
            self.call(run_attempt='2')
        self.assertEqual(self.calls, [])

    def test_uncertain_charge_never_retried(self):
        def failure(*_):
            self.calls.append('uncertain')
            raise TimeoutError
        result = subject.analyse_once('offline-not-real-key', URL, HASH, self.path,
            operation='analysis_baseline', run_id='123', transport=failure)
        self.assertEqual(result['status'], 'unknown')
        with self.assertRaises(subject.Refused):
            self.call('analysis_clipped_control')
        self.assertEqual(self.calls, ['uncertain'])

    def test_incomplete_reserved_request_never_retried(self):
        subject.append(self.path, {'event': 'reserved', 'operation': 'analysis_baseline',
            'credits': 10, 'media_sha256': HASH})
        with self.assertRaises(subject.Refused):
            self.call('analysis_clipped_control')
        self.assertEqual(self.calls, [])

    def test_separation_cannot_activate(self):
        with self.assertRaises(subject.Refused):
            self.call('separation_optional')
        self.assertEqual(self.calls, [])

    def test_duplicate_and_nonfinite_ledger_refused(self):
        for data in ('{"pilot_id":1,"pilot_id":2}\n', '{"number":NaN}\n'):
            self.path.write_text(data)
            with self.assertRaises(subject.Refused):
                self.call()
        self.assertEqual(self.calls, [])

    def test_unapproved_url_refused(self):
        for url in ('http://storage.googleapis.com/a?x=1', 'https://localhost/a?x=1',
                    'https://evil.invalid/a?x=1', 'https://storage.googleapis.com/a',
                    'https://user:pass@storage.googleapis.com/a?x=1'):
            with self.assertRaises(subject.Refused):
                subject.read_url(url)

    def test_ledger_cannot_be_reinitialized(self):
        with self.assertRaises(FileExistsError):
            subject.initialize_ledger(self.path, '123')

    def test_unknown_live_payload_not_approval(self):
        def unrecognized(*_):
            return 200, b'{"error":false,"mixDiagnosisResults":{"error":false,"payload":{"quality":"excellent"}}}'
        result = subject.analyse_once('offline-not-real-key', URL, HASH, self.path,
            operation='analysis_baseline', run_id='123', transport=unrecognized)
        self.assertEqual(result['status'], 'unknown')
        self.assertFalse(result['professional_qualified'])

    def upload_transport(self, response):
        def observed(request, *_):
            self.calls.append(request.get_method())
            return (200, json.dumps(response).encode()) if request.get_method() == 'POST' else (200, b'')
        return observed

    def synthetic_header(self):
        path = Path(self.directory.name) / 'offline.wav'
        path.write_bytes(b'RIFF\x04\0\0\0WAVE')
        return path

    def test_unapproved_signed_host_never_put(self):
        response = {'error': False, 'signed_url': 'https://evil.invalid/a?x=1', 'readable_url': URL}
        with self.assertRaises(subject.Refused):
            subject.upload_approved_audio('offline-not-real-key', self.synthetic_header(),
                transport=self.upload_transport(response))
        self.assertEqual(self.calls, ['POST'])

    def test_unapproved_readable_or_missing_success_never_put(self):
        for response in ({'error': False, 'signed_url': URL, 'readable_url': 'https://evil.invalid/a?x=1'},
                         {'signed_url': URL, 'readable_url': URL},
                         {'error': True, 'signed_url': URL, 'readable_url': URL}):
            self.calls.clear()
            with self.assertRaises(subject.Refused):
                subject.upload_approved_audio('offline-not-real-key', self.synthetic_header(),
                    transport=self.upload_transport(response))
            self.assertEqual(self.calls, ['POST'])

    def test_valid_capabilities_allow_one_keyless_put(self):
        response = {'error': False, 'signed_url': URL, 'readable_url': URL}
        result = subject.upload_approved_audio('offline-not-real-key', self.synthetic_header(),
            transport=self.upload_transport(response))
        self.assertEqual(result['readable_url'], URL)
        self.assertEqual(self.calls, ['POST', 'PUT'])


if __name__ == '__main__':
    unittest.main()
