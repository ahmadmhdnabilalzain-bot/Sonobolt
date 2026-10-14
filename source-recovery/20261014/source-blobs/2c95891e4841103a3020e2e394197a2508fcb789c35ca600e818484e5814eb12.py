"""Transported output rows must retain their original physical owner."""
import importlib.util
import json
from pathlib import Path
import tempfile
import time
import unittest

helper_path = Path(__file__).with_name('export_guard.py')
helper = None
if helper_path.exists():
    spec = importlib.util.spec_from_file_location('export_guard', helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
base = Path(__file__).resolve().parents[1] / 'three-song-second-chorus-demo/export_driver/export_listening_mp3.py'
spec = importlib.util.spec_from_file_location('original_export', base)
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)


class ExportOwnerTests(unittest.TestCase):
    def admit(self, reference, held):
        function = getattr(helper, 'admit_output', None)
        self.assertTrue(callable(function), 'Missing original-owner output admission')
        return function(original.file_reference, reference, held, time.monotonic() + 10)

    def test_json_audio_row_without_physical_uses_retained_original_owner(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp).resolve() / 'native.wav'
            p.write_bytes(b'original-output')
            owner = original.file_reference(p, time.monotonic() + 10)
            row = {k: owner[k] for k in ('path', 'bytes', 'sha256')}
            result = self.admit(row, json.loads(json.dumps([owner])))
            self.assertEqual(result, owner)

    def test_missing_original_owner_is_refused(self):
        with self.assertRaises(ValueError):
            self.admit({'path': 'missing.wav', 'bytes': 10, 'sha256': '0' * 64}, [])

    def test_changed_owner_is_refused_even_when_audio_bytes_match(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp).resolve() / 'native.wav'
            p.write_bytes(b'original-output')
            owner = original.file_reference(p, time.monotonic() + 10)
            row = {k: owner[k] for k in ('path', 'bytes', 'sha256')}
            owner['physical'][1] += 1
            with self.assertRaises(ValueError):
                self.admit(row, [owner])

    def test_duplicate_owner_is_refused_instead_of_chosen_arbitrarily(self):
        with self.assertRaises(ValueError):
            self.admit({'path': 'missing.wav', 'bytes': 10, 'sha256': '0' * 64}, [{'path': 'missing.wav'}] * 2)


if __name__ == '__main__':
    unittest.main()
