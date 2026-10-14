"""Persisted native receipts must retain owners, including empty native logs."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

path = Path(__file__).with_name('export_remake.py')
module = None
if path.exists():
    spec = importlib.util.spec_from_file_location('export_remake', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
contract_path = Path(__file__).resolve().parents[1] / 'prepared-mix-render-recovery-preparation/module-binding-four-successor/packet/src/djai/prepared_set/intro_contract.py'
spec = importlib.util.spec_from_file_location('contract', contract_path)
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)


class NativeReceiptTests(unittest.TestCase):
    def function(self):
        function = getattr(module, 'restore_proofs', None)
        self.assertTrue(callable(function), 'Missing persisted native-log owner admission')
        return function

    def test_empty_native_stdout_survives_json_transport_without_fake_size(self):
        function = self.function()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'backend-stdout.txt'
            path.write_bytes(b'')
            row = {'path': str(path), 'bytes': 0, 'sha256': hashlib.sha256(b'').hexdigest(), 'physical': contract._stamp(path)}
            restored = function(contract, json.loads(json.dumps([row])))
            self.assertEqual(restored[0]['bytes'], 0)
            contract._verify(restored)

    def test_changed_native_log_is_rejected(self):
        function = self.function()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'backend-stdout.txt'
            path.write_bytes(b'')
            row = {'path': str(path), 'bytes': 0, 'sha256': hashlib.sha256(b'').hexdigest(), 'physical': contract._stamp(path)}
            path.write_bytes(b'replacement')
            with self.assertRaises(ValueError):
                function(contract, json.loads(json.dumps([row])))

    def test_empty_media_is_not_admitted_as_a_native_log(self):
        function = self.function()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'source.wav'
            path.write_bytes(b'')
            row = {'path': str(path), 'bytes': 0, 'sha256': hashlib.sha256(b'').hexdigest(), 'physical': contract._stamp(path)}
            with self.assertRaises(ValueError):
                function(contract, json.loads(json.dumps([row])))


if __name__ == '__main__':
    unittest.main()
