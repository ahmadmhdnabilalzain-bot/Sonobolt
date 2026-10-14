import importlib.util
from pathlib import Path
import unittest
import numpy as np

path = Path(__file__).parents[1] / 'run_single.py'
module = None
if path.exists():
    spec = importlib.util.spec_from_file_location('single_runner', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


class SingleRunnerTests(unittest.TestCase):
    def fn(self, name):
        fn = getattr(module, name, None)
        self.assertTrue(callable(fn), 'Missing behavior ' + name)
        return fn

    def test_crop_uses_exact_frames_without_time_warp(self):
        audio = np.arange(2000, dtype='float32').reshape(1000, 2)
        cropped = self.fn('crop')(audio, 100, 3, 7)
        np.testing.assert_array_equal(cropped, audio[300:700])

    def test_prior_reservations_are_included_in_budget(self):
        reserve = self.fn('reserve')
        with self.assertRaises(ValueError):
            reserve('gemini-3.1-pro-preview', 500, .9)

    def test_complete_fixed_model_comparison_fits_remaining_budget(self):
        reserve = self.fn('reserve')
        total = .340992
        for model in ['gemini-3.8-flash'] * 3 + ['gemini-3.1-pro-preview'] * 3:
            total += reserve(model, 500, total)
        self.assertAlmostEqual(total, .978432, places=8)

    def test_wrong_time_does_not_count_as_defect_detection(self):
        found = self.fn('detected')({'uncertain': False, 'findings':[
            {'issue_type':'timing_gap','start_seconds':0,'end_seconds':10}]},
            {'kind':'gap','start_seconds':3.92,'end_seconds':4.17})
        self.assertFalse(found)

    def test_uncertain_finding_does_not_earn_control_pass(self):
        found = self.fn('detected')({'uncertain': True, 'findings':[
            {'issue_type':'energy_drop','start_seconds':3.92,'end_seconds':4.92}]},
            {'kind':'dip','start_seconds':3.92,'end_seconds':4.92})
        self.assertFalse(found)

    def test_matching_localized_defect_is_counted(self):
        found = self.fn('detected')({'uncertain': False, 'findings':[
            {'issue_type':'level_jump','start_seconds':3.8,'end_seconds':5}]},
            {'kind':'dip','start_seconds':3.92,'end_seconds':4.92})
        self.assertTrue(found)


if __name__ == '__main__':
    unittest.main()
