"""Default preparation must leave the original post-intro song untouched."""
import importlib.util
from pathlib import Path
import unittest
import numpy as np

path = Path(__file__).with_name('intro_only.py')
module = None
if path.exists():
    spec = importlib.util.spec_from_file_location('intro_only', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


class IntroOnlyTests(unittest.TestCase):
    def assemble(self, prefix, original):
        fn = getattr(module, 'append_original', None)
        self.assertTrue(callable(fn), 'Missing original-preserving default preparation')
        return fn(prefix, original)

    def test_body_is_exact_original_including_silence_and_dynamics(self):
        prefix = np.array([[.2, -.2], [.1, -.1], [0, 0]], dtype='float32')
        original = np.array([[0, 0], [.7, .5], [0, 0], [-.4, -.3], [.01, .02]], dtype='float32')
        result = self.assemble(prefix, original)
        np.testing.assert_array_equal(result[3:], original)
        np.testing.assert_array_equal(result[:3], prefix)
        self.assertEqual(len(result), 8)
        self.assertEqual(result.dtype, original.dtype)

    def test_no_input_modification_or_shared_output_alias(self):
        prefix = np.ones((20, 2), dtype='float32') * .2
        original = np.ones((50, 2), dtype='float32') * .7
        result = self.assemble(prefix, original)
        result[:] = 0
        np.testing.assert_array_equal(prefix, np.full((20, 2), .2, dtype='float32'))
        np.testing.assert_array_equal(original, np.full((50, 2), .7, dtype='float32'))

    def test_empty_nonfinite_and_incompatible_pcm_are_refused(self):
        good = np.ones((20, 2), dtype='float32')
        for bad in (np.zeros((0, 2), dtype='float32'), np.full((20, 2), np.nan, dtype='float32'),
                    np.zeros((20, 1), dtype='float32'), np.zeros((20, 2), dtype='float64')):
            with self.subTest(shape=bad.shape, dtype=str(bad.dtype)):
                with self.assertRaises(ValueError):
                    self.assemble(good, bad)


if __name__ == '__main__':
    unittest.main()
