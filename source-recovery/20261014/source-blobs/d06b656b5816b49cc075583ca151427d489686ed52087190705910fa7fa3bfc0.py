import importlib.util
from pathlib import Path
import unittest
import numpy as np

p = Path(__file__).parents[1] / 'run_groove.py'
module = None
if p.exists():
    spec = importlib.util.spec_from_file_location('groove_runner', p)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


class GrooveTests(unittest.TestCase):
    def controls(self, audio, rate):
        fn = getattr(module, 'build_controls', None)
        self.assertTrue(callable(fn), 'Missing steady-groove diagnostic')
        return fn(audio, rate)

    def test_inserted_silence_is_exact_and_source_is_preserved(self):
        source = np.full((800, 2), .25, dtype='float32')
        clips = self.controls(source, 100)
        np.testing.assert_array_equal(clips['gap'][400:425], np.zeros((25, 2), dtype='float32'))
        np.testing.assert_array_equal(clips['gap'][:400], source[:400])
        np.testing.assert_array_equal(clips['gap'][425:], source[400:775])
        np.testing.assert_array_equal(clips['base'], source)

    def test_one_second_dip_has_declared_gain_only_in_its_interval(self):
        source = np.full((800, 2), .25, dtype='float32')
        clips = self.controls(source, 100)
        self.assertAlmostEqual(float(clips['dip'][450, 0]), .06279716, places=7)
        np.testing.assert_array_equal(clips['dip'][:400], source[:400])
        np.testing.assert_array_equal(clips['dip'][500:], source[500:])
        np.testing.assert_array_equal(source, np.full((800, 2), .25, dtype='float32'))


if __name__ == '__main__':
    unittest.main()
