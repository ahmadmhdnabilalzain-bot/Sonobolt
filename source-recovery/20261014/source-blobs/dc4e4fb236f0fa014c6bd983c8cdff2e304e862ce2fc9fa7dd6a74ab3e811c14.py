"""Reached metadata probe controls; stub subprocess responses, never native execution."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

from demo_assets import admit_backend


class ProofC:
    @staticmethod
    def _proof(row):
        body=Path(row['path']).read_bytes()
        if len(body)!=row['bytes'] or hashlib.sha256(body).hexdigest()!=row['sha256']:
            raise ValueError('Metadata binary fixture changed.')
        return dict(row)

    @classmethod
    def _verify(cls,rows):
        for row in rows:cls._proof(row)


def reference(path):
    path.write_bytes(b'opaque non-executable metadata fixture')
    version=b'3.1.2\n';help_bytes=b'--timemap --pitch --fine\n'
    return ({'path':str(path),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
             'version':'3.1.2','capability':'rubberband_offline_timemap','version_returncode':0,'help_returncode':2,
             'version_output_sha256':hashlib.sha256(version).hexdigest(),
             'help_output_sha256':hashlib.sha256(help_bytes).hexdigest()},version,help_bytes)


class BackendObservationControls(unittest.TestCase):
    def test_exact_version0_help2_observation_reaches_hash_and_capability_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            row,version,help_bytes=reference(Path(temp).resolve()/'binary')
            values=[subprocess.CompletedProcess([],0,version,b''),subprocess.CompletedProcess([],2,b'',help_bytes)]
            with patch('demo_assets.subprocess.run',side_effect=values) as run:
                observed=admit_backend(row,ProofC,[],time.monotonic()+10)
            self.assertEqual(run.call_count,2)
            self.assertEqual(observed['help_returncode'],2)
            self.assertEqual(observed['help_output_sha256'],row['help_output_sha256'])

    def test_help_returncode1_refuses_after_version_observation(self):
        with tempfile.TemporaryDirectory() as temp:
            row,version,help_bytes=reference(Path(temp).resolve()/'binary')
            values=[subprocess.CompletedProcess([],0,version,b''),subprocess.CompletedProcess([],1,b'',help_bytes)]
            with patch('demo_assets.subprocess.run',side_effect=values) as run:
                with self.assertRaisesRegex(ValueError,'observation failed'):admit_backend(row,ProofC,[],time.monotonic()+10)
            self.assertEqual(run.call_count,2)

    def test_changed_help_bytes_refuse_at_same_expected_code(self):
        with tempfile.TemporaryDirectory() as temp:
            row,version,help_bytes=reference(Path(temp).resolve()/'binary')
            values=[subprocess.CompletedProcess([],0,version,b''),subprocess.CompletedProcess([],2,b'',help_bytes+b'changed')]
            with patch('demo_assets.subprocess.run',side_effect=values):
                with self.assertRaisesRegex(ValueError,'frozen observation'):admit_backend(row,ProofC,[],time.monotonic()+10)

    def test_declared_help0_refuses_before_any_native_observation(self):
        with tempfile.TemporaryDirectory() as temp:
            row,_,_=reference(Path(temp).resolve()/'binary');row['help_returncode']=0
            with patch('demo_assets.subprocess.run') as run:
                with self.assertRaisesRegex(ValueError,'return convention'):admit_backend(row,ProofC,[],time.monotonic()+10)
            run.assert_not_called()


if __name__=='__main__':unittest.main()
