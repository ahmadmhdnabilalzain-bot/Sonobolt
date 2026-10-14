"""Reached metadata controls for the operator's inherited zero-pickup fade."""
import importlib.util
from pathlib import Path
import unittest
import tempfile
import json
import hashlib

prior = Path(__file__).resolve().parent.parent / 'three-song-second-chorus-demo/chorus_resolver/resolve_second_chorus.py'
saved_spec = importlib.util.spec_from_file_location('saved_inputs', prior)
saved_module = importlib.util.module_from_spec(saved_spec)
saved_spec.loader.exec_module(saved_module)
contract_path = Path(__file__).resolve().parents[1] / 'prepared-mix-render-recovery-preparation/module-binding-four-successor/packet/src/djai/prepared_set/intro_contract.py'
contract_spec = importlib.util.spec_from_file_location('contract', contract_path)
contract = importlib.util.module_from_spec(contract_spec)
contract_spec.loader.exec_module(contract)
export_spec = importlib.util.spec_from_file_location('export_intro', Path(__file__).with_name('export_intro.py'))
export_module = importlib.util.module_from_spec(export_spec)
export_spec.loader.exec_module(export_module)

spec = importlib.util.spec_from_file_location('single_intro', Path(__file__).with_name('single_intro.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class BodyIdentityStartTests(unittest.TestCase):
    def test_zero_pickup_accounts_for_existing_128_frame_edge_fade(self):
        function = getattr(module, 'body_identity_start', None)
        self.assertTrue(callable(function), 'Missing explicit edge fade comparison boundary')
        self.assertEqual(function({'body_output_start_frame': 700000, 'intro_output_end_frame': 700000}), 128)

    def test_nonzero_pickup_compares_from_complete_original_downbeat(self):
        function = getattr(module, 'body_identity_start', None)
        self.assertTrue(callable(function), 'Missing explicit edge fade comparison boundary')
        self.assertEqual(function({'body_output_start_frame': 699000, 'intro_output_end_frame': 700000}), 1000)

    def test_genuine_empty_package_file_is_retained_outside_nonempty_contract(self):
        function = getattr(module, 'contract_proofs', None)
        self.assertTrue(callable(function), 'Missing empty-file retained authority adapter')
        with tempfile.TemporaryDirectory() as folder:
            empty = Path(folder).resolve() / '__init__.py'
            empty.write_bytes(b'')
            saved = saved_module.SavedInputs()
            reference, _ = saved.bind(empty)
            proofs, empty_dependencies = function(saved, contract)
            self.assertEqual(proofs, [])
            self.assertEqual(empty_dependencies[0]['reference'], reference)
            saved.verify()

    def test_changed_empty_package_file_is_rejected_before_admission(self):
        function = getattr(module, 'contract_proofs', None)
        self.assertTrue(callable(function), 'Missing empty-file retained authority adapter')
        with tempfile.TemporaryDirectory() as folder:
            empty = Path(folder).resolve() / '__init__.py'
            empty.write_bytes(b'')
            saved = saved_module.SavedInputs()
            saved.bind(empty)
            empty.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                function(saved, contract)

    def test_persisted_original_owner_survives_json_tuple_to_list_transport(self):
        function = getattr(export_module, 'admit_retained', None)
        self.assertTrue(callable(function), 'Missing persisted original owner admission')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'source.json'
            path.write_bytes(b'{"original":true}\n')
            proof = contract._proof({'path': str(path), 'bytes': path.stat().st_size,
                                     'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
            persisted = json.loads(json.dumps([proof]))
            admitted = function(contract, persisted)
            contract._verify(admitted)
            self.assertEqual(contract._buffer(admitted), contract._buffer([proof]))

    def test_persisted_original_owner_rejects_replaced_bytes(self):
        function = getattr(export_module, 'admit_retained', None)
        self.assertTrue(callable(function), 'Missing persisted original owner admission')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'source.json'
            path.write_bytes(b'{"original":true}\n')
            proof = contract._proof({'path': str(path), 'bytes': path.stat().st_size,
                                     'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
            persisted = json.loads(json.dumps([proof]))
            path.write_bytes(b'{"changed":true}\n')
            with self.assertRaises(ValueError):
                function(contract, persisted)


if __name__ == '__main__':
    unittest.main()
